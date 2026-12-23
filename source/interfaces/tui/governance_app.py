"""Keyboard-driven Textual TUI for `.book` governance & symmetric peer management."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Checkbox, DataTable, Footer, Header, Input, Label, Static

from source.services.governance_session import GovernanceSession


class BookFlowGovernanceTuiApp(App[None]):
    """TUI zur Verwaltung von Rollen, Sprachrechten und symmetrischen `.book`-Peers."""

    CSS = """
    Screen { layout: vertical; }
    #main { height: 1fr; }
    #left { width: 56%; layout: vertical; border: solid $primary; }
    #members-table { height: 55%; }
    #peers-header { border-top: solid $accent; padding-top: 1; }
    #peers-table { height: 45%; }
    #right { width: 44%; border: solid $accent; padding: 1; layout: vertical; overflow-y: auto; }
    Input { margin-bottom: 1; }
    .section-title { text-style: bold; margin-bottom: 1; }
    .peer-title { text-style: bold; margin-top: 1; margin-bottom: 1; border-top: solid $primary; padding-top: 1; }
    #status-bar { height: 1; background: $surface; color: $text-muted; padding: 0 1; }
    """

    BINDINGS = [
        Binding("ctrl+s", "save_member", "Mitglied speichern", priority=True),
        Binding("ctrl+p", "save_peer", "Peer speichern", priority=True),
        Binding("escape", "focus_tables", "Tabellen", priority=True),
        Binding("ctrl+q", "quit", "Beenden", priority=True),
        Binding("n", "new_member", "Neues Mitglied"),
        Binding("e", "edit_selected", "Bearbeiten"),
        Binding("d", "delete_selected", "Mitglied entf."),
        Binding("p", "new_peer", "Neuer Peer"),
        Binding("x", "delete_peer", "Peer entf."),
        Binding("y", "sync_book", "Commit & Sync"),
    ]

    def __init__(self, session: GovernanceSession) -> None:
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="main"):
            with Vertical(id="left"):
                yield Label("Team-Mitglieder & Berechtigungen", id="team-header")
                yield DataTable(id="members-table", cursor_type="row")
                yield Label("Verbundene `.book`-Peers (Outbox & Upstream)", id="peers-header")
                yield DataTable(id="peers-table", cursor_type="row")
            with Vertical(id="right"):
                yield Label("Mitglied bearbeiten / hinzufügen (Ctrl+S)", classes="section-title")
                yield Input(placeholder="Actor-ID (z. B. anna@verlag.ch)", id="inp-actor")
                yield Input(placeholder="Anzeigename (z. B. Anna)", id="inp-name")
                yield Input(
                    placeholder="Rollen: author,translator,editor,publisher",
                    id="inp-roles",
                )
                yield Input(placeholder="Sprachen (z. B. de,en oder *)", id="inp-langs")
                yield Checkbox("Darf Rechte delegieren (can_delegate)", id="chk-delegate")

                yield Label("Symmetrischen `.book`-Peer verbinden (Ctrl+P)", classes="peer-title")
                yield Input(placeholder="Peer Node-ID (z. B. node_uebersetzer)", id="inp-peer-id")
                yield Input(
                    placeholder=r"Endpoint (Ordnerpfad oder http://...)",
                    id="inp-peer-endpoint",
                )
        yield Static("Ready", id="status-bar", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        m_table = self.query_one("#members-table", DataTable)
        m_table.add_columns("Actor-ID", "Name", "Rollen", "Sprachen", "Deleg.")

        p_table = self.query_one("#peers-table", DataTable)
        p_table.add_columns("Peer Node-ID", "Endpoint (Ordner / HTTP-URL)")

        self.session.open_book(online=True)
        if self.session.state.needs_sync_setup:
            inviter = self.session.state.invited_by
            self.query_one("#inp-peer-id", Input).value = inviter
            ep_input = self.query_one("#inp-peer-endpoint", Input)
            ep_input.placeholder = f"Sync-Pfad/URL von {inviter} eingeben & Ctrl+P drücken"
            self.session.state.status_message = (
                f"FIRST-RUN: Bitte Sync-Endpoint für '{inviter}' eingeben und Ctrl+P drücken!"
            )
            self._refresh_status()
            ep_input.focus()
        self._refresh_all()
        m_table.focus()

    def _refresh_all(self) -> None:
        st = self.session.state
        perm = "Schreibrecht" if st.can_manage_team else "Nur Lesen"
        self.title = f"Book-Flow Governance — {st.book_id} [{perm}]"
        self.query_one("#team-header", Label).update(
            f"Team ({len(st.members)}) | Aktiver Knoten: {st.node_id}"
        )
        self.query_one("#peers-header", Label).update(
            f"Symmetrische `.book`-Peers ({len(st.peers)})"
        )

        # 1. Mitglieder-Tabelle
        m_table = self.query_one("#members-table", DataTable)
        m_table.clear()
        for idx, m in enumerate(st.members):
            m_table.add_row(
                m.actor_id,
                m.display_name,
                ", ".join(m.roles),
                ", ".join(m.allowed_langs),
                "Ja" if m.can_delegate else "Nein",
                key=str(idx),
            )
        if st.members:
            m_table.move_cursor(row=st.selected_index)

        # 2. Peers-Tabelle
        p_table = self.query_one("#peers-table", DataTable)
        p_table.clear()
        for peer in st.peers:
            p_table.add_row(
                peer.subscriber_id,
                peer.endpoint or "(nur lokale Outbox-Spur)",
                key=peer.subscriber_id,
            )

        self._load_selected_member_into_form()
        self._refresh_status()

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

    def action_delete_selected(self) -> None:
        m = self.session.selected_member
        if not m:
            return
        try:
            self.session.remove_member(m.actor_id)
            self._refresh_all()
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
