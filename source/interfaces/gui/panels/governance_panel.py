"""Governance panel (team roles, 1:1 invite & `.book` export, and symmetric peer connections)."""

from __future__ import annotations

from collections.abc import Callable
from nicegui import ui

from source.interfaces.gui.panels import StudioPanelHandle
from source.services.governance_session import GovernanceSession, VALID_ROLES


def build_governance_panel(
    gov_tab: ui.tab,
    governance_session: GovernanceSession,
    *,
    on_status: Callable[[str], None],
) -> StudioPanelHandle:
    """Builds Panel 3 (Governance, Invites & Peer Sync) and returns its refresh handle."""
    with ui.tab_panel(gov_tab).classes("p-4 h-full overflow-auto"):
        # --- Top half: Team Members, Roles & 1:1 Invitation Export ---
        with ui.row().classes("w-full gap-6 items-start"):
            with ui.card().classes("w-3/5 p-4"):
                ui.label("Team-Berechtigungen (governance/team.json)").classes("font-bold text-base")
                gov_list_col = ui.column().classes("w-full gap-2 mt-2")

            with ui.card().classes("w-2/5 p-4 gap-2"):
                ui.label("Mitglied einladen / bearbeiten").classes("font-bold text-base")
                g_actor = ui.input("Actor-ID (E-Mail)", placeholder="publisherx@uk.co").classes("w-full")
                g_name = ui.input("Anzeigename", placeholder="Publisher X").classes("w-full")
                g_roles = ui.select(
                    options=list(VALID_ROLES),
                    value=["translator"],
                    multiple=True,
                    label="Rollen",
                ).classes("w-full")
                g_langs = ui.input("Sprachen (kommagetrennt oder *)", value="en").classes("w-full")
                g_delegate = ui.checkbox("Darf Rechte delegieren (can_delegate)")
                g_sync_ep = ui.input(
                    "Dein Sync-Endpoint für den Empfänger (optional)",
                    placeholder=r"z. B. \\NAS\bookflow oder https://example.com",
                ).classes("w-full")

                def _save_gov_member() -> None:
                    try:
                        governance_session.upsert_member(
                            actor_id=g_actor.value,
                            display_name=g_name.value,
                            roles=list(g_roles.value or []),
                            allowed_langs=g_langs.value.split(","),
                            can_delegate=bool(g_delegate.value),
                        )
                        refresh()
                        on_status(governance_session.state.status_message)
                        ui.notify(governance_session.state.status_message, type="positive")
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                def _invite_and_export() -> None:
                    try:
                        exported = governance_session.invite_member_and_export(
                            actor_id=g_actor.value,
                            display_name=g_name.value,
                            roles=list(g_roles.value or []),
                            allowed_langs=g_langs.value.split(","),
                            can_delegate=bool(g_delegate.value),
                            inviter_endpoint=g_sync_ep.value,
                        )
                        refresh()
                        on_status(governance_session.state.status_message)
                        ui.notify(f"Exportiert: {exported.name}", type="positive")
                        ui.download(exported, filename=exported.name)
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full gap-2 mt-2"):
                    ui.button("Nur Rolle speichern", icon="person_add", on_click=_save_gov_member).props(
                        "outline color=primary"
                    )
                    ui.button("Einladen & .book exportieren", icon="send", on_click=_invite_and_export).props(
                        "unelevated color=emerald-7"
                    )

        ui.separator().classes("my-4")

        # --- Bottom half: Symmetric `.book` Peers (Outbox & Upstream in one) ---
        with ui.row().classes("w-full gap-6 items-start"):
            with ui.card().classes("w-3/5 p-4"):
                ui.label("Verbundene `.book`-Kopien (Outbox-Empfänger & Delta-Quellen)").classes("font-bold text-base")
                peer_list_col = ui.column().classes("w-full gap-2 mt-2")

            with ui.card().classes("w-2/5 p-4 gap-2"):
                ui.label("Peer-Kopie verbinden").classes("font-bold text-base")
                p_node_id = ui.input(
                    "Peer Node-ID (E-Mail)",
                    placeholder="z. B. publisherx@uk.co",
                ).classes("w-full")
                p_endpoint = ui.input(
                    "Endpoint (Ordnerpfad oder HTTP-URL)",
                    placeholder=r"z. B. \\NAS\books oder http://192.168.1.50:8000",
                ).classes("w-full")

                def _save_peer() -> None:
                    try:
                        governance_session.upsert_peer(
                            peer_node_id=p_node_id.value,
                            endpoint=p_endpoint.value,
                            auto_register=False,
                        )
                        p_node_id.set_value("")
                        p_endpoint.set_value("")
                        refresh()
                        on_status(governance_session.state.status_message)
                        ui.notify(governance_session.state.status_message, type="positive")
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                ui.button("Peer speichern", icon="hub", on_click=_save_peer).props("color=primary")

    def refresh() -> None:
        governance_session.refresh()

        gov_list_col.clear()
        with gov_list_col:
            for m in governance_session.state.members:
                with ui.row().classes("w-full items-center justify-between p-2 border rounded"):
                    with ui.column().classes("gap-0"):
                        ui.label(f"{m.display_name} <{m.actor_id}>").classes("font-semibold text-sm")
                        ui.label(
                            f"Rollen: {', '.join(m.roles)} | Sprachen: {', '.join(m.allowed_langs)} | Delegieren: {'Ja' if m.can_delegate else 'Nein'}"
                        ).classes("text-xs text-slate-600")
                    with ui.row().classes("gap-1"):
                        def _fill(member=m) -> None:
                            g_actor.set_value(member.actor_id)
                            g_name.set_value(member.display_name)
                            g_roles.set_value(list(member.roles))
                            g_langs.set_value(", ".join(member.allowed_langs))
                            g_delegate.set_value(member.can_delegate)

                        def _del(aid=m.actor_id) -> None:
                            try:
                                governance_session.remove_member(aid)
                                refresh()
                                on_status(governance_session.state.status_message)
                                ui.notify(governance_session.state.status_message, type="info")
                            except Exception as exc:
                                ui.notify(str(exc), type="negative")

                        ui.button(icon="edit", on_click=_fill).props("flat dense")
                        ui.button(icon="delete", on_click=_del).props("flat dense color=negative")

        peer_list_col.clear()
        with peer_list_col:
            if not governance_session.state.peers:
                ui.label("Noch keine weiteren `.book`-Peers verbunden.").classes("text-xs text-slate-400")
            for p in governance_session.state.peers:
                with ui.row().classes("w-full items-center justify-between p-2 border rounded"):
                    with ui.column().classes("gap-0"):
                        ui.label(p.subscriber_id).classes("font-mono font-semibold text-sm")
                        ui.label(
                            f"Endpoint: {p.endpoint or '(nur lokale Outbox-Spur)'}"
                        ).classes("text-xs text-slate-600")
                    with ui.row().classes("gap-1"):
                        def _fill_peer(peer=p) -> None:
                            p_node_id.set_value(peer.subscriber_id)
                            p_endpoint.set_value(peer.endpoint)

                        def _del_peer(pid=p.subscriber_id) -> None:
                            governance_session.remove_peer(pid)
                            refresh()
                            on_status(governance_session.state.status_message)
                            ui.notify(governance_session.state.status_message, type="info")

                        ui.button(icon="edit", on_click=_fill_peer).props("flat dense")
                        ui.button(icon="delete", on_click=_del_peer).props("flat dense color=negative")

    refresh()
    return StudioPanelHandle(refresh=refresh)
