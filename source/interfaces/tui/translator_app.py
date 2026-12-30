"""Keyboard-driven Textual TUI for Book-Flow authoring & translation."""

from __future__ import annotations

from pathlib import Path

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Header, Label, Static, TextArea

from source.core.living_book import LivingBook
from source.services.translator_session import TranslatorSession

from textual import events

class StudioEditor(TextArea):
    """TextArea that yields `Escape` back to the app's Command Mode."""

    def on_key(self, event: events.Key) -> None:
        if event.key == "escape":
            event.stop()
            event.prevent_default()
            self.app.action_command_mode()  # type: ignore[attr-defined]


class BookFlowTranslatorTuiApp(App[None]):
    """Keyboard-first CAT & authoring studio backed by LivingBook + SumatraPDF."""

    CSS = """
    Screen { layout: vertical; }
    #workspace { height: 1fr; }
    #left-pane { width: 42%; border: solid $primary; }
    #right-pane { width: 58%; layout: vertical; }
    #source-box { height: 28%; border: solid $accent; padding: 1; }
    #editor-box { height: 42%; border: solid $success; }
    #tm-box { height: 30%; border: solid $warning; padding: 0 1; }
    #status-bar { height: 1; background: $surface; color: $text-muted; padding: 0 1; }
    """

    BINDINGS = [
        # Works everywhere (even while typing inside TextArea)
        Binding("ctrl+s", "save_segment", "Save", priority=True),
        Binding("ctrl+enter", "save_and_next", "Save & Next", priority=True),
        Binding("ctrl+right", "next_segment", "Next Seg", priority=True),
        Binding("ctrl+left", "prev_segment", "Prev Seg", priority=True),
        Binding("escape", "command_mode", "Cmd Mode", priority=True),
        Binding("ctrl+q", "quit", "Quit", priority=True),
        # Works when not typing in TextArea (after pressing Esc)
        Binding("i", "edit_mode", "Edit"),
        Binding("enter", "edit_mode", "Edit"),
        Binding("a", "save_and_next", "Save & Next"),
        Binding("l", "cycle_target_lang", "Switch Lang"),
        Binding("n", "next_segment", "Next"),
        Binding("p", "prev_segment", "Prev"),
        Binding("]", "next_chapter", "Next Ch"),
        Binding("[", "prev_chapter", "Prev Ch"),
        Binding("1", "apply_tm(0)", "TM #1"),
        Binding("2", "apply_tm(1)", "TM #2"),
        Binding("3", "apply_tm(2)", "TM #3"),
        Binding("v", "preview_pdf", "PDF Preview"),
        Binding("y", "sync_book", "Sync"),
        Binding("c", "resolve_conflict_remote", "Accept Conflict"),
    ]


    def __init__(self, session: TranslatorSession) -> None:
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="workspace"):
            with Vertical(id="left-pane"):
                yield Label("Segments", id="chapter-label")
                yield DataTable(id="segment-table", cursor_type="row")
            with Vertical(id="right-pane"):
                yield Static("", id="source-box")
                yield StudioEditor("", id="editor-box")
                yield Static("Fuzzy TM Matches (F1-F3 to insert):", id="tm-box")
        yield Static("Ready", id="status-bar", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#segment-table", DataTable)
        table.add_columns("#", "Key", "St", "Source Preview")
        self.session.open_book(online=True)
        self._refresh_all()
        self.query_one("#editor-box", StudioEditor).focus()

    def _refresh_all(self) -> None:
        st = self.session.state
        self.title = f"Book-Flow Studio — {st.book_id} [{st.source_lang}->{st.target_lang}]"
        self.query_one("#chapter-label", Label).update(
            f"Chapter: {st.active_stem or '(none)'} ({len(st.segments)} segments)"
        )

        table = self.query_one("#segment-table", DataTable)
        table.clear()
        for idx, seg in enumerate(st.segments):
            mark = "✓" if seg.status == "translated" else "•"
            snippet = seg.source_text.replace("\n", " ")[:48]
            table.add_row(str(idx + 1), seg.segment_key, mark, snippet, key=str(idx))

        if st.segments:
            table.move_cursor(row=st.selected_index)
        self._refresh_active_segment()
        self._refresh_status()

    def _refresh_active_segment(self) -> None:
        seg = self.session.current_segment
        src_box = self.query_one("#source-box", Static)
        editor = self.query_one("#editor-box", StudioEditor)
        tm_box = self.query_one("#tm-box", Static)

        if seg is None:
            src_box.update("(No segment selected)")
            editor.text = ""
            tm_box.update("No TM matches.")
            return

        src_box.update(f"[b]{seg.segment_key}[/b]\n{seg.source_text}")
        editor.text = seg.target_text

        matches = self.session.state.fuzzy_matches
        if not matches:
            tm_box.update("TM Fuzzy Matches: (none >= 75%)")
        else:
            lines = ["TM Fuzzy Matches (press 1–3 in Cmd Mode to insert):"]
            for idx, m in enumerate(matches[:3], start=1):
                lines.append(f"  [{idx}] ({m.score:.0f}% | {m.origin}) {m.target_text}")
            tm_box.update("\n".join(lines))

    def _refresh_status(self) -> None:
        st = self.session.state
        conflict_tag = f" | CONFLICTS: {len(st.conflicts)}" if st.conflicts else ""
        dirty_tag = f" | Dirty: {len(st.dirty_files)}" if st.dirty_files else ""
        self.query_one("#status-bar", Static).update(
            f"{st.status_message}{dirty_tag}{conflict_tag}"
        )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.row_key.value is not None:
            self.session.select_segment(int(event.row_key.value))
            self._refresh_active_segment()

    def action_command_mode(self) -> None:
        """Moves focus from editor to segment table so single-letter hotkeys work."""
        self.query_one("#segment-table", DataTable).focus()
        self.session.state.status_message = (
            "CMD MODE: [i/Enter] Edit | [n/p] Seg | [/] Ch | [1-3] TM | [s] Save | [v] PDF | [y] Sync"
        )
        self._refresh_status()

    def action_edit_mode(self) -> None:
        """Focuses the translation editor."""
        self.query_one("#editor-box", StudioEditor).focus()
        self.session.state.status_message = "EDIT MODE: [Esc] Command Mode | [Ctrl+S] Save | [Ctrl+Left/Right] Seg"
        self._refresh_status()

    def action_save_segment(self) -> None:
        editor = self.query_one("#editor-box", StudioEditor)
        self.session.save_segment_translation(editor.text, auto_preview=False)
        self._refresh_all()

    def action_save_and_next(self) -> None:
        editor = self.query_one("#editor-box", StudioEditor)
        self.session.save_segment_translation(editor.text, auto_preview=False)
        self.session.select_segment(self.session.state.selected_index + 1)
        self._refresh_all()

    def action_preview_pdf(self) -> None:
        editor = self.query_one("#editor-box", StudioEditor)
        self.session.save_segment_translation(editor.text, auto_preview=True)
        self._refresh_status()

    def action_sync_book(self) -> None:
        self.session.commit_and_sync("TUI session sync")
        self._refresh_all()

    def action_next_segment(self) -> None:
        self.session.select_segment(self.session.state.selected_index + 1)
        self._refresh_all()

    def action_prev_segment(self) -> None:
        self.session.select_segment(self.session.state.selected_index - 1)
        self._refresh_all()

    def action_apply_tm(self, match_idx: int) -> None:
        matches = self.session.state.fuzzy_matches
        if 0 <= match_idx < len(matches):
            editor = self.query_one("#editor-box", StudioEditor)
            editor.text = matches[match_idx].target_text
            self.session.state.status_message = (
                f"Inserted TM #{match_idx + 1} ({matches[match_idx].score:.0f}%)"
            )
            self._refresh_status()

    def action_next_chapter(self) -> None:
        self.session.next_chapter()
        self._refresh_all()

    def action_prev_chapter(self) -> None:
        self.session.prev_chapter()
        self._refresh_all()

    def action_resolve_conflict_local(self) -> None:
        if not self.session.state.conflicts:
            self.session.state.status_message = "No active conflicts."
            self._refresh_status()
            return
        self.session.resolve_conflict(self.session.state.conflicts[0], accept_remote=False)
        self._refresh_all()

    def action_resolve_conflict_remote(self) -> None:
        if not self.session.state.conflicts:
            self.session.state.status_message = "No active conflicts."
            self._refresh_status()
            return
        self.session.resolve_conflict(self.session.state.conflicts[0], accept_remote=True)
        self._refresh_all()

    def action_cycle_target_lang(self) -> None:
        langs = self.session.available_target_langs()
        if len(langs) <= 1:
            self.session.state.status_message = f"Only one target language configured ({self.session.target_lang})."
            self._refresh_status()
            return
        cur_idx = langs.index(self.session.target_lang) if self.session.target_lang in langs else -1
        next_lang = langs[(cur_idx + 1) % len(langs)]
        self.session.set_target_lang(next_lang)
        self._refresh_all()

def launch_tui(
    book_path: Path,
    tm_db_path: Path,
    *,
    node_id: str = "win-studio",
    actor_id: str = "originator@local",
    source_lang: str = "en",
    target_lang: str = "de",
) -> None:
    with LivingBook(book_path, node_id=node_id, actor_id=actor_id) as book:
        session = TranslatorSession(
            book,
            tm_db_path,
            source_lang=source_lang,
            target_lang=target_lang,
        )
        BookFlowTranslatorTuiApp(session).run()
