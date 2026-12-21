"""Keyboard-driven Textual TUI for monolingual Typst manuscript authoring."""

from __future__ import annotations

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Header, Label, Static, TextArea
from tree_sitter_language_pack import get_language

from source.services.author_session import AuthorSession

TYPST_HIGHLIGHT_QUERY = """
(heading) @heading
(comment) @comment
(label) @tag
(string) @string
(number) @number
(math) @string.special
(call item: (ident) @function)
(ident) @variable
["#" "[" "]" "(" ")" "{" "}"] @punctuation.bracket
"""

class AuthorEditor(TextArea):
    """Full-chapter Typst editor with Tree-sitter syntax highlighting and Esc Command Mode."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        try:
            typst_lang = get_language("typst")
            self.register_language("typst", typst_lang, TYPST_HIGHLIGHT_QUERY)
            self.language = "typst"
        except Exception:
            # Graceful fallback if tree-sitter-language-pack is unavailable
            pass

    def on_key(self, event: events.Key) -> None:
        if event.key == "escape":
            event.stop()
            event.prevent_default()
            self.app.action_command_mode()  # type: ignore[attr-defined]

class BookFlowAuthorTuiApp(App[None]):
    """Distraction-free Typst authoring studio backed by LivingBook + SumatraPDF."""

    CSS = """
    Screen { layout: vertical; }
    #workspace { height: 1fr; }
    #sidebar { width: 30%; layout: vertical; border: solid $primary; }
    #files-table { height: 55%; }
    #outline-box { height: 45%; border-top: solid $accent; padding: 0 1; }
    #editor-pane { width: 70%; layout: vertical; }
    #lint-banner { height: auto; max-height: 4; background: $error; color: $text; padding: 0 1; display: none; }
    #lint-banner.visible { display: block; }
    #author-editor { height: 1fr; border: solid $success; }
    #status-bar { height: 1; background: $surface; color: $text-muted; padding: 0 1; }
    """

    BINDINGS = [
        # Active everywhere (even inside AuthorEditor)
        Binding("ctrl+s", "save_doc", "Save & Lint", priority=True),
        Binding("escape", "command_mode", "Cmd Mode", priority=True),
        Binding("ctrl+q", "quit", "Quit", priority=True),
        # Active in Command Mode (after pressing Esc)
        Binding("i", "edit_mode", "Edit"),
        Binding("enter", "edit_mode", "Edit"),
        Binding("]", "next_file", "Next File"),
        Binding("[", "prev_file", "Prev File"),
        Binding("s", "save_doc", "Save"),
        Binding("v", "preview_pdf", "PDF Preview"),
        Binding("y", "sync_book", "Commit & Sync"),
    ]

    def __init__(self, session: AuthorSession) -> None:
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="workspace"):
            with Vertical(id="sidebar"):
                yield Label("Manuscript Files", id="sidebar-label")
                yield DataTable(id="files-table", cursor_type="row")
                yield Static("Outline & Assets", id="outline-box", markup=False)
            with Vertical(id="editor-pane"):
                yield Static("", id="lint-banner", markup=False)
                yield AuthorEditor("", id="author-editor", show_line_numbers=True)
        yield Static("Ready", id="status-bar", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#files-table", DataTable)
        table.add_columns("#", "File")
        self.session.open_book(online=True)
        self._refresh_all()
        self.query_one("#author-editor", AuthorEditor).focus()

    def _refresh_all(self) -> None:
        st = self.session.state
        self.title = f"Book-Flow Author — {st.book_id} [{st.lang}]"
        self.query_one("#sidebar-label", Label).update(
            f"Files ({len(st.files)}) | Active: {st.active_file or '-'}"
        )

        table = self.query_one("#files-table", DataTable)
        table.clear()
        for idx, fname in enumerate(st.files):
            table.add_row(str(idx + 1), fname, key=fname)

        if st.active_file in st.files:
            table.move_cursor(row=st.files.index(st.active_file))

        editor = self.query_one("#author-editor", AuthorEditor)
        if editor.text != st.editor_text:
            editor.text = st.editor_text

        self._refresh_sidebar_details()
        self._refresh_lint_and_status()

    def _refresh_sidebar_details(self) -> None:
        st = self.session.state
        lines = ["Section Outline:"]
        if st.outline:
            lines.extend(f"  • {h}" for h in st.outline[:12])
        else:
            lines.append("  (no headings)")

        if st.images:
            lines.append("")
            lines.append(f"Images ({len(st.images)}):")
            lines.extend(f"  {img}" for img in st.images[:8])

        self.query_one("#outline-box", Static).update("\n".join(lines))

    def _refresh_lint_and_status(self) -> None:
        st = self.session.state
        banner = self.query_one("#lint-banner", Static)
        if st.lint_error:
            banner.update(f"AST LINT ERROR: {st.lint_error}")
            banner.add_class("visible")
        else:
            banner.update("")
            banner.remove_class("visible")

        dirty_tag = f" | Dirty: {len(st.dirty_files)}" if st.dirty_files else ""
        conflict_tag = f" | CONFLICTS: {len(st.conflicts)}" if st.conflicts else ""
        self.query_one("#status-bar", Static).update(
            f"{st.status_message}{dirty_tag}{conflict_tag}"
        )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.row_key.value is not None:
            self.session.select_file(str(event.row_key.value))
            self._refresh_all()

    def action_command_mode(self) -> None:
        self.query_one("#files-table", DataTable).focus()
        self.session.state.status_message = (
            "CMD MODE: [i/Enter] Edit | [[ / ]] File | [s] Save | [v] SumatraPDF | [y] Sync"
        )
        self._refresh_lint_and_status()

    def action_edit_mode(self) -> None:
        self.query_one("#author-editor", AuthorEditor).focus()
        self.session.state.status_message = "EDIT MODE: [Esc] Command Mode | [Ctrl+S] Save & Lint"
        self._refresh_lint_and_status()

    def action_next_file(self) -> None:
        self.session.next_file()
        self._refresh_all()

    def action_prev_file(self) -> None:
        self.session.prev_file()
        self._refresh_all()

    def action_save_doc(self) -> None:
        editor = self.query_one("#author-editor", AuthorEditor)
        self.session.save_document(editor.text, auto_preview=False)
        self._refresh_sidebar_details()
        self._refresh_lint_and_status()

    def action_preview_pdf(self) -> None:
        editor = self.query_one("#author-editor", AuthorEditor)
        self.session.save_document(editor.text, auto_preview=True)
        self._refresh_sidebar_details()
        self._refresh_lint_and_status()

    def action_sync_book(self) -> None:
        self.session.commit_and_sync("Author TUI sync")
        self._refresh_all()
