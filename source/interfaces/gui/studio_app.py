"""NiceGUI Studio Shell (Author, Translator, Governance) backed by `.book` presenters."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import re

from nicegui import app, ui

from source.core.book.container import BookContainer
from source.core.book.book_config import BookConfig
from source.core.book.living_book import LivingBook
from source.interfaces.gui.panels.author_panel import build_author_panel
from source.interfaces.gui.panels.governance_panel import build_governance_panel
from source.interfaces.gui.panels.review_panel import build_review_panel
from source.interfaces.gui.panels.translator_panel import build_translator_panel
from source.interfaces.gui.typst_highlight import register_typst_highlighter
from source.services.author_session import AuthorSession
from source.core.container.governance_session import GovernanceSession
from source.services.translator_session import TranslatorSession
from source.services.review_session import ReviewSession
from source.interfaces.ui_i18n import get_ui_lang, set_ui_lang, t

def build_studio_ui(
    author_session: AuthorSession,
    translator_session: TranslatorSession,
    review_session: ReviewSession,
    governance_session: GovernanceSession,
    *,
    on_switch_book: Callable[[Path, str], None] | None = None,
) -> None:
    """Renders the modular NiceGUI Book-Flow Studio workspace."""
    register_typst_highlighter()

    author_session.open_book(online=True)
    translator_session.open_book(online=True)
    review_session.open_book(online=True)
    governance_session.open_book(online=True)

    active_mode = {"tab": "author"}

    # --- Modal 1: Create New Book ---
    with ui.dialog() as new_book_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label(t("create_book_title")).classes("font-bold text-base")
        nb_title = ui.input(t("book_title"), placeholder=t("book_title_ph")).classes("w-full")
        nb_author = ui.input(t("your_name"), value="Marc").classes("w-full")
        nb_email = ui.input(t("your_email"), value=author_session.book.actor_id).classes("w-full")
        nb_lang = ui.select(
            options={"en": "English (en)", "de": "Deutsch (de)", "ru": "Русский (ru)"},
            value="en",
            label=t("source_lang"),
        ).classes("w-full")

        def _create_and_open_book() -> None:
            try:
                slug = re.sub(r"[^a-z0-9]+", "_", nb_title.value.lower()).strip("_") or t("new_book")
                target_path = author_session.book.book_path.parent / f"{slug}.book"
                created = BookContainer.create_new_book(
                    nb_title.value,
                    out_path=target_path,
                    originator_name=nb_author.value,
                    originator_email=nb_email.value,
                    source_lang=str(nb_lang.value),
                )
                new_book_dialog.close()
                ui.notify(f"Book created: {created.name}", type="positive")
                if on_switch_book is not None:
                    on_switch_book(created, nb_email.value.strip())
                    ui.navigate.to("/")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button(t("cancel"), on_click=new_book_dialog.close).props("flat")
            ui.button(t("create_and_open"), on_click=_create_and_open_book).props("color=primary")

    # --- Top Bar ---
    with ui.header().classes("items-center justify-between bg-slate-900 text-white px-4 py-2"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("auto_stories", size="sm")
            ui.label(f"Book-Flow Studio — {author_session.book.book_id}").classes("text-lg font-semibold")
            ui.button(t("new_book"), icon="add_circle", on_click=new_book_dialog.open).props("flat color=white dense")

            actor_options = {
                m.actor_id: f"{m.display_name} ({m.actor_id})"
                for m in governance_session.state.members
            }
            if author_session.book.actor_id not in actor_options:
                actor_options[author_session.book.actor_id] = author_session.book.actor_id

            def _switch_actor(new_actor: str) -> None:
                author_session.book.actor_id = new_actor
                governance_session.state.actor_id = new_actor
                review_handle.refresh()
                gov_handle.refresh()
                ui.notify(f"Aktive Actor: {new_actor}", type="info")

            ui.select(
                options=actor_options,
                value=author_session.book.actor_id,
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
            status_badge = ui.label(author_session.state.status_message).classes("text-xs text-slate-300 mr-2")

            def _preview_pdf() -> None:
                if active_mode["tab"] == "author" and author_handle.save:
                    author_handle.save(True)
                elif translator_handle.save:
                    translator_handle.save(True)
                ui.notify(status_badge.text, type="positive")

            def _commit_sync() -> None:
                if active_mode["tab"] == "author":
                    author_session.commit_and_sync("Studio author commit")
                    status_badge.set_text(author_session.state.status_message)
                elif active_mode["tab"] == "translator":
                    translator_session.commit_and_sync("Studio translation commit")
                    status_badge.set_text(translator_session.state.status_message)
                else:
                    governance_session.commit_and_sync("Studio governance update")
                    status_badge.set_text(governance_session.state.status_message)
                author_handle.refresh()
                translator_handle.refresh()
                review_handle.refresh()
                gov_handle.refresh()
                ui.notify(status_badge.text, type="info")

            ui.button(t("preview_pdf"), icon="picture_as_pdf", on_click=_preview_pdf).props("outline color=white size=sm")
            ui.button(t("commit_sync"), icon="sync", on_click=_commit_sync).props("unelevated color=emerald-6 size=sm")

    # --- Mode Tabs ---
    with ui.tabs(value="author", on_change=lambda e: active_mode.update(tab=e.value)).classes("w-full bg-slate-100") as tabs:
        author_tab = ui.tab("author", label=t("tab_author"), icon="edit_note")
        translator_tab = ui.tab("translator", label=t("tab_translator"), icon="translate")
        review_tab = ui.tab("lector", label=t("tab_lector"), icon="rate_review")
        gov_tab = ui.tab("governance", label=t("tab_governance"), icon="admin_panel_settings")

    with ui.tab_panels(tabs, value="author").classes("w-full h-[calc(100vh-115px)] p-2"):
        author_handle = build_author_panel(author_tab, author_session, on_status=status_badge.set_text)
        translator_handle = build_translator_panel(translator_tab, translator_session, on_status=status_badge.set_text)
        review_handle = build_review_panel(review_tab, review_session, on_status=status_badge.set_text)
        gov_handle = build_governance_panel(gov_tab, governance_session, on_status=status_badge.set_text)

    # --- Modal 2: First-Run Sync Wizard for Invited Copies ---
    with ui.dialog().props("persistent") as first_run_dialog, ui.card().classes("w-[460px] p-5 gap-3"):
        ui.label(t("first_run_title")).classes("text-lg font-bold text-slate-900")
        ui.label(
            t(
                "first_run_desc",
                actor=governance_session.book.actor_id,
                inviter=governance_session.state.invited_by,
            )
        ).classes("text-sm text-slate-700")
        fr_endpoint = ui.input(t("your_sync_entpoint"),
            placeholder=t("sync_endpoint_ph"),
        ).classes("w-full")

        def _finish_first_run() -> None:
            try:
                governance_session.complete_first_run_sync(fr_endpoint.value, sync_immediately=True)
                first_run_dialog.close()
                author_handle.refresh()
                translator_handle.refresh()
                review_handle.refresh()
                gov_handle.refresh()
                status_badge.set_text(governance_session.state.status_message)
                ui.notify(governance_session.state.status_message, type="positive")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button(t("setup_later"), on_click=first_run_dialog.close).props("flat")
            ui.button(t("connect_sync"), icon="sync", on_click=_finish_first_run).props("color=primary")

    if governance_session.state.needs_sync_setup:
        first_run_dialog.open()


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
    """Starts the NiceGUI Studio either as a native desktop window or local web app."""
    effective_node = actor_id if actor_id else node_id
    state_holder = {
        "lb": LivingBook(book_path, node_id=effective_node, actor_id=actor_id),
    }

    def _build_sessions(lb: LivingBook) -> tuple[AuthorSession, TranslatorSession, ReviewSession, GovernanceSession]:
        return (
            AuthorSession(lb, lang=source_lang),
            TranslatorSession(lb, tm_db_path, source_lang=source_lang, target_lang=target_lang),
            ReviewSession(lb, source_lang=source_lang, target_lang=target_lang),
            GovernanceSession(lb, config_validator=BookConfig.from_yaml_text),
        )

    sessions = {"current": _build_sessions(state_holder["lb"])}

    def _switch_book(new_book_path: Path, new_actor_id: str) -> None:
        state_holder["lb"].close()
        new_lb = LivingBook(new_book_path, node_id=new_actor_id, actor_id=new_actor_id)
        state_holder["lb"] = new_lb
        sessions["current"] = _build_sessions(new_lb)

    app.on_shutdown(lambda: state_holder["lb"].close())

    @ui.page("/")
    def index_page() -> None:
        a_sess, t_sess, r_sess, g_sess = sessions["current"]
        build_studio_ui(a_sess, t_sess, r_sess, g_sess, on_switch_book=_switch_book)

    ui.run(
        title=f"Book-Flow Studio ({book_path.stem})",
        native=native,
        port=port,
        reload=False,
    )
