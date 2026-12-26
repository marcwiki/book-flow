"""Author Studio panel (Typst / Lib / CSS editor, AST lint banner, outline & new-file dialog)."""

from __future__ import annotations

from collections.abc import Callable
from nicegui import ui

from source.interfaces.gui.panels import StudioPanelHandle
from source.services.author_session import AuthorSession
from source.interfaces.gui.typst_highlight import register_typst_highlighter
from source.interfaces.ui_i18n import t


def build_author_panel(
    author_tab: ui.tab,
    author_session: AuthorSession,
    *,
    on_status: Callable[[str], None],
) -> StudioPanelHandle:
    """Builds Panel 1 (Author Studio) and returns its refresh/save handle."""

    register_typst_highlighter()

    # Dialog on page root so Quasar renders it cleanly outside tab panels
    with ui.dialog() as new_file_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label(t("new_file_title")).classes("font-bold text-base")
        nf_cat = ui.select(
            options={
                "chapter": t("cat_chapter", lang=author_session.lang),
                "lib": t("cat_lib"),
                "css": t("cat_css"),
            },
            value="chapter",
            label=t("file_type"),
        ).classes("w-full")
        nf_name = ui.input(t("file_name"), placeholder=t("file_name_ph")).classes("w-full")
        nf_heading = ui.input(t("initial_heading"), value=t("initial_heading_default")).classes("w-full")

        def _create_new_file() -> None:
            try:
                author_session.create_file(
                    nf_name.value,
                    category=str(nf_cat.value),
                    initial_heading=nf_heading.value,
                )
                nf_name.set_value("")
                new_file_dialog.close()
                refresh()
                on_status(author_session.state.status_message)
                ui.notify(author_session.state.status_message, type="positive")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button(t("cancel"), on_click=new_file_dialog.close).props("flat")
            ui.button(t("create"), on_click=_create_new_file).props("color=primary")

    with ui.tab_panel(author_tab).classes("p-0 h-full"):
        with ui.splitter(value=24).classes("w-full h-full border rounded") as author_split:
            with author_split.before:
                with ui.column().classes("w-full h-full p-3 gap-2 bg-slate-50 overflow-y-auto"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(t("files_layout")).classes("font-bold text-sm text-slate-700")
                        ui.button(
                            t("new_file"),
                            icon="add",
                            on_click=new_file_dialog.open,
                        ).props("dense flat color=primary")
                    files_container = ui.column().classes("w-full gap-1")

                    ui.separator()
                    ui.label(t("section_outline")).classes("font-bold text-sm text-slate-700")
                    outline_container = ui.column().classes("w-full gap-0.5 text-xs text-slate-600")

                    ui.separator()
                    ui.label(t("bundled_images")).classes("font-bold text-sm text-slate-700")
                    images_container = ui.column().classes("w-full gap-0.5 text-xs text-slate-500")

            with author_split.after:
                with ui.column().classes("w-full h-full p-3 gap-2"):
                    with ui.row().classes("w-full items-center justify-between"):
                        author_file_label = ui.label("").classes("font-mono font-semibold text-sm")
                        ui.button(
                            t("save_lint"),
                            icon="save",
                            on_click=lambda: save(False),
                        ).props("size=sm color=primary")

                    lint_banner = ui.label("").classes(
                        "w-full bg-red-100 text-red-800 border border-red-300 rounded px-3 py-1.5 text-xs font-mono"
                    )
                    lint_banner.set_visibility(False)

                    author_editor = ui.codemirror(
                        value=author_session.state.editor_text,
                        language=None,
                        theme="githubLight",
                        line_wrapping=True,
                    ).classes("w-full flex-grow border rounded font-mono text-sm")

                    ui.timer(
                        0.25,
                        lambda: ui.run_javascript(
                            "window.runTypstHighlight && window.runTypstHighlight()"
                        ),
                    )

    def _select_file(rel_path: str) -> None:
        author_session.select_file(rel_path)
        refresh()
        on_status(author_session.state.status_message)

    def save(auto_preview: bool = False) -> None:
        try:
            author_session.save_document(author_editor.value, auto_preview=auto_preview)
            refresh()
            on_status(author_session.state.status_message)
        except PermissionError as exc:
            ui.notify(str(exc), type="negative")

    def refresh() -> None:
        st = author_session.state

        active = st.active_file or ""
        author_editor.language = "css" if active.endswith(".css") else None

        author_file_label.set_text(st.active_file or "")
        if author_editor.value != st.editor_text:
            author_editor.set_value(st.editor_text)

        if st.lint_error:
            lint_banner.set_text(f"AST LINT ERROR: {st.lint_error}")
            lint_banner.set_visibility(True)
        else:
            lint_banner.set_visibility(False)

        files_container.clear()
        with files_container:
            for item in st.files:
                is_active = item.rel_path == st.active_file
                ui.button(
                    item.display_name,
                    on_click=lambda rel=item.rel_path: _select_file(rel),
                ).props(
                    f"flat dense align=left {'color=primary' if is_active else 'color=dark'}"
                ).classes("w-full text-xs font-mono")

        outline_container.clear()
        with outline_container:
            for heading in st.outline or ["(no headings)"]:
                ui.label(f"• {heading}")

        images_container.clear()
        with images_container:
            for img in st.images or ["(none)"]:
                ui.label(img)

    refresh()
    return StudioPanelHandle(refresh=refresh, save=save)
