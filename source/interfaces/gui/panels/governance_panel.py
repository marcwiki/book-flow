"""Governance panel (team roles, 1:1 invite & `.book` export, and symmetric peer connections)."""

from __future__ import annotations

from collections.abc import Callable
from nicegui import ui

from source.interfaces.gui.panels import StudioPanelHandle
from source.interfaces.ui_i18n import t
from source.core.container.governance_session import GovernanceSession


def build_governance_panel(
    gov_tab: ui.tab,
    governance_session: GovernanceSession,
    *,
    on_status: Callable[[str], None],
) -> StudioPanelHandle:
    """Builds Panel 3 (Governance, Invites & Peer Sync) and returns its refresh handle."""
    with (ui.tab_panel(gov_tab).classes("p-4 h-full overflow-auto")):
        # --- Top half: Team Members, Roles & 1:1 Invitation Export ---
        with ui.row().classes("w-full gap-6 items-start"):
            with ui.card().classes("w-3/5 p-4"):
                ui.label(t("team_permissions")).classes("font-bold text-base")
                gov_list_col = ui.column().classes("w-full gap-2 mt-2")

            with ui.card().classes("w-2/5 p-4 gap-2"):
                ui.label(t("invite_edit_member")).classes("font-bold text-base")
                g_actor = ui.input(t("actor_id_email"), placeholder="publisherx@uk.co").mark("gov-actor-input").classes(
                    "w-full")
                g_name = ui.input(t("display_name"), placeholder="Publisher X").mark("gov-name-input").classes("w-full")
                g_roles = (
                    ui.select(
                        options=list(governance_session.state.valid_roles),
                        value=["translator"],
                        multiple=True,
                        label=t("roles"),
                    )

                    .mark("gov-roles-select")
                    .classes("w-full")
                )
                g_langs = ui.input(t("allowed_langs"), value="en").mark("gov-langs-input").classes("w-full")

                g_delegate = ui.checkbox(t("can_delegate"))
                g_sync_ep = ui.input(
                    t("your_sync_endpoint"),
                    placeholder=t("sync_endpoint_ph"),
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
                        ui.notify(f"exported: {exported.name}", type="positive")
                        ui.download(exported, filename=exported.name)
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full gap-2 mt-2"):
                    ui.button(t("save_role_only"), icon="person_add", on_click=_save_gov_member).mark(
                        "gov-save-member-btn"
                    ).props("outline color=primary")
                    ui.button(t("invite_and_export"), icon="send", on_click=_invite_and_export).mark(
                        "gov-invite-export-btn"
                    ).props("unelevated color=emerald-7")

        ui.separator().classes("my-4")

        # --- Bottom half: Symmetric `.book` Peers (Outbox & Upstream in one) ---
        with ui.row().classes("w-full gap-6 items-start"):
            with ui.card().classes("w-3/5 p-4"):
                ui.label(t("connected_peers")).classes("font-bold text-base")
                peer_list_col = ui.column().classes("w-full gap-2 mt-2")

            with ui.card().classes("w-2/5 p-4 gap-2"):
                ui.label(t("connect_peer")).classes("font-bold text-base")
                p_node_id = ui.input(t("peer_node_id"), placeholder="z. B. publisherx@uk.co").mark(
                    "gov-peer-id-input").classes("w-full")
                p_endpoint = ui.input(t("endpoint_label"), placeholder=t("sync_endpoint_ph")).mark(
                    "gov-peer-ep-input").classes("w-full")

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

                ui.button(t("save_peer"), icon="hub", on_click=_save_peer).mark("gov-save-peer-btn").props("color=primary")

        ui.separator().classes("my-4")

        with ui.expansion(t("gov_config_header"), icon="settings").classes(
            "w-full border rounded bg-white"
        ) as cfg_expansion:
            cfg_editor = ui.codemirror(
                value=governance_session.load_config_yaml(),
                language="yaml",
                theme="githubLight",
                line_wrapping=True,
            ).classes("w-full h-72 border rounded font-mono text-xs")

            def _save_cfg() -> None:
                try:
                    governance_session.save_config_yaml(cfg_editor.value)
                    on_status(governance_session.state.status_message)
                    ui.notify(governance_session.state.status_message, type="positive")
                except Exception as exc:
                    ui.notify(f"YAML Error: {exc}", type="negative")

            ui.button(
                t("gov_save_config"),
                icon="save",
                on_click=_save_cfg,
            ).props("unelevated color=primary size=sm").classes("mt-2")


    def refresh() -> None:
        governance_session.refresh()

        gov_list_col.clear()
        with gov_list_col:
            for m in governance_session.state.members:
                with ui.row().classes("w-full items-center justify-between p-2 border rounded"):
                    with ui.column().classes("gap-0"):
                        ui.label(f"{m.display_name} <{m.actor_id}>").classes("font-semibold text-sm")
                        ui.label(
                            t("roles_summary",
                            roles=", ".join(m.roles),
                            langs=", ".join(m.allowed_langs),
                            delegate=t("yes") if m.can_delegate else t("no"))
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
                                governance_session.revoke_member(
                                    aid,
                                    reason="Offboarded via Studio",
                                    commit_and_sync=True,
                                )
                                refresh()
                                on_status(governance_session.state.status_message)
                                ui.notify(governance_session.state.status_message, type="info")
                            except Exception as exc:
                                ui.notify(str(exc), type="negative")

                        ui.button(icon="edit", on_click=_fill).props("flat dense")
                        ui.button(icon="person_remove", on_click=_del).props("flat dense color=negative").tooltip(
                            t("revoke_member")
                        )

        peer_list_col.clear()
        with peer_list_col:
            if not governance_session.state.peers:
                ui.label(t("no_peers_yet")).classes("text-xs text-slate-400")
            for p in governance_session.state.peers:
                with ui.row().classes("w-full items-center justify-between p-2 border rounded"):
                    with ui.column().classes("gap-0"):
                        ui.label(p.subscriber_id).classes("font-mono font-semibold text-sm")
                        ui.label(
                            f"Endpoint: {p.endpoint or t("local_outbox_only")}"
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

        can_cfg = governance_session.can_edit_config()
        cfg_expansion.set_visibility(can_cfg)
        if can_cfg:
            latest_cfg = governance_session.load_config_yaml()
            if cfg_editor.value != latest_cfg:
                cfg_editor.set_value(latest_cfg)

    refresh()
    return StudioPanelHandle(refresh=refresh)
