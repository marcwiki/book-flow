"""Textual TUI cockpit for Lector & Review comments (`source_editor` & `translation_editor`)."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Header, Input, Label, Static, TextArea

from source.interfaces.ui_i18n import t
from source.services.review_session import ReviewSession


class BookFlowReviewTuiApp(App[None]):
    """Keyboard-driven Textual TUI for normalized source & translation review."""

    CSS = """
    #main { height: 1fr; }
    #left { width: 58%; border-right: solid $primary; padding: 0 1; }
    #right { width: 42%; padding: 0 1; }
    #items-table { height: 1fr; }
    #thread-box { height: 1fr; border: solid $surface; padding: 0 1; overflow-y: auto; }
    #comment-input { height: 5; }
    #status-bar { height: 1; background: $boost; padding: 0 1; }
    """

    BINDINGS = [
        Binding("ctrl+s", "post_comment", t("review_post_comment"), priority=True),
        Binding("ctrl+a", "toggle_approve", t("review_approved"), priority=True),
        Binding("ctrl+r", "toggle_resolve", t("review_resolve"), priority=True),
        Binding("ctrl+t", "toggle_scope", "Scope", priority=True),
        Binding("n", "next_chapter", "Next Chapter"),
        Binding("p", "prev_chapter", "Prev Chapter"),
        Binding("]", "next_chapter", "Next Chapter", show=False),
        Binding("[", "prev_chapter", "Prev Chapter", show=False),
        Binding("y", "sync_book", t("commit_sync")),
        Binding("ctrl+q", "quit", t("bind_quit"), priority=True),
    ]

    def __init__(self, session: ReviewSession) -> None:
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="main"):
            with Vertical(id="left"):
                yield Label("", id="scope-banner")
                yield DataTable(id="items-table", cursor_type="row")
            with Vertical(id="right"):
                yield Label("", id="thread-header")
                yield Static("", id="thread-box", markup=False)
                yield Input(placeholder=t("review_target_lang"), id="inp-target-lang")
                yield TextArea(id="comment-input")
        yield Static("Ready", id="status-bar", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#items-table", DataTable)
        table.add_columns("Anchor", "Text", "Status", "Comments")
        self.session.open_book(online=True)
        self._refresh_all()
        table.focus()

    def _refresh_all(self) -> None:
        self.session.refresh()
        st = self.session.state
        lang_tag = st.source_lang.upper() if st.scope == "source" else st.target_lang.upper()
        self.title = f"Book-Flow Review — {st.book_id} [{st.scope.upper()}:{lang_tag}]"

        self.query_one("#scope-banner", Label).update(
            f"Scope: {st.scope} ({lang_tag}) | Chapter: {st.active_stem or '-'} | Actor: {st.actor_id}"
        )

        lang_inp = self.query_one("#inp-target-lang", Input)
        lang_inp.value = st.target_lang
        lang_inp.display = st.scope == "translation"

        comment_inp = self.query_one("#comment-input", TextArea)
        comment_inp.display = st.can_comment

        table = self.query_one("#items-table", DataTable)
        table.clear()
        selected_row = 0
        for idx, item in enumerate(st.items):
            if item.anchor == st.selected_anchor:
                selected_row = idx
            preview = (
                f"{item.source_text[:40]} -> {item.target_text[:40]}"
                if st.scope == "translation"
                else item.source_text[:72]
            )
            table.add_row(
                item.anchor,
                preview,
                item.segment_status or "source",
                str(item.open_comments),
                key=item.anchor,
            )
        if st.items:
            table.move_cursor(row=selected_row)

        self._refresh_thread()
        self.query_one("#status-bar", Static).update(st.status_message)

    def _refresh_thread(self) -> None:
        st = self.session.state
        self.query_one("#thread-header", Label).update(
            t("review_thread_header", anchor=st.selected_anchor or "-")
        )
        if not st.thread:
            self.query_one("#thread-box", Static).update(t("review_no_comments"))
            return
        lines = [
            f"[{c.status.upper()}] {c.actor_name} ({c.created_at[:16]}):\n  {c.body}"
            for c in st.thread
        ]
        self.query_one("#thread-box", Static).update("\n\n".join(lines))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.row_key and event.row_key.value:
            self.session.select_anchor(str(event.row_key.value))
            self._refresh_thread()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "inp-target-lang":
            clean = event.value.strip().lower()
            if clean:
                try:
                    self.session.set_scope("translation", target_lang=clean)
                    self._refresh_all()
                except Exception as exc:
                    self.query_one("#status-bar", Static).update(f"Error: {exc}")

    def action_post_comment(self) -> None:
        editor = self.query_one("#comment-input", TextArea)
        try:
            self.session.add_comment(editor.text)
            editor.load_text("")
            self._refresh_all()
        except Exception as exc:
            self.query_one("#status-bar", Static).update(f"Error: {exc}")

    def action_toggle_approve(self) -> None:
        st = self.session.state
        current = next((i for i in st.items if i.anchor == st.selected_anchor), None)
        if not current:
            return
        try:
            self.session.set_segment_approval(
                current.anchor,
                approved=(current.segment_status != "approved"),
            )
            self._refresh_all()
        except Exception as exc:
            self.query_one("#status-bar", Static).update(f"Error: {exc}")

    def action_toggle_resolve(self) -> None:
        st = self.session.state
        if not st.thread:
            return
        target_cmt = next((c for c in st.thread if c.status == "open"), st.thread[-1])
        next_st = "resolved" if target_cmt.status == "open" else "open"
        self.session.set_comment_status(target_cmt.id, next_st)
        self._refresh_all()

    def action_toggle_scope(self) -> None:
        st = self.session.state
        if len(st.permitted_scopes) <= 1:
            self.query_one("#status-bar", Static).update(t("review_read_only_hint"))
            return
        next_scope = "translation" if st.scope == "source" else "source"
        self.session.set_scope(next_scope)
        self._refresh_all()

    def action_next_chapter(self) -> None:
        st = self.session.state
        if not st.chapters:
            return
        idx = st.chapters.index(st.active_stem) if st.active_stem in st.chapters else -1
        self.session.select_chapter(st.chapters[(idx + 1) % len(st.chapters)])
        self._refresh_all()

    def action_prev_chapter(self) -> None:
        st = self.session.state
        if not st.chapters:
            return
        idx = st.chapters.index(st.active_stem) if st.active_stem in st.chapters else 0
        self.session.select_chapter(st.chapters[(idx - 1) % len(st.chapters)])
        self._refresh_all()

    def action_sync_book(self) -> None:
        self.session.book.commit(message="Review TUI update")
        applied = self.session.book.sync_now()
        self.session.state.status_message = f"Committed & synced ({len(applied)} delta(s))."
        self._refresh_all()
