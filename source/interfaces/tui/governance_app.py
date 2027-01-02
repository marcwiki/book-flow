"""Keyboard-driven Textual TUI for `.book` governance & symmetric peer management."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Checkbox, DataTable, Footer, Header, Input, Label, Static, TextArea

from source.core.container.governance_session import GovernanceSession
from source.interfaces.ui_i18n import t


class BookFlowGovernanceTuiApp(App[None]):
    """TUI for managing roles, language permissions, and symmetric `.book` peers."""

    CSS = """
    Screen { layout: vertical; }
    #main { height: 1fr; }
    #left { width: 56%; layout: vertical; border: solid $primary; }
    #members-table { height: 55%; }
    #peers-header { border-top: solid $accent; padding-top: 1; }
    #peers-table { height: 45%; }
    #cfg-editor { height: 10; }
    #right { width: 44%; border: solid $accent; padding: 1; layout: vertical; overflow-y: auto; }
    Input { margin-bottom: 1; }
    .section-title { text-style: bold; margin-bottom: 1; }
    .cfg-title { margin-top: 1; text-style: bold; }
    .peer-title { text-style: bold; margin-top: 1; margin-bottom: 1; border-top: solid $primary; padding-top: 1; }
    #status-bar { height: 1; background: $surface; color: $text-muted; padding: 0 1; }
    """

    BINDINGS = [
        Binding("ctrl+s", "save_member", t("bind_save_member"), priority=True),
        Binding("ctrl+w", "save_config", t("gov_save_config"), priority=True),
        Binding("ctrl+p", "save_peer", t("bind_save_peer"), priority=True),
        Binding("escape", "focus_tables", t("bind_tables"), priority=True),
        Binding("ctrl+q", "quit", t("bind_quit"), priority=True),
        Binding("n", "new_member", t("bind_new_member")),
        Binding("e", "edit_selected", t("bind_edit")),
        Binding("i", "invite_export", t("invite_and_export")),
        Binding("d", "delete_selected", t("bind_del_member")),
        Binding("p", "new_peer", t("bind_new_peer")),
        Binding("x", "delete_peer", t("bind_del_peer")),
        Binding("y", "sync_book", t("commit_sync")),
    ]

    def __init__(self, session: GovernanceSession) -> None:
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="main"):
            with Vertical(id="left"):
                yield Label(t("team_permissions"), id="team-header")
                yield DataTable(id="members-table", cursor_type="row")
                yield Label(t("connected_peers"), id="peers-header")
                yield DataTable(id="peers-table", cursor_type="row")
            with Vertical(id="right"):
                yield Label(t("tui_edit_member"), classes="section-title")
                yield Input(placeholder=t("tui_actor_ph"), id="inp-actor")
                yield Input(placeholder=t("tui_name_ph"), id="inp-name")
                yield Input(placeholder=t("tui_roles_ph"), id="inp-roles")
                yield Input(placeholder=t("tui_langs_ph"), id="inp-langs")
                yield Checkbox(t("can_delegate"), id="chk-delegate")

                yield Label(t("tui_connect_peer"), classes="peer-title")
                yield Input(placeholder=t("tui_peer_id_ph"), id="inp-peer-id")
                yield Input(placeholder=t("tui_endpoint_ph"), id="inp-peer-endpoint")

                yield Label(t("gov_config_header"), id="cfg-header", classes="cfg-title")
                yield TextArea(id="cfg-editor", language=None)

        yield Static("Ready", id="status-bar", markup=False)
        yield Footer()


    def on_mount(self) -> None:
        m_table = self.query_one("#members-table", DataTable)
        m_table.add_columns(
            t("col_actor_id"),
            t("col_name"),
            t("roles"),
            t("col_languages"),
            t("col_delegate"),
        )

        p_table = self.query_one("#peers-table", DataTable)
        p_table.add_columns(t("peer_node_id"), t("endpoint_label"))

        self.session.open_book(online=True)
        if self.session.state.needs_sync_setup:
            inviter = self.session.state.invited_by
            self.query_one("#inp-peer-id", Input).value = inviter
            ep_input = self.query_one("#inp-peer-endpoint", Input)
            ep_input.placeholder = t("tui_first_run_ph", inviter=inviter)
            self.session.state.status_message = t("tui_first_run_msg", inviter=inviter)
            self._refresh_status()
            ep_input.focus()
        self._refresh_all()
        m_table.focus()

    def _refresh_all(self) -> None:
        st = self.session.state
        perm = t("perm_write") if st.can_manage_team else t("perm_read_only")
        self.title = f"Book-Flow Governance — {st.book_id} [{perm}]"
        self.query_one("#team-header", Label).update(
            t("tui_team_header", count=len(st.members), node=st.node_id)
        )
        self.query_one("#peers-header", Label).update(
            t("tui_peers_header", count=len(st.peers))
        )

        # 1. Members table
        m_table = self.query_one("#members-table", DataTable)
        m_table.clear()
        for idx, m in enumerate(st.members):
            m_table.add_row(
                m.actor_id,
                m.display_name,
                ", ".join(m.roles),
                ", ".join(m.allowed_langs),
                t("yes") if m.can_delegate else t("no"),
                key=str(idx),
            )
        if st.members:
            m_table.move_cursor(row=st.selected_index)

        # 2. Peers table
        p_table = self.query_one("#peers-table", DataTable)
        p_table.clear()
        for peer in st.peers:
            p_table.add_row(
                peer.subscriber_id,
                peer.endpoint or t("local_outbox_only"),
                key=peer.subscriber_id,
            )

        self._load_selected_member_into_form()
        self._refresh_status()

        # 3. Config
        can_cfg = self.session.can_edit_config()
        self.query_one("#cfg-header", Label).display = can_cfg
        cfg_area = self.query_one("#cfg-editor", TextArea)
        cfg_area.display = can_cfg
        if can_cfg:
            latest_cfg = self.session.load_config_yaml()
            if cfg_area.text != latest_cfg:
                cfg_area.load_text(latest_cfg)

    def action_save_config(self) -> None:
        cfg_area = self.query_one("#cfg-editor", TextArea)
        try:
            self.session.save_config_yaml(cfg_area.text)
            self._refresh_all()
        except Exception as exc:
            self.query_one("#status-bar", Static).update(f"YAML Error: {exc}")

    def _load_selected_member_into_form(self) -> None:
        m = self.session.selected_member
        if not m:
            return
        self.query_one("#inp-actor", Input).value = m.actor_id
        self.query_one("#inp-name", Input).value = m.display_name
        self.query_one("#inp-roles", Input).value = ", ".join(m.roles)
        self.query_one("#inp-langs", Input).value = ", ".join(m.allowed_langs)
        self.query_one("#chk-delegate", Checkbox).value = m.can_delegate

    def _refresh_status(self) -> None:
        self.query_one("#status-bar", Static).update(self.session.state.status_message)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.row_key.value is None:
            return
        if event.data_table.id == "members-table":
            self.session.select_member(int(event.row_key.value))
            self._load_selected_member_into_form()
        elif event.data_table.id == "peers-table":
            peer_id = str(event.row_key.value)
            for peer in self.session.state.peers:
                if peer.subscriber_id == peer_id:
                    self.query_one("#inp-peer-id", Input).value = peer.subscriber_id
                    self.query_one("#inp-peer-endpoint", Input).value = peer.endpoint
                    break

    def action_focus_tables(self) -> None:
        self.query_one("#members-table", DataTable).focus()

    def action_new_member(self) -> None:
        self.query_one("#inp-actor", Input).value = ""
        self.query_one("#inp-name", Input).value = ""
        self.query_one("#inp-roles", Input).value = "translator"
        self.query_one("#inp-langs", Input).value = "en"
        self.query_one("#chk-delegate", Checkbox).value = False
        self.query_one("#inp-actor", Input).focus()

    def action_invite_export(self) -> None:
        try:
            exported = self.session.invite_member_and_export(
                actor_id=self.query_one("#inp-actor", Input).value,
                display_name=self.query_one("#inp-name", Input).value,
                roles=self.query_one("#inp-roles", Input).value.split(","),
                allowed_langs=self.query_one("#inp-langs", Input).value.split(","),
                can_delegate=self.query_one("#chk-delegate", Checkbox).value,
                inviter_endpoint=self.query_one("#inp-peer-endpoint", Input).value,
            )
            self._refresh_all()
            self.query_one("#status-bar", Static).update(f"Exported invite copy -> {exported}")
        except Exception as exc:
            self.session.state.status_message = f"Fehler: {exc}"
            self._refresh_status()

    def action_delete_selected(self) -> None:
        m = self.session.selected_member
        if not m:
            return
        try:
            self.session.revoke_member(
                m.actor_id,
                reason="Offboarded via Governance TUI",
                commit_and_sync=True,
            )
            self._refresh_all()
        except Exception as exc:
            self.session.state.status_message = f"Fehler: {exc}"
            self._refresh_status()

    def action_edit_selected(self) -> None:
        self._load_selected_member_into_form()
        self.query_one("#inp-roles", Input).focus()

    def action_save_member(self) -> None:
        try:
            self.session.upsert_member(
                actor_id=self.query_one("#inp-actor", Input).value,
                display_name=self.query_one("#inp-name", Input).value,
                roles=self.query_one("#inp-roles", Input).value.split(","),
                allowed_langs=self.query_one("#inp-langs", Input).value.split(","),
                can_delegate=self.query_one("#chk-delegate", Checkbox).value,
            )
            self._refresh_all()
            self.query_one("#members-table", DataTable).focus()
        except Exception as exc:
            self.session.state.status_message = f"Fehler: {exc}"
            self._refresh_status()

    def action_new_peer(self) -> None:
        self.query_one("#inp-peer-id", Input).value = ""
        self.query_one("#inp-peer-endpoint", Input).value = ""
        self.query_one("#inp-peer-id", Input).focus()

    def action_save_peer(self) -> None:
        try:
            self.session.upsert_peer(
                peer_node_id=self.query_one("#inp-peer-id", Input).value,
                endpoint=self.query_one("#inp-peer-endpoint", Input).value,
                auto_register=False,
            )
            self.query_one("#inp-peer-id", Input).value = ""
            self.query_one("#inp-peer-endpoint", Input).value = ""
            self._refresh_all()
            self.query_one("#peers-table", DataTable).focus()
        except Exception as exc:
            self.session.state.status_message = f"Fehler: {exc}"
            self._refresh_status()

    def action_delete_peer(self) -> None:
        p_table = self.query_one("#peers-table", DataTable)
        if not self.session.state.peers:
            return
        row_idx = p_table.cursor_row
        if 0 <= row_idx < len(self.session.state.peers):
            target_id = self.session.state.peers[row_idx].subscriber_id
            self.session.remove_peer(target_id)
            self._refresh_all()

    def action_sync_book(self) -> None:
        self.session.commit_and_sync("Governance update")
        self._refresh_all()
