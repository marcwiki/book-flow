"""Generic Container Studio Shell (NiceGUI) with pluggable vertical `FeaturePlugin` tabs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import re
import tempfile
from typing import Any

from nicegui import app, ui
from source.core.container.plugin import discover_installed_plugins
from source.core.book.living_book import LivingBook
from source.core.book.plugin import build_book_plugin
from source.core.container import (
    Actor,
    BaseContainerSession,
    CompositePermissionPolicy,
    ContainerFactoryProtocol,
    ContainerPacker,
    ContainerRuntime,
    FeaturePlugin,
    GovernanceSession,
    OpenPermissionPolicy,
    PanelContribution,
)
from source.interfaces.gui.panels import StudioPanelHandle
from source.interfaces.gui.panels.author_panel import build_author_panel
from source.interfaces.gui.panels.governance_panel import build_governance_panel
from source.interfaces.gui.panels.review_panel import build_review_panel
from source.interfaces.gui.panels.translator_panel import build_translator_panel
from source.interfaces.gui.typst_highlight import register_typst_highlighter
from source.interfaces.ui_i18n import get_ui_lang, set_ui_lang, t
from source.services.author_session import AuthorSession
from source.services.review_session import ReviewSession
from source.services.translator_session import TranslatorSession


@dataclass
class _MountedPanel:
    contribution: PanelContribution
    session: BaseContainerSession[Any]
    tab: ui.tab
    handle: StudioPanelHandle


def _default_container_factory_create(
    title: str,
    *,
    out_dir: Path,
    originator_name: str,
    originator_email: str,
    options: dict[str, Any] | None = None,
) -> Path:
    """Generic fallback container creator when no plugin supplies a `ContainerFactoryProtocol`."""
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "new_container"
    target_path = Path(out_dir) / f"{slug}.container"
    originator = Actor(
        actor_id=originator_email.strip() or "originator@local",
        display_name=originator_name.strip() or "Originator",
        roles=["originator"],
        allowed_langs=["*"],
        can_delegate=True,
    )
    with tempfile.TemporaryDirectory(prefix="bf_new_container_") as tmp:
        stage = Path(tmp)
        (stage / "README.md").write_text(f"# {title}\n", encoding="utf-8")
        return ContainerPacker().pack_staged_directory(
            stage,
            target_path,
            container_id=slug,
            actors=[originator],
        )


def build_container_studio_ui(
    runtime: ContainerRuntime,
    governance_session: GovernanceSession,
    *,
    plugins: list[FeaturePlugin] | None = None,
    prebuilt_sessions: dict[str, BaseContainerSession[Any]] | None = None,
    on_switch_container: Callable[[Path, str], None] | None = None,
    skip_open: bool = False,
    session_ui_state: dict[str, Any] | None = None,
) -> None:
    """Renders the generic NiceGUI Studio Shell driven by vertical `FeaturePlugin` contributions."""
    register_typst_highlighter()
    active_plugins = list(plugins or [])
    pre_sessions = dict(prebuilt_sessions or {})

    # Collect all contributed panels in plugin order
    contributions: list[PanelContribution] = []
    container_factory: ContainerFactoryProtocol | None = None
    for plugin in active_plugins:
        contributions.extend(plugin.panels)
        if container_factory is None and plugin.container_factory is not None:
            container_factory = plugin.container_factory

    # Instantiate (or reuse) plugin sessions
    sessions_by_panel: dict[str, BaseContainerSession[Any]] = {}
    for contrib in contributions:
        sess = pre_sessions.get(contrib.panel_id) or contrib.session_factory(runtime)
        sessions_by_panel[contrib.panel_id] = sess

    if not skip_open:
        for sess in sessions_by_panel.values():
            sess.open(online=True)
        governance_session.open(online=True)

    default_tab = contributions[0].panel_id if contributions else "governance"
    initial_tab = (session_ui_state or {}).get("active_tab", default_tab)
    active_mode = {"tab": initial_tab}

    # --- Modal 1: Create New Container / Project ---
    with ui.dialog() as new_book_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label(t("create_book_title")).classes("font-bold text-base")
        nb_title = ui.input(t("book_title"), placeholder=t("book_title_ph")).classes("w-full")
        nb_author = ui.input(t("your_name"), value="Marc").classes("w-full")
        nb_email = ui.input(t("your_email"), value=runtime.actor_id).classes("w-full")
        nb_lang = ui.select(
            options={"en": "English (en)", "de": "Deutsch (de)", "ru": "Русский (ru)"},
            value="en",
            label=t("source_lang"),
        ).classes("w-full")

        def _create_and_open_container() -> None:
            try:
                out_dir = runtime.archive_path.parent
                opts = {"source_lang": str(nb_lang.value)}
                if container_factory is not None:
                    created = container_factory.create(
                        nb_title.value,
                        out_dir=out_dir,
                        originator_name=nb_author.value,
                        originator_email=nb_email.value,
                        options=opts,
                    )
                else:
                    created = _default_container_factory_create(
                        nb_title.value,
                        out_dir=out_dir,
                        originator_name=nb_author.value,
                        originator_email=nb_email.value,
                        options=opts,
                    )
                new_book_dialog.close()
                ui.notify(f"Created: {created.name}", type="positive")
                if on_switch_container is not None:
                    on_switch_container(created, nb_email.value.strip())
                    ui.navigate.to("/")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button(t("cancel"), on_click=new_book_dialog.close).props("flat")
            ui.button(t("create_and_open"), on_click=_create_and_open_container).props("color=primary")

    mounted_panels: list[_MountedPanel] = []
    gov_handle_holder: dict[str, StudioPanelHandle] = {}

    def _current_actor_roles() -> set[str]:
        member = next(
            (m for m in governance_session.state.members if m.actor_id == runtime.actor_id),
            None,
        )
        return set(member.roles) if member else set()

    def _is_panel_allowed(contrib: PanelContribution, actor_roles: set[str]) -> bool:
        if not contrib.required_roles:
            return True
        if not actor_roles:
            return True
        return bool(set(contrib.required_roles) & actor_roles)

    # --- Top Bar (100% domain-agnostic) ---
    with ui.header().classes("items-center justify-between bg-slate-900 text-white px-4 py-2"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("auto_stories", size="sm")
            ui.label(f"Book-Flow Studio — {runtime.container_id}").classes("text-lg font-semibold")
            ui.button(t("new_book"), icon="add_circle", on_click=new_book_dialog.open).props(
                "flat color=white dense"
            )

            actor_options = {
                m.actor_id: f"{m.display_name} ({m.actor_id})"
                for m in governance_session.state.members
            }
            if runtime.actor_id not in actor_options:
                actor_options[runtime.actor_id] = runtime.actor_id

            def _apply_role_visibility() -> None:
                roles = _current_actor_roles()
                first_visible: str | None = None
                active_still_visible = active_mode["tab"] == "governance"
                for mp in mounted_panels:
                    allowed = _is_panel_allowed(mp.contribution, roles)
                    mp.tab.set_visibility(allowed)
                    if allowed:
                        if first_visible is None:
                            first_visible = mp.contribution.panel_id
                        if mp.contribution.panel_id == active_mode["tab"]:
                            active_still_visible = True
                if not active_still_visible:
                    fallback_tab = first_visible or "governance"
                    tabs.set_value(fallback_tab)
                    active_mode["tab"] = fallback_tab

            def _switch_actor(new_actor: str) -> None:
                runtime.actor_id = new_actor
                governance_session.state.actor_id = new_actor
                for mp in mounted_panels:
                    mp.session.refresh()
                    mp.handle.refresh()
                if "gov" in gov_handle_holder:
                    gov_handle_holder["gov"].refresh()
                _apply_role_visibility()
                ui.notify(f"Aktive Actor: {new_actor}", type="info")

            ui.select(
                options=actor_options,
                value=runtime.actor_id,
                on_change=lambda e: _switch_actor(str(e.value)),
            ).props("dense dark outlined").classes("w-72 text-xs")

            def _switch_ui_lang(new_lang: str) -> None:
                set_ui_lang(new_lang)
                ui.navigate.to("/")

            ui.select(
                options={"en": "EN", "de": "DE", "ru": "RU"},
                value=get_ui_lang(),
                on_change=lambda e: _switch_ui_lang(str(e.value)),
            ).props("dense dark outlined").classes("w-20 text-xs")

        with ui.button("Aa", icon="palette").mark("studio-appearance-btn").props(
            "outline color=white size=sm"
        ):
            with ui.menu().classes("p-4 w-72 gap-3"):
                with ui.button("Aa", icon="palette").mark("studio-appearance-btn").props(
                        "outline color=white size=sm"
                ):
                    with ui.menu().classes("p-4 w-72 gap-3"):
                        ui.label("Farbschema").classes("text-xs font-bold uppercase text-slate-500")
                        ui.toggle(
                            {"light": "Hell", "sepia": "Sepia", "dark": "Dunkel"},
                            value="light",
                            on_change=lambda e: ui.run_javascript(
                                f"window.applyEditorAppearance({{theme: '{e.value}'}})"
                            ),
                        ).mark("studio-theme-toggle").props("dense spread")

                        ui.label("Schriftart").classes("text-xs font-bold uppercase text-slate-500 mt-2")
                        ui.select(
                            {"mono": "Monospace (Code)", "serif": "Serif (Buchdruck)", "sans": "Sans-Serif"},
                            value="mono",
                            on_change=lambda e: ui.run_javascript(
                                f"window.applyEditorAppearance({{font: '{e.value}'}})"
                            ),
                        ).props("dense outlined").classes("w-full")

                        ui.label("Schriftgrösse (px)").classes("text-xs font-bold uppercase text-slate-500 mt-2")
                        ui.slider(
                            min=12,
                            max=22,
                            step=1,
                            value=14,
                            on_change=lambda e: ui.run_javascript(
                                f"window.applyEditorAppearance({{size: {int(e.value)}}})"
                            ),
                        ).props("label-always")

                with ui.row().classes("items-center gap-2"):
                    first_panel_id = contributions[0].panel_id if contributions else ""
                    initial_status = (
                        getattr(sessions_by_panel[first_panel_id].state, "status_message", "Ready")
                        if first_panel_id
                        else governance_session.state.status_message
                    )
                    status_badge = ui.label(initial_status).classes("text-xs text-slate-300 mr-2")

                    def _commit_sync() -> None:
                        active_id = active_mode["tab"]
                        target_mp = next(
                            (mp for mp in mounted_panels if mp.contribution.panel_id == active_id),
                            None,
                        )
                        if target_mp is not None:
                            target_mp.session.commit_and_sync(f"Studio {active_id} commit")
                            status_badge.set_text(
                                getattr(target_mp.session.state, "status_message", "Committed & synced")
                            )
                        else:
                            governance_session.commit_and_sync("Studio governance update")
                            status_badge.set_text(governance_session.state.status_message)

                        for mp in mounted_panels:
                            mp.session.refresh()
                            mp.handle.refresh()
                        if "gov" in gov_handle_holder:
                            gov_handle_holder["gov"].refresh()
                        ui.notify(status_badge.text, type="info")

                    ui.button(t("commit_sync"), icon="sync", on_click=_commit_sync).props(
                        "unelevated color=emerald-6 size=sm"
                    )

            def _on_tab_change(new_tab: str) -> None:
                active_mode["tab"] = new_tab
                if session_ui_state is not None:
                    session_ui_state["active_tab"] = new_tab

                # --- Mode Tabs (Contributed Plugin Tabs + Built-in Governance Tab) ---

            with ui.tabs(
                    value=initial_tab,
                    on_change=lambda e: _on_tab_change(str(e.value)),
            ).classes("w-full bg-slate-100") as tabs:
                tab_widgets: dict[str, ui.tab] = {}
                for contrib in contributions:
                    tab_widgets[contrib.panel_id] = ui.tab(
                        contrib.panel_id, label=contrib.label, icon=contrib.icon
                    )
                gov_tab = ui.tab("governance", label=t("tab_governance"), icon="admin_panel_settings")

            with ui.tab_panels(tabs, value=initial_tab).classes("w-full h-[calc(100vh-115px)] p-2"):
                for contrib in contributions:
                    sess = sessions_by_panel[contrib.panel_id]
                    tab_w = tab_widgets[contrib.panel_id]
                    handle = contrib.ui_builder(tab_w, sess, on_status=status_badge.set_text)
                    mounted_panels.append(
                        _MountedPanel(
                            contribution=contrib,
                            session=sess,
                            tab=tab_w,
                            handle=handle,
                        )
                    )
                gov_handle_holder["gov"] = build_governance_panel(
                    gov_tab, governance_session, on_status=status_badge.set_text
                )

            _apply_role_visibility()

            # --- Modal 2: First-Run Sync Wizard for Invited Copies ---
            with ui.dialog().props("persistent") as first_run_dialog, ui.card().classes("w-[460px] p-5 gap-3"):
                ui.label(t("first_run_title")).classes("text-lg font-bold text-slate-900")
                ui.label(
                    t(
                        "first_run_desc",
                        actor=runtime.actor_id,
                        inviter=governance_session.state.invited_by,
                    )
                ).classes("text-sm text-slate-700")
                fr_endpoint = ui.input(
                    t("your_sync_entpoint"),
                    placeholder=t("sync_endpoint_ph"),
                ).classes("w-full")

                def _finish_first_run() -> None:
                    try:
                        governance_session.complete_first_run_sync(fr_endpoint.value, sync_immediately=True)
                        first_run_dialog.close()
                        for mp in mounted_panels:
                            mp.session.refresh()
                            mp.handle.refresh()
                        if "gov" in gov_handle_holder:
                            gov_handle_holder["gov"].refresh()
                        _apply_role_visibility()
                        status_badge.set_text(governance_session.state.status_message)
                        ui.notify(governance_session.state.status_message, type="positive")
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-2"):
                    ui.button(t("setup_later"), on_click=first_run_dialog.close).props("flat")
                    ui.button(t("connect_sync"), icon="sync", on_click=_finish_first_run).props("color=primary")

            if governance_session.state.needs_sync_setup:
                first_run_dialog.open()

def launch_container_studio(
        archive_path: Path,
        *,
        plugins: list[FeaturePlugin] | None = None,
        runtime_factory: Callable[[Path, str, str, Any], ContainerRuntime] | None = None,
        node_id: str = "win-nicegui",
        actor_id: str = "originator@local",
        native: bool = True,
        port: int = 8080,
) -> None:
    """Starts the generic NiceGUI Studio Shell for any container and list of `FeaturePlugin`s."""
    active_plugins = (
        list(plugins)
        if plugins is not None
        else discover_installed_plugins(archive_path=archive_path)
    )

    plugin_policies = [p.policy for p in active_plugins if p.policy is not None]
    composite_policy = (
        CompositePermissionPolicy(plugin_policies[0], plugin_policies[1:])
        if plugin_policies
        else OpenPermissionPolicy()
    )
    config_validator = next(
        (p.config_validator for p in active_plugins if p.config_validator is not None),
        None,
    )

    def _make_runtime(path: Path, n_id: str, a_id: str) -> ContainerRuntime:
        if runtime_factory is not None:
            return runtime_factory(path, n_id, a_id, composite_policy)
        return ContainerRuntime(path, node_id=n_id, actor_id=a_id, policy=composite_policy)

    effective_node = actor_id if actor_id else node_id
    first_tab = (
        active_plugins[0].panels[0].panel_id
        if active_plugins and active_plugins[0].panels
        else "governance"
    )
    state_holder: dict[str, Any] = {
        "rt": _make_runtime(archive_path, effective_node, actor_id),
        "opened": False,
        "active_tab": first_tab,
    }
    state_holder["gov"] = GovernanceSession(
        state_holder["rt"], config_validator=config_validator
    )

    def _switch_container(new_path: Path, new_actor_id: str) -> None:
        state_holder["rt"].close()
        new_rt = _make_runtime(new_path, new_actor_id, new_actor_id)
        state_holder["rt"] = new_rt
        state_holder["gov"] = GovernanceSession(new_rt, config_validator=config_validator)
        state_holder["opened"] = False

    app.on_shutdown(lambda: state_holder["rt"].close())

    @ui.page("/")
    def index_page() -> None:
        already_opened = bool(state_holder["opened"])
        build_container_studio_ui(
            state_holder["rt"],
            state_holder["gov"],
            plugins=active_plugins,
            on_switch_container=_switch_container,
            skip_open=already_opened,
            session_ui_state=state_holder,
        )
        state_holder["opened"] = True

    ui.run(
        title=f"Container Studio ({archive_path.stem})",
        native=native,
        port=port,
        reload=False,
        reconnect_timeout=60.0,
    )

    # --- Backwards-compatible Book-Flow Studio entrypoints ---

def build_studio_ui(
        author_session: AuthorSession,
        translator_session: TranslatorSession,
        review_session: ReviewSession,
        governance_session: GovernanceSession,
        *,
        on_switch_book: Callable[[Path, str], None] | None = None,
        skip_open: bool = False,
        session_ui_state: dict[str, Any] | None = None,
) -> None:
    """Backwards-compatible Book-Flow Studio wrapper delegating to `build_container_studio_ui`."""
    book_plugin = build_book_plugin(tm_db_path=translator_session.tm_db_path)
    prebuilt: dict[str, BaseContainerSession[Any]] = {
        "author": author_session,
        "translator": translator_session,
        "lector": review_session,
    }
    build_container_studio_ui(
        author_session.book,
        governance_session,
        plugins=[book_plugin],
        prebuilt_sessions=prebuilt,
        on_switch_container=on_switch_book,
        skip_open=skip_open,
        session_ui_state=session_ui_state,
    )

def launch_nicegui_studio(
    book_path: Path,
    tm_db_path: Path,
    *,
    node_id: str = "win-nicegui",
    actor_id: str = "originator@local",
    source_lang: str | None = None,
    target_lang: str | None = None,
    native: bool = True,
    port: int = 8080,
) -> None:
  """Launches the Book-Flow Studio as a `FeaturePlugin` inside `launch_container_studio`."""
  book_plugin = build_book_plugin(
      tm_db_path=tm_db_path,
      source_lang=source_lang,
      target_lang=target_lang,
  )
  launch_container_studio(
      book_path,
      plugins=[book_plugin],
      runtime_factory=lambda p, n_id, a_id, pol: LivingBook(
          p, node_id=n_id, actor_id=a_id, policy=pol
      ),
      node_id=node_id,
      actor_id=actor_id,
      native=native,
      port=port,
  )

