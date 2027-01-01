"""Shared typed TranslatorSession presenter for Textual TUI and NiceGUI."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from source.core.publishing import TypstSubsetError

from source.core.book_config import BookConfig

from source.core.living_book import LivingBook, WorkspaceFileRecord
from source.core.parser import extract_translatable_segments, parse_document, resolve_block_translations
from source.core.segmentation import SegmentationRule
from source.core.gen_typst import render_typst_file
from source.services.db import sqlite_connection, sqlite_transaction
from source.services.preview_viewer import open_or_refresh_pdf
from source.services.tm_repository import (
    TmMatch,
    export_chapter_to_xliff,
    find_fuzzy_matches,
    import_xliff_to_db,
    init_tm_schema,
    load_target_translations_from_db,
    sync_book_segments,
    upsert_tm_entry,
)

@dataclass
class SegmentItem:
    file_stem: str
    segment_key: str
    source_text: str
    target_text: str = ""
    status: str = "new"  # 'new' | 'translated'


@dataclass
class TranslatorState:
    book_id: str
    actor_id: str
    node_id: str
    source_lang: str
    target_lang: str
    chapter_stems: list[str] = field(default_factory=list)
    active_stem: str = ""
    segments: list[SegmentItem] = field(default_factory=list)
    selected_index: int = 0
    fuzzy_matches: list[TmMatch] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    dirty_files: list[str] = field(default_factory=list)
    status_message: str = "Ready"


class TranslatorSession:
    """
    Framework-agnostic presenter wrapping LivingBook, SQLite TM, AST parser,
    Typst preview compilation, and SumatraPDF auto-refresh.
    """

    def __init__(
        self,
        book: LivingBook,
        tm_db_path: Path,
        *,
        source_lang: str | None = None,
        target_lang: str | None = None,
        preview_dir: Path | None = None,
    ) -> None:
        self.book = book
        self.tm_db_path = Path(tm_db_path).resolve()
        self._requested_source_lang = source_lang
        self._requested_target_lang = target_lang
        self.source_lang = source_lang or "en"
        self.target_lang = target_lang or "de"
        self.preview_dir = (
            Path(preview_dir).resolve()
            if preview_dir
            else self.book.book_path.parent / ".build"
        )
        self.preview_dir.mkdir(parents=True, exist_ok=True)
        init_tm_schema(self.tm_db_path)

        self.state = TranslatorState(
            book_id=self.book.book_id,
            actor_id=self.book.actor_id,
            node_id=self.book.node_id,
            source_lang=self.source_lang,
            target_lang=self.target_lang,
        )

    def _load_book_config(self) -> BookConfig | None:
      return BookConfig.from_book(self.book)

    def _detect_languages(self) -> None:
      """Auto-detects source_lang and target_lang via BookConfig (`project` & `targets`) and `.book` folders."""
      cfg = self._load_book_config()

      # 1. Resolve source_lang
      if self._requested_source_lang:
        self.source_lang = self._requested_source_lang
      elif cfg is not None:
        self.source_lang = cfg.source_lang
      else:
        src_dirs = sorted((self.book.workspace_dir / "typst").glob("src_*"))
        if src_dirs:
          self.source_lang = src_dirs[0].name.removeprefix("src_")

      # 2. Resolve target_lang
      if self._requested_target_lang:
        self.target_lang = self._requested_target_lang
      elif cfg is not None and cfg.target_langs:
        self.target_lang = cfg.target_langs[0]
      else:
        xlf_dirs = sorted(
            d.name.removeprefix("target_")
            for d in (self.book.workspace_dir / "i18n").glob("target_*")
            if d.is_dir() and d.name.removeprefix("target_") != self.source_lang
        )
        if xlf_dirs:
          self.target_lang = xlf_dirs[0]
        else:
          self.target_lang = "en" if self.source_lang == "de" else "de"

      self.state.source_lang = self.source_lang
      self.state.target_lang = self.target_lang

    def _seed_bundled_xliffs(self) -> int:
        """Imports bundled `i18n/target_<target_lang>/*.xlf` units into SQLite TM on startup."""
        if self.source_lang == self.target_lang:
            return 0
        xlf_dir = self.book.workspace_dir / "i18n" / f"target_{self.target_lang}"
        if not xlf_dir.is_dir():
            return 0

        imported_total = 0
        for xlf_file in sorted(xlf_dir.glob("*.xlf")):
            stem = xlf_file.stem
            suffix = f"_{self.target_lang}"
            file_stem = stem[: -len(suffix)] if stem.endswith(suffix) else stem
            imported_total += import_xliff_to_db(
                self.tm_db_path,
                book_id=self.book.book_id,
                file_stem=file_stem,
                source_lang=self.source_lang,
                target_lang=self.target_lang,
                xliff_path=xlf_file,
            )
        return imported_total

    def open_book(self, *, online: bool = True) -> TranslatorState:
        """Loads `.book` into workspace, detects languages, seeds bundled XLIFFs, and indexes chapters."""
        applied = self.book.startup(online=online)
        self._detect_languages()
        self._refresh_chapters()

        rules = self._load_segmentation_rules()
        for stem in self.state.chapter_stems:
            typ_path = self.book.workspace_dir / "typst" / f"src_{self.source_lang}" / f"{stem}.typ"
            if typ_path.is_file():
                try:
                    blocks = parse_document(typ_path.read_text(encoding="utf-8"), filename=typ_path.name)
                    sync_book_segments(
                        self.tm_db_path,
                        book_id=self.book.book_id,
                        file_stem=stem,
                        source_lang=self.source_lang,
                        segments=extract_translatable_segments(blocks, rules=rules),
                    )
                except TypstSubsetError as exc:
                    self.state.status_message = f"Syntax error in {typ_path.name}: {exc}"
        imported = self._seed_bundled_xliffs()
        if self.state.chapter_stems:
            self.select_chapter(self.state.chapter_stems[0])
        self._sync_workspace_flags()

        notes = [f"Loaded '{self.book.book_id}' ({self.source_lang}->{self.target_lang})"]
        if applied:
            notes.append(f"applied {len(applied)} delta(s)")
        if imported:
            notes.append(f"seeded {imported} TM unit(s)")
        self.state.status_message = " | ".join(notes)
        return self.state

    def _refresh_chapters(self) -> None:
        src_dir = self.book.workspace_dir / "typst" / f"src_{self.source_lang}"
        if not src_dir.is_dir():
            candidates = sorted((self.book.workspace_dir / "typst").glob("src_*"))
            src_dir = candidates[0] if candidates else src_dir
        self.state.chapter_stems = sorted(
            p.stem for p in src_dir.glob("*.typ") if p.stem != "main"
        )

    def _sync_workspace_flags(self) -> None:
        self.state.conflicts = list(self.book.conflicts)
        self.state.dirty_files = [
            r.path for r in self.book.records.values() if r.state == "updated"
        ]

    def _load_segmentation_rules(self) -> list[SegmentationRule] | None:
      cfg = self._load_book_config()
      return (
          cfg.core_segmentation_rules(self.source_lang)
          if cfg is not None
          else None
      )

    def select_chapter(self, file_stem: str) -> TranslatorState:
        """Parses the chosen `.typ` chapter, syncs segments to SQLite, and loads translations."""
        self.state.active_stem = file_stem
        typ_path = (
            self.book.workspace_dir / "typst" / f"src_{self.source_lang}" / f"{file_stem}.typ"
        )
        if not typ_path.is_file():
            self.state.segments = []
            self.state.status_message = f"Chapter not found: {file_stem}.typ"
            return self.state
        try:
            blocks = parse_document(
                typ_path.read_text(encoding="utf-8"),
                filename=typ_path.name,
            )
        except TypstSubsetError as exc:
            self.state.status_message = f"Syntax error in {typ_path.name}: {exc}"
        extracted = extract_translatable_segments(blocks, rules=self._load_segmentation_rules())  # list[(segment_key, source_text)]

        sync_book_segments(
            self.tm_db_path,
            book_id=self.book.book_id,
            file_stem=file_stem,
            source_lang=self.source_lang,
            segments=extracted,
        )
        translations = load_target_translations_from_db(
            self.tm_db_path,
            book_id=self.book.book_id,
            file_stem=file_stem,
            source_lang=self.source_lang,
            target_lang=self.target_lang,
        )

        self.state.segments = [
            SegmentItem(
                file_stem=file_stem,
                segment_key=seg_key,
                source_text=src_text,
                target_text=translations.get(seg_key, ""),
                status="translated" if translations.get(seg_key) else "new",
            )
            for seg_key, src_text in extracted
        ]
        self.select_segment(0)
        return self.state

    def get_chapter_progress(self) -> dict[str, tuple[int, int]]:
        """Returns `{file_stem: (translated_count, total_count)}` for all chapters in `target_lang`."""
        progress: dict[str, tuple[int, int]] = {}
        with sqlite_connection(self.tm_db_path) as conn:
            rows = conn.execute(
                """
                SELECT s.file_stem,
                       COUNT(s.segment_key) AS total_cnt,
                       SUM(CASE WHEN t.target_text IS NOT NULL AND TRIM(t.target_text) != '' THEN 1 ELSE 0 END) AS trans_cnt
                FROM book_segments s
                LEFT JOIN book_translations t
                  ON t.book_id = s.book_id
                 AND t.file_stem = s.file_stem
                 AND t.segment_key = s.segment_key
                 AND t.target_lang = ?
                WHERE s.book_id = ? AND s.source_lang = ?
                GROUP BY s.file_stem
                """,
                (self.target_lang, self.book.book_id, self.source_lang),
            ).fetchall()
        for r in rows:
            progress[str(r["file_stem"])] = (int(r["trans_cnt"] or 0), int(r["total_cnt"] or 0))
        return progress


    def select_segment(self, index: int) -> TranslatorState:
        """Moves cursor to `index` and queries `token_sort_ratio` fuzzy matches from SQLite TM."""
        if not self.state.segments:
            self.state.selected_index = 0
            self.state.fuzzy_matches = []
            return self.state

        clamped = max(0, min(index, len(self.state.segments) - 1))
        self.state.selected_index = clamped
        current = self.state.segments[clamped]
        self.state.fuzzy_matches = find_fuzzy_matches(
            self.tm_db_path,
            source_lang=self.source_lang,
            target_lang=self.target_lang,
            query_text=current.source_text,
            min_score=75.0,
            limit=5,
        )
        return self.state

    @property
    def current_segment(self) -> SegmentItem | None:
        if not self.state.segments:
            return None
        return self.state.segments[self.state.selected_index]

    def next_segment(self, *, only_untranslated: bool = False) -> TranslatorState:
        """Advances selection to the next segment (optionally skipping already translated ones)."""
        total = len(self.state.segments)
        if total == 0:
            return self.state
        start = self.state.selected_index + 1
        if only_untranslated:
            for idx in range(start, total):
                if not self.state.segments[idx].target.strip():
                    return self.select_segment(idx)
        if start < total:
            return self.select_segment(start)
        return self.state

    def save_segment_translation(self, target_text: str, *, auto_preview: bool = False) -> TranslatorState:
        """Saves segment translation into SQLite TM + book_translations and exports XLIFF / target `.typ`."""
        seg = self.current_segment
        if seg is None:
            return self.state

        clean_target = target_text.strip()
        with sqlite_transaction(self.tm_db_path) as conn:
            conn.execute(
                """
                INSERT INTO book_translations
                    (book_id, file_stem, segment_key, target_lang, target_text, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(book_id, file_stem, segment_key, target_lang) DO UPDATE SET
                    target_text = excluded.target_text,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    self.book.book_id,
                    seg.file_stem,
                    seg.segment_key,
                    self.target_lang,
                    clean_target,
                    "translated" if clean_target else "new",
                ),
            )
            if clean_target:
                upsert_tm_entry(
                    conn,
                    source_lang=self.source_lang,
                    target_lang=self.target_lang,
                    source_text=seg.source_text,
                    target_text=clean_target,
                    origin="human",
                )

        # Update in-memory segment state
        self.state.segments[self.state.selected_index] = SegmentItem(
            file_stem=seg.file_stem,
            segment_key=seg.segment_key,
            source_text=seg.source_text,
            target_text=clean_target,
            status="translated" if clean_target else "new",
        )

        # 1. Export updated XLIFF into `.book` workspace (for translators & originators)
        xlf_rel = f"i18n/target_{self.target_lang}/{seg.file_stem}_{self.target_lang}.xlf"
        if self.book.can_actor_modify(self.book.actor_id, xlf_rel):
            xlf_out = self.book.workspace_dir / xlf_rel
            ordered_segments = [(s.segment_key, s.source_text) for s in self.state.segments]
            export_chapter_to_xliff(
                db_path=self.tm_db_path,
                book_id=self.book.book_id,
                file_stem=seg.file_stem,
                source_lang=self.source_lang,
                target_lang=self.target_lang,
                ordered_segments=ordered_segments,
                out_xliff_path=xlf_out,
            )
            self.book.write_text(xlf_rel, xlf_out.read_text(encoding="utf-8"))

        # 2. Reconstruct target `.typ` in workspace if actor has write permissions on `typst/src_<lang>/`
        self._write_target_typst_to_workspace(seg.file_stem)
        self.book.save_local()
        self._sync_workspace_flags()

        self.state.status_message = f"Saved [{seg.segment_key}]"
        if auto_preview:
            self.build_and_preview_pdf()
        return self.state

    def _write_target_typst_to_workspace(self, file_stem: str) -> None:
        """Materializes translated `.typ` into workspace if the active actor has write rights on `typst/src_<lang>/`."""
        rel_target = f"typst/src_{self.target_lang}/{file_stem}.typ"
        if not self.book.can_actor_modify(self.book.actor_id, rel_target):
            return

        rel_src = f"typst/src_{self.source_lang}/{file_stem}.typ"
        src_path = self.book.workspace_dir / rel_src
        if not src_path.is_file():
            return

        blocks = parse_document(src_path.read_text(encoding="utf-8"), filename=src_path.name)
        translations = load_target_translations_from_db(
            self.tm_db_path,
            book_id=self.book.book_id,
            file_stem=file_stem,
            source_lang=self.source_lang,
            target_lang=self.target_lang,
        )
        rendered = render_typst_file(
            filename=src_path.name,
            blocks=blocks,
            translations=translations,
            source_lang=self.source_lang,
            target_lang=self.target_lang,
        )
        self.book.write_text(rel_target, rendered)

    def commit_and_sync(self, message: str = "Studio update") -> TranslatorState:
        """Commits local workspace deltas to peer outboxes and pulls/consumes peer inboxes."""
        delta_path = self.book.commit(message=message)
        applied = self.book.sync_now()
        self._sync_workspace_flags()
        self.state.status_message = (
            f"Committed ({'enqueued' if delta_path else 'no local changes'}), "
            f"synced {len(applied)} incoming delta(s)."
        )
        return self.state

    def build_and_preview_pdf(self, *, open_viewer: bool = True) -> Path:
        """Renders target PDF into `.build/` and triggers SumatraPDF reload on Windows."""
        self._materialize_all_target_typst()
        pdf_path = self.book.produce_deliverable(
            self.preview_dir,
            target_lang=self.target_lang,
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

    def next_chapter(self) -> TranslatorState:
        """Switches to the next chapter in `chapter_stems`."""
        if not self.state.chapter_stems:
            return self.state
        try:
            idx = self.state.chapter_stems.index(self.state.active_stem)
        except ValueError:
            idx = -1
        next_stem = self.state.chapter_stems[(idx + 1) % len(self.state.chapter_stems)]
        self.select_chapter(next_stem)
        self.state.status_message = f"Chapter: {next_stem}"
        return self.state

    def prev_chapter(self) -> TranslatorState:
        """Switches to the previous chapter in `chapter_stems`."""
        if not self.state.chapter_stems:
            return self.state
        try:
            idx = self.state.chapter_stems.index(self.state.active_stem)
        except ValueError:
            idx = 0
        prev_stem = self.state.chapter_stems[(idx - 1) % len(self.state.chapter_stems)]
        self.select_chapter(prev_stem)
        self.state.status_message = f"Chapter: {prev_stem}"
        return self.state

    def resolve_conflict(self, conflict_rel_path: str, *, accept_remote: bool) -> TranslatorState:
        """
        Resolves a `.conflict.<actor>` file in the LivingBook workspace:
        - `accept_remote=True`: overwrites the base file with the incoming `.conflict.<actor>` content.
        - `accept_remote=False`: keeps the local base file and discards the `.conflict.<actor>` file.
        """
        if ".conflict." not in conflict_rel_path:
            raise ValueError(f"Not a conflict file: {conflict_rel_path}")

        base_rel_path = conflict_rel_path.split(".conflict.", 1)[0]
        if accept_remote:
            remote_content = self.book.read_text(conflict_rel_path)
            self.book.write_text(base_rel_path, remote_content)

        self.book.delete_file(conflict_rel_path)
        if conflict_rel_path in self.book.conflicts:
            self.book.conflicts.remove(conflict_rel_path)

        self._refresh_chapters()
        if self.state.active_stem:
            self.select_chapter(self.state.active_stem)
        self._sync_workspace_flags()
        choice = "accepted remote" if accept_remote else "kept local"
        self.state.status_message = f"Resolved conflict ({choice}): {base_rel_path}"
        return self.state

    def _materialize_all_target_typst(self) -> None:
        """
        Ensures every `.typ` file from `src_<source_lang>` (including `main.typ`)
        is reconstructed in `src_<target_lang>` before Typst compiles a PDF.
        """
        src_dir = self.book.workspace_dir / "typst" / f"src_{self.source_lang}"
        if not src_dir.is_dir():
            return
        for typ_file in sorted(src_dir.glob("*.typ")):
            self._write_target_typst_to_workspace(typ_file.stem)

    def available_target_langs(self) -> list[str]:
      """Returns all configured target languages from BookConfig (`targets`) and `i18n/target_*`."""
      langs: list[str] = []
      cfg = self._load_book_config()
      if cfg is not None:
        for lang in cfg.target_langs:
          if lang != self.source_lang and lang not in langs:
            langs.append(lang)

      i18n_dir = self.book.workspace_dir / "i18n"
      if i18n_dir.is_dir():
        for d in sorted(i18n_dir.glob("target_*")):
          if d.is_dir():
            lang = d.name.removeprefix("target_")
            if lang and lang != self.source_lang and lang not in langs:
              langs.append(lang)

      if self.target_lang and self.target_lang not in langs:
        langs.append(self.target_lang)
      return langs or ["en"]

    def set_target_lang(self, target_lang: str) -> TranslatorState:
        """Switches the active target language (`en`, `ru`, ...) and reloads the current chapter."""
        clean = target_lang.strip().lower()
        if not clean or clean == self.source_lang:
            return self.state
        self.target_lang = clean
        self.state.target_lang = clean
        self._seed_bundled_xliffs()
        stem = self.state.active_stem or (self.state.chapter_stems[0] if self.state.chapter_stems else "main")
        self.select_chapter(stem)
        self.state.status_message = f"Target language: [{clean}]"
        return self.state

    def search_across_chapters(self, query: str) -> list[tuple[str, int, str]]:
        """Searches `query` (case-insensitive) in source & target across all chapters.
        Returns `[(file_stem, segment_index_in_chapter, preview_text), ...]`.
        """
        needle = query.strip().lower()
        if not needle:
            return []

        hits: list[tuple[str, int, str]] = []
        with sqlite_connection(self.tm_db_path) as conn:
            rows = conn.execute(
                """
                SELECT s.file_stem, s.seq_order, s.segment_key, s.source_text, COALESCE(t.target_text, '') AS target_text
                FROM book_segments s
                LEFT JOIN book_translations t
                  ON t.book_id = s.book_id
                 AND t.file_stem = s.file_stem
                 AND t.segment_key = s.segment_key
                 AND t.target_lang = ?
                WHERE s.book_id = ? AND s.source_lang = ?
                ORDER BY s.file_stem, s.seq_order
                """,
                (self.target_lang, self.book.book_id, self.source_lang),
            ).fetchall()

        per_stem_idx: dict[str, int] = {}
        for r in rows:
            stem = str(r["file_stem"])
            idx = per_stem_idx.get(stem, 0)
            per_stem_idx[stem] = idx + 1

            src = str(r["source_text"] or "")
            tgt = str(r["target_text"] or "")
            key = str(r["segment_key"] or "")
            if needle in src.lower() or needle in tgt.lower() or needle in key.lower():
                preview = tgt if needle in tgt.lower() else src
                hits.append((stem, idx, preview[:80]))
        return hits
