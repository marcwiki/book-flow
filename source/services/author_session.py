"""Framework-agnostic presenter for monolingual Typst manuscript authoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import yaml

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
    files: list[str] = field(default_factory=list)          # e.g. ["main.typ", "01_first_page.typ", ...]
    images: list[str] = field(default_factory=list)         # e.g. ["images/author_appearance.png", ...]
    active_file: str = ""
    editor_text: str = ""
    outline: list[str] = field(default_factory=list)        # Extracted headings from current file
    lint_error: str | None = None
    conflicts: list[str] = field(default_factory=list)
    dirty_files: list[str] = field(default_factory=list)
    status_message: str = "Ready"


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
                (f for f in self.state.files if f != "main.typ"),
                self.state.files[0],
            )
            self.select_file(first_chapter)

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
        src_dir = self.book.workspace_dir / self._src_rel_dir
        if src_dir.is_dir():
            all_typ = sorted(p.name for p in src_dir.glob("*.typ"))
            self.state.files = sorted(all_typ, key=lambda n: (n != "main.typ", n))
        else:
            self.state.files = []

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

    def select_file(self, filename: str) -> AuthorState:
        """Loads a `.typ` file into the editor and runs initial AST outline/lint inspection."""
        self.state.active_file = filename
        rel_path = f"{self._src_rel_dir}/{filename}"
        full_path = self.book.workspace_dir / rel_path
        if not full_path.is_file():
            self.state.editor_text = ""
            self.state.outline = []
            self.state.lint_error = f"File not found: {rel_path}"
            return self.state

        content = full_path.read_text(encoding="utf-8")
        self.state.editor_text = content
        self._lint_and_extract_outline(content, filename)
        self.state.status_message = f"Opened {filename}"
        return self.state

    def _lint_and_extract_outline(self, content: str, filename: str) -> bool:
        """Validates Typst subset rules via Tree-sitter and extracts section headings."""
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

    def next_file(self) -> AuthorState:
        if not self.state.files:
            return self.state
        try:
            idx = self.state.files.index(self.state.active_file)
        except ValueError:
            idx = -1
        return self.select_file(self.state.files[(idx + 1) % len(self.state.files)])

    def prev_file(self) -> AuthorState:
        if not self.state.files:
            return self.state
        try:
            idx = self.state.files.index(self.state.active_file)
        except ValueError:
            idx = 0
        return self.select_file(self.state.files[(idx - 1) % len(self.state.files)])

    def save_document(self, content: str, *, auto_preview: bool = False) -> AuthorState:
        """Lints via Tree-sitter AST, writes `.typ` to LivingBook workspace, and optionally previews PDF."""
        filename = self.state.active_file
        if not filename:
            return self.state

        self.state.editor_text = content
        is_valid = self._lint_and_extract_outline(content, filename)

        rel_path = f"{self._src_rel_dir}/{filename}"
        self.book.write_text(rel_path, content)
        self._sync_workspace_flags()

        if not is_valid:
            self.state.status_message = f"Saved {filename} WITH LINT WARNING (see banner)"
            return self.state

        self.state.status_message = f"Saved {filename} (AST OK)"
        if auto_preview:
            self.build_and_preview_pdf()
        return self.state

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
