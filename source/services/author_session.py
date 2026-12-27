"""Framework-agnostic presenter for monolingual Typst manuscript authoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import yaml
import json
import re
import subprocess

from source.core.living_book import LivingBook
from source.core.parser import parse_document
from source.core.publishing import HeadingBlock, TypstSubsetError
from source.services.preview_viewer import open_or_refresh_pdf


@dataclass
class AuthorState:
    book_id: str
    actor_id: str
    node_id: str
    lang: str
    files: list[AuthorFileItem] = field(default_factory=list)
    images: list[str] = field(default_factory=list)
    active_file: str = ""       # contains the `rel_path` (e.g., "typst/lib/theme.typ")
    active_category: str = "chapter"
    editor_text: str = ""
    outline: list[str] = field(default_factory=list)
    lint_error: str | None = None
    conflicts: list[str] = field(default_factory=list)
    dirty_files: list[str] = field(default_factory=list)
    status_message: str = "Ready"


@dataclass(frozen=True)
class AuthorFileItem:
    rel_path: str      # e.g., "typst/src_de/01_first_page.typ", "typst/lib/theme.typ", "typst/lib/epub.css"
    display_name: str  # e.g., "01_first_page.typ" or "lib/theme.typ"
    category: str      # "chapter" | "lib"

class AuthorSession:
    """
    Dedicated authoring presenter for Textual TUI (Phase 1) and NiceGUI (Phase 2).
    Handles chapter management, live Tree-sitter AST subset linting, asset discovery,
    LivingBook commits/syncs, and SumatraPDF live preview.
    """

    def __init__(
        self,
        book: LivingBook,
        *,
        lang: str | None = None,
        preview_dir: Path | None = None,
    ) -> None:
        self.book = book
        self._requested_lang = lang
        self.lang = lang or "de"
        self.preview_dir = (
            Path(preview_dir).resolve()
            if preview_dir
            else self.book.book_path.parent / ".build"
        )
        self.preview_dir.mkdir(parents=True, exist_ok=True)

        self.state = AuthorState(
            book_id=self.book.book_id,
            actor_id=self.book.actor_id,
            node_id=self.book.node_id,
            lang=self.lang,
        )

    def open_book(self, *, online: bool = True) -> AuthorState:
        """Loads `.book` into workspace, detects source language, and indexes Typst files & images."""
        applied = self.book.startup(online=online)
        self._detect_source_lang()
        self._refresh_tree()

        if self.state.files:
            first_chapter = next(
                (f for f in self.state.files if f.category == "chapter" and f.display_name != "main.typ"),
                self.state.files[0],
            )
            self.select_file(first_chapter.rel_path)

        self._sync_workspace_flags()
        msg = f"Authoring '{self.book.book_id}' [{self.lang}]"
        if applied:
            msg += f" | applied {len(applied)} delta(s)"
        self.state.status_message = msg
        return self.state

    def _detect_source_lang(self) -> None:
        if self._requested_lang:
            self.lang = self._requested_lang
            self.state.lang = self.lang
            return

        cfg_file = self.book.workspace_dir / "config.yaml"
        if cfg_file.is_file():
            cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
            if cfg.get("source_lang"):
                self.lang = str(cfg["source_lang"])
                self.state.lang = self.lang
                return

        src_dirs = sorted((self.book.workspace_dir / "typst").glob("src_*"))
        if src_dirs:
            self.lang = src_dirs[0].name.removeprefix("src_")
        self.state.lang = self.lang

    @property
    def _src_rel_dir(self) -> str:
        return f"typst/src_{self.lang}"
    def _refresh_tree(self) -> None:
        items: list[AuthorFileItem] = []

        # 1. Manuscript chapters (`typst/src_<lang>/*.typ`)
        src_dir = self.book.workspace_dir / self._src_rel_dir
        if src_dir.is_dir():
            all_typ = sorted(p.name for p in src_dir.glob("*.typ"))
            ordered_typ = sorted(all_typ, key=lambda n: (n != "main.typ", n))
            for name in ordered_typ:
                items.append(
                    AuthorFileItem(
                        rel_path=f"{self._src_rel_dir}/{name}",
                        display_name=name,
                        category="chapter",
                    )
                )

        # 2. Typst Layout Library (`typst/lib/*.typ`)
        lib_dir = self.book.workspace_dir / "typst" / "lib"
        if lib_dir.is_dir():
            for p in sorted(lib_dir.glob("*.typ")):
                items.append(
                    AuthorFileItem(
                        rel_path=f"typst/lib/{p.name}",
                        display_name=f"lib/{p.name}",
                        category="lib",
                    )
                )

        # 3. CSS-Stylesheets (`typst/lib/*.css` oder `styles/*.css`)
        for css_dir_rel in ("typst/lib", "styles"):
            css_dir = self.book.workspace_dir / css_dir_rel
            if css_dir.is_dir():
                for p in sorted(css_dir.glob("*.css")):
                    items.append(
                        AuthorFileItem(
                            rel_path=f"{css_dir_rel}/{p.name}",
                            display_name=f"css/{p.name}",
                            category="css",
                        )
                    )

        self.state.files = items

        img_dir = self.book.workspace_dir / "typst" / "images"
        if img_dir.is_dir():
            self.state.images = sorted(
                f"images/{p.name}" for p in img_dir.iterdir() if p.is_file()
            )
        else:
            self.state.images = []

    def _sync_workspace_flags(self) -> None:
        self.state.conflicts = list(self.book.conflicts)
        self.state.dirty_files = [
            r.path for r in self.book.records.values() if r.state == "updated"
        ]

    def _resolve_file_item(self, path_or_name: str) -> AuthorFileItem | None:
        for item in self.state.files:
            if item.rel_path == path_or_name or item.display_name == path_or_name:
                return item
        return None

    def select_file(self, path_or_name: str) -> AuthorState:
        item = self._resolve_file_item(path_or_name)
        rel_path = item.rel_path if item else f"{self._src_rel_dir}/{path_or_name}"
        category = item.category if item else "chapter"

        self.state.active_file = rel_path
        self.state.active_category = category
        full_path = self.book.workspace_dir / rel_path
        if not full_path.is_file():
            self.state.editor_text = ""
            self.state.outline = []
            self.state.lint_error = f"File not found: {rel_path}"
            return self.state

        content = full_path.read_text(encoding="utf-8")
        self.state.editor_text = content
        self._lint_and_extract_outline(content, rel_path, category)
        self.state.status_message = f"Open: {rel_path}"
        return self.state

    def _lint_and_extract_outline(self, content: str, filename: str, category: str) -> bool:
        if category == "css":
            self.state.lint_error = None
            self.state.outline = ["(CSS Stylesheet)"]
            return True

        if category == "lib":
            # In `typst/lib/*.typ`, `#for`/`#let`/`#show` are allowed for layout macros -> check only for syntax errors
            from source.core.parser import _PARSER, _find_error_node
            src_bytes = content.encode("utf-8")
            tree = _PARSER.parse(src_bytes)
            if tree.root_node.has_error:
                err = _find_error_node(tree.root_node)
                line_no = (err.start_point[0] + 1) if err else 1
                self.state.lint_error = f"[{filename}:{line_no}] Typst syntax error in library file"
                return False
            self.state.lint_error = None
            self.state.outline = ["(Typst Layout / Theme Library)"]
            return True

        # Chapter: Full Book-Flow Subset Linter + Table of Contents
        try:
            blocks = parse_document(content, filename=filename)
        except TypstSubsetError as exc:
            self.state.lint_error = str(exc)
            return False

        self.state.lint_error = None
        self.state.outline = [
            f"{'  ' * (b.level - 1)}{b.text}"
            for b in blocks
            if isinstance(b, HeadingBlock)
        ]
        return True

    def save_document(self, content: str, *, auto_preview: bool = False) -> AuthorState:
        rel_path = self.state.active_file
        if not rel_path:
            return self.state

        self.state.editor_text = content
        is_valid = self._lint_and_extract_outline(content, rel_path, self.state.active_category)

        self.book.write_text(rel_path, content)
        self.book.save_local()
        self._sync_workspace_flags()

        if not is_valid:
            self.state.status_message = f"SAVED {rel_path} WITH LINT-WARNING"
            return self.state

        self.state.status_message = f"Saved: {rel_path}"
        if auto_preview:
            self.build_and_preview_pdf()
        return self.state

    def create_file(
        self,
        filename: str,
        *,
        category: str = "chapter",
        initial_heading: str = "New Chapter",
    ) -> AuthorState:
        """Creates a new chapter (`chapter`) or Typst layout library module (`lib`)."""
        clean = filename.strip()
        if not clean:
            raise ValueError("File name must not be empty.")
        if category not in ("chapter", "lib"):
            raise ValueError(f"Unsupported file category for Author Studio: '{category}'")

        if not clean.endswith(".typ"):
            clean += ".typ"

        if category == "lib":
            rel_path = f"typst/lib/{clean}"
            template = f"// {clean} — Book-Flow Typst Layout Module\n"
        else:
            rel_path = f"{self._src_rel_dir}/{clean}"
            slug = clean.removesuffix(".typ").replace("-", "_")
            template = f"= {initial_heading} <sec_{slug}>\n\n"

        if (self.book.workspace_dir / rel_path).exists():
            raise FileExistsError(f"File already exists: {rel_path}")

        self.book.write_text(rel_path, template)
        self.book.save_local()
        self._refresh_tree()
        self._sync_workspace_flags()
        self.select_file(rel_path)
        self.state.status_message = f"Created: {rel_path}"
        return self.state


    def next_file(self) -> AuthorState:
        if not self.state.files:
            return self.state
        paths = [f.rel_path for f in self.state.files]
        try:
            idx = paths.index(self.state.active_file)
        except ValueError:
            idx = -1
        return self.select_file(paths[(idx + 1) % len(paths)])

    def prev_file(self) -> AuthorState:
        if not self.state.files:
            return self.state
        paths = [f.rel_path for f in self.state.files]
        try:
            idx = paths.index(self.state.active_file)
        except ValueError:
            idx = 0
        return self.select_file(paths[(idx - 1) % len(paths)])


    def create_chapter(self, filename: str, initial_heading: str = "New Chapter") -> AuthorState:
        """Creates a new `.typ` file in `typst/src_<lang>/` and opens it."""
        clean_name = filename.strip()
        if not clean_name.endswith(".typ"):
            clean_name += ".typ"
        rel_path = f"{self._src_rel_dir}/{clean_name}"
        if (self.book.workspace_dir / rel_path).exists():
            self.state.status_message = f"File already exists: {clean_name}"
            return self.state

        slug = clean_name.removesuffix(".typ").replace("-", "_")
        template = f"= {initial_heading} <sec_{slug}>\n\n"
        self.book.write_text(rel_path, template)
        self._refresh_tree()
        self._sync_workspace_flags()
        self.select_file(clean_name)
        self.state.status_message = f"Created {clean_name}"
        return self.state

    def commit_and_sync(self, message: str = "Author update") -> AuthorState:
        delta_path = self.book.commit(message=message)
        applied = self.book.sync_now()
        self._refresh_tree()
        self._sync_workspace_flags()
        self.state.status_message = (
            f"Committed ({'enqueued' if delta_path else 'no local changes'}), "
            f"synced {len(applied)} incoming delta(s)."
        )
        return self.state

    def build_and_preview_pdf(self, *, open_viewer: bool = True) -> Path:
        """Compiles `typst/src_<lang>/main.typ` to PDF and refreshes SumatraPDF on Windows."""
        pdf_path = self.book.produce_deliverable(
            self.preview_dir,
            target_lang=self.lang,
            fmt="pdf",
        )
        if open_viewer:
            launched = open_or_refresh_pdf(pdf_path, reuse_instance=True)
            self.state.status_message = (
                f"PDF updated -> SumatraPDF refreshed ({pdf_path.name})"
                if launched
                else f"PDF built at {pdf_path} (SumatraPDF not found)"
            )
        return pdf_path

    def _update_main_typ_include(self, old_name: str, new_name: str | None) -> None:
        """Updates or removes `#include "<old_name>"` inside `typst/src_<lang>/main.typ`."""
        main_rel = f"{self._src_rel_dir}/main.typ"
        main_path = self.book.workspace_dir / main_rel
        if not main_path.is_file() or not self.book.can_actor_modify(self.book.actor_id, main_rel):
            return
        lines = main_path.read_text(encoding="utf-8").splitlines()
        updated: list[str] = []
        changed = False
        for line in lines:
            if f'"{old_name}"' in line and "#include" in line:
                changed = True
                if new_name is not None:
                    updated.append(line.replace(f'"{old_name}"', f'"{new_name}"'))
            else:
                updated.append(line)
        if changed:
            self.book.write_text(main_rel, "\n".join(updated) + "\n")

    def rename_file(self, old_rel_path: str, new_filename: str) -> AuthorState:
        """Renames a chapter/lib/css file, updates `main.typ` includes and matching XLIFF filenames."""
        item = self._resolve_file_item(old_rel_path)
        if item is None:
            raise FileNotFoundError(f"File not found: {old_rel_path}")
        if item.display_name == "main.typ":
            raise ValueError("Cannot rename 'main.typ'.")

        clean = Path(new_filename.strip()).name
        if not clean:
            raise ValueError("New file name must not be empty.")
        expected_ext = ".css" if item.category == "css" else ".typ"
        if not clean.endswith(expected_ext):
            clean += expected_ext

        parent_rel = str(Path(item.rel_path).parent).replace("\\", "/")
        new_rel_path = f"{parent_rel}/{clean}"
        if new_rel_path == item.rel_path:
            return self.state
        if (self.book.workspace_dir / new_rel_path).exists():
            raise FileExistsError(f"Target file already exists: {new_rel_path}")

        content = self.book.read_text(item.rel_path)
        self.book.write_text(new_rel_path, content)
        self.book.delete_file(item.rel_path)

        if item.category == "chapter":
            old_name = Path(item.rel_path).name
            self._update_main_typ_include(old_name, clean)
            old_stem = Path(old_name).stem
            new_stem = Path(clean).stem
            i18n_dir = self.book.workspace_dir / "i18n"
            if i18n_dir.is_dir():
                for xlf in sorted(i18n_dir.glob(f"target_*/{old_stem}_*.xlf")):
                    lang = xlf.parent.name.removeprefix("target_")
                    old_xlf_rel = f"i18n/target_{lang}/{xlf.name}"
                    new_xlf_rel = f"i18n/target_{lang}/{new_stem}_{lang}.xlf"
                    if self.book.can_actor_modify(self.book.actor_id, old_xlf_rel):
                        self.book.write_text(new_xlf_rel, xlf.read_text(encoding="utf-8"))
                        self.book.delete_file(old_xlf_rel)

        self.book.save_local()
        self._refresh_tree()
        self._sync_workspace_flags()
        self.select_file(new_rel_path)
        self.state.status_message = f"Renamed to: {new_rel_path}"
        return self.state

    def delete_file(self, rel_path: str) -> AuthorState:
        """Deletes a chapter/lib/css file (except `main.typ`), cleans `main.typ` & XLIFFs, and saves."""
        item = self._resolve_file_item(rel_path)
        if item is None:
            raise FileNotFoundError(f"File not found: {rel_path}")
        if item.display_name == "main.typ":
            raise ValueError("Cannot delete 'main.typ'.")

        self.book.delete_file(item.rel_path)
        if item.category == "chapter":
            old_name = Path(item.rel_path).name
            self._update_main_typ_include(old_name, None)
            old_stem = Path(old_name).stem
            i18n_dir = self.book.workspace_dir / "i18n"
            if i18n_dir.is_dir():
                for xlf in sorted(i18n_dir.glob(f"target_*/{old_stem}_*.xlf")):
                    lang = xlf.parent.name.removeprefix("target_")
                    old_xlf_rel = f"i18n/target_{lang}/{xlf.name}"
                    if self.book.can_actor_modify(self.book.actor_id, old_xlf_rel):
                        self.book.delete_file(old_xlf_rel)

        self.book.save_local()
        self._refresh_tree()
        self._sync_workspace_flags()

        if self.state.active_file == item.rel_path:
            if self.state.files:
                self.select_file(self.state.files[0].rel_path)
            else:
                self.state.active_file = ""
                self.state.editor_text = ""
                self.state.outline = []

        self.state.status_message = f"Deleted: {item.rel_path}"
        return self.state

    def resolve_page_for_line(self, line_number: int) -> int | None:
        """
        Extracts clean prose from the line at (or nearest to) `line_number`
        and searches the compiled preview PDF via `pypdf` for its 1-based page number.
        """
        from pypdf import PdfReader

        pdf_path = self.preview_dir / f"{self.book.book_id}_{self.lang}.pdf"
        if not pdf_path.is_file():
            return None

        lines = self.state.editor_text.splitlines()
        if not lines:
            return None

        def _clean_typst_line(raw: str) -> str:
            s = raw.strip()
            if not s or s.startswith(("//", "#import", "#set", "#show", "#v(", "#pagebreak")):
                return ""
            # Strip trailing `<label>`
            s = re.sub(r"\s*<[a-zA-Z0-9_.:-]+>\s*$", "", s)
            # Strip leading heading `=` or list markers `-` / `+`
            s = re.sub(r"^(?:=+|-|\+)\s+", "", s)
            # Extract text inside `#macro(...)[Text]`
            m = re.search(r"#[a-zA-Z0-9_-]+(?:\([^)]*\))?\[(.+?)\]", s)
            if m:
                s = m.group(1)
            # Strip inline Typst formatting `*`, `_`, `` ` ``
            s = re.sub(r"[*_`]", "", s)
            # Normalize whitespace
            return " ".join(s.split()).strip()

        idx = max(0, min(line_number - 1, len(lines) - 1))
        candidates: list[str] = []
        # Search outward from cursor line (0, -1, +1, -2, +2, ...)
        for offset in range(len(lines)):
            for cand_idx in ([idx] if offset == 0 else [idx - offset, idx + offset]):
                if 0 <= cand_idx < len(lines):
                    cleaned = _clean_typst_line(lines[cand_idx])
                    if len(cleaned) >= 12:
                        candidates.append(cleaned)
            if len(candidates) >= 3:
                break

        if not candidates:
            return None

        reader = PdfReader(str(pdf_path))
        pages_text = [
            " ".join((page.extract_text() or "").split())
            for page in reader.pages
        ]

        # Skip TOC pages (first 3 pages) when matching body headings/text unless only found there
        for snippet in candidates:
            needle = snippet[:55]
            body_hits = [
                p_idx + 1
                for p_idx, p_txt in enumerate(pages_text)
                if p_idx >= 2 and needle in p_txt
            ]
            if body_hits:
                return body_hits[0]
            any_hits = [
                p_idx + 1
                for p_idx, p_txt in enumerate(pages_text)
                if needle in p_txt
            ]
            if any_hits:
                return any_hits[0]

        return None

    def add_image(self, filename: str, data: bytes) -> AuthorState:
        """Adds or updates an image under `typst/images/<filename>` and persists locally."""
        clean = Path(filename).name
        if not clean:
            raise ValueError("Image filename must not be empty.")
        if not data:
            raise ValueError("Uploaded image is empty.")

        rel_path = f"typst/images/{clean}"
        self.book.write_bytes(rel_path, data)
        self.book.save_local()
        self._refresh_tree()
        self._sync_workspace_flags()
        self.state.status_message = f"Added image: /images/{clean}"
        return self.state

    def rename_image(self, old_img_ref: str, new_filename: str) -> AuthorState:
        """Renames an image under `typst/images/` and updates `/images/<old>` references in `.typ` files."""
        old_name = Path(old_img_ref).name
        clean = Path(new_filename.strip()).name
        if not clean:
            raise ValueError("New image filename must not be empty.")
        if "." not in clean and "." in old_name:
            clean += Path(old_name).suffix

        old_rel = f"typst/images/{old_name}"
        new_rel = f"typst/images/{clean}"
        if old_rel == new_rel:
            return self.state

        src_file = self.book.workspace_dir / old_rel
        if not src_file.is_file():
            raise FileNotFoundError(f"Image not found: {old_rel}")
        if (self.book.workspace_dir / new_rel).exists():
            raise FileExistsError(f"Target image already exists: {new_rel}")

        self.book.write_bytes(new_rel, src_file.read_bytes())
        self.book.delete_file(old_rel)

        # Update `/images/<old_name>` references in writable `.typ` files
        typst_root = self.book.workspace_dir / "typst"
        if typst_root.is_dir():
            for typ_path in sorted(typst_root.rglob("*.typ")):
                rel_typ = typ_path.relative_to(self.book.workspace_dir).as_posix()
                if not self.book.can_actor_modify(self.book.actor_id, rel_typ):
                    continue
                txt = typ_path.read_text(encoding="utf-8")
                if f"/images/{old_name}" in txt:
                    self.book.write_text(rel_typ, txt.replace(f"/images/{old_name}", f"/images/{clean}"))

        self.book.save_local()
        self._refresh_tree()
        if self.state.active_file:
            self.select_file(self.state.active_file)
        self._sync_workspace_flags()
        self.state.status_message = f"Renamed image to: /images/{clean}"
        return self.state

    def delete_image(self, img_ref: str) -> AuthorState:
        """Deletes an image under `typst/images/` and persists locally."""
        old_name = Path(img_ref).name
        rel_path = f"typst/images/{old_name}"
        if not (self.book.workspace_dir / rel_path).is_file():
            raise FileNotFoundError(f"Image not found: {rel_path}")

        self.book.delete_file(rel_path)
        self.book.save_local()
        self._refresh_tree()
        self._sync_workspace_flags()
        self.state.status_message = f"Deleted image: /images/{old_name}"
        return self.state
