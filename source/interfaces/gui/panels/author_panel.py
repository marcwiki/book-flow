"""Author Studio panel (Typst / Lib / CSS editor, AST lint banner, outline & new-file dialog)."""

from __future__ import annotations

from pathlib import Path

from collections.abc import Callable
from nicegui import app, ui
import time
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
    author_editor: ui.codemirror | None = None

    def _handle_key(e) -> None:
        if e.action.keydown and e.key.lower() == "s" and e.modifiers.ctrl:
            save(False)

    ui.keyboard(on_key=_handle_key, ignore=[])

    async def jump_to_pdf_page() -> None:
        try:
            line_no = await ui.run_javascript("window.getTypstCursorLine ? window.getTypstCursorLine() : 1")
            page = author_session.resolve_page_for_line(int(line_no or 1))
            if page is None:
                ui.notify("Kein Label oberhalb des Cursors gefunden (oder PDF noch nicht gebaut).", type="warning")
                return
            pdf_path = _last_pdf_path or (
                    author_session.preview_dir / f"{author_session.book.book_id}_{author_session.lang}.pdf"
            )
            if not pdf_path.is_file():
                pdf_path = author_session.build_and_preview_pdf(open_viewer=False)
            _update_pdf_iframe(pdf_path, page=page)
            on_status(f"PDF -> Seite {page} (Zeile {line_no})")
        except Exception as exc:
            ui.notify(str(exc), type="negative")

    # Dialog on page root so Quasar renders it cleanly outside tab panels
    with ui.dialog() as new_file_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label(t("new_file_title")).classes("font-bold text-base")
        nf_cat = ui.select(
            options={
                "chapter": t("cat_chapter", lang=author_session.lang),
                "lib": t("cat_lib"),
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

    _rename_target_rel: str = ""
    with ui.dialog() as rename_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label("Rename File").classes("font-bold text-base")
        rn_name = ui.input("New file name").classes("w-full")

        def _confirm_rename() -> None:
            try:
                author_session.rename_file(_rename_target_rel, rn_name.value)
                rename_dialog.close()
                refresh()
                on_status(author_session.state.status_message)
                ui.notify(author_session.state.status_message, type="positive")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button(t("cancel"), on_click=rename_dialog.close).props("flat")
            ui.button("Rename", on_click=_confirm_rename).props("color=primary")

    _rename_img_ref: str = ""
    with ui.dialog() as rename_img_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label("Rename Image").classes("font-bold text-base")
        rn_img_name = ui.input("New image file name").classes("w-full")

        def _confirm_rename_img() -> None:
            try:
                author_session.rename_image(_rename_img_ref, rn_img_name.value)
                rename_img_dialog.close()
                refresh()
                on_status(author_session.state.status_message)
                ui.notify(author_session.state.status_message, type="positive")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button(t("cancel"), on_click=rename_img_dialog.close).props("flat")
            ui.button("Rename", on_click=_confirm_rename_img).props("color=primary")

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
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(t("bundled_images")).classes("font-bold text-sm text-slate-700")

                    async def _on_upload_image(e) -> None:
                        try:
                            data = await e.file.read()
                            author_session.add_image(e.file.name, data)
                            refresh()
                            on_status(author_session.state.status_message)
                            ui.notify(author_session.state.status_message, type="positive")
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")

                    ui.upload(
                        on_upload=_on_upload_image,
                        auto_upload=True,
                        label="Upload Image",
                    ).props("flat dense accept='image/*'").classes("w-full")

                    images_container = ui.column().classes("w-full gap-0.5 text-xs text-slate-500")

            with author_split.after:
                with ui.splitter(value=55).classes("w-full h-full") as editor_preview_split:
                    with editor_preview_split.before:
                        with ui.column().classes("w-full h-full p-3 gap-2"):
                            with ui.button("Aa Darstellung", icon="palette").props("outline size=sm color=dark"):
                                with ui.menu().classes("p-4 w-72 gap-3"):
                                    ui.label("Farbschema").classes("text-xs font-bold uppercase text-slate-500")
                                    ui.toggle(
                                        {"light": "Hell", "sepia": "Sepia", "dark": "Dunkel"},
                                        value="light",
                                        on_change=lambda e: ui.run_javascript(
                                            f"window.applyEditorAppearance({{theme: '{e.value}'}})"
                                        ),
                                    ).props("dense spread")

                                    ui.label("Schriftart").classes("text-xs font-bold uppercase text-slate-500 mt-2")
                                    ui.select(
                                        {"mono": "Monospace (Code)", "serif": "Serif (Buchdruck)",
                                         "sans": "Sans-Serif"},
                                        value="mono",
                                        on_change=lambda e: ui.run_javascript(
                                            f"window.applyEditorAppearance({{font: '{e.value}'}})"
                                        ),
                                    ).props("dense outlined").classes("w-full")

                                    ui.label("Schriftgrösse (px)").classes(
                                        "text-xs font-bold uppercase text-slate-500 mt-2")
                                    ui.slider(
                                        min=12,
                                        max=22,
                                        step=1,
                                        value=14,
                                        on_change=lambda e: ui.run_javascript(
                                            f"window.applyEditorAppearance({{size: {int(e.value)}}})"
                                        ),
                                    ).props("label-always")
                            with ui.row().classes("w-full items-center justify-between"):
                                author_file_label = ui.label("").classes("font-mono font-semibold text-sm")
                                ui.button(
                                    "PDF-Seite (Ctrl+J)",
                                    icon="my_location",
                                    on_click=jump_to_pdf_page,
                                ).props("id=btn-jump-pdf outline size=sm color=primary")
                                ui.button(
                                    t("save_lint"),
                                    icon="save",
                                    on_click=lambda: save(True),
                                ).props("id=btn-save-lint size=sm color=primary")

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
                                    "window.runTypstHighlight && window.runTypstHighlight(); window.applyEditorAppearance && window.applyEditorAppearance();"
                                ),
                            )

                    with editor_preview_split.after:
                        pdf_frame = ui.element("iframe").style(
                            "width: 100%; height: 100%; min-height: 75vh; border: none;"
                        )

    def _select_file(rel_path: str) -> None:
        author_session.select_file(rel_path)
        refresh()
        on_status(author_session.state.status_message)

    _mounted_preview_dir: str | None = None
    _last_pdf_path: Path | None = None

    def _update_pdf_iframe(pdf_path: Path, *, page: int | None = None) -> None:
        nonlocal _mounted_preview_dir, _last_pdf_path
        _last_pdf_path = pdf_path
        parent_str = str(pdf_path.parent)
        if _mounted_preview_dir != parent_str:
            app.add_static_files("/preview_build", parent_str)
            _mounted_preview_dir = parent_str
        frag = f"#page={page}" if page else ""
        pdf_frame.props(f'src="/preview_build/{pdf_path.name}?t={int(time.time() * 1000)}{frag}"')

    def save(auto_preview: bool = True) -> None:
        try:
            author_session.save_document(author_editor.value, auto_preview=False)
            refresh()
            if author_session.state.lint_error:
                on_status(author_session.state.status_message)
                ui.notify(author_session.state.lint_error, type="negative")
                return
            if auto_preview:
                pdf_path = author_session.build_and_preview_pdf(open_viewer=False)
                _update_pdf_iframe(pdf_path)
            on_status(author_session.state.status_message)
            ui.notify(author_session.state.status_message, type="positive")
        except Exception as exc:
            ui.notify(str(exc), type="negative")

    def refresh() -> None:
        st = author_session.state

        if author_editor is not None:
            active = st.active_file or ""
            author_editor.language = "css" if active.endswith(".css") else None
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
                with ui.row().classes("w-full items-center justify-between no-wrap gap-1"):
                    ui.button(
                        item.display_name,
                        on_click=lambda rel=item.rel_path: _select_file(rel),
                    ).props(
                        f"flat dense align=left {'color=primary' if is_active else 'color=dark'}"
                    ).classes("flex-1 text-xs font-mono truncate")

                    if item.display_name != "main.typ":
                        def _open_rename(it=item) -> None:
                            nonlocal _rename_target_rel
                            _rename_target_rel = it.rel_path
                            rn_name.set_value(Path(it.rel_path).name)
                            rename_dialog.open()

                        def _delete_item(rel=item.rel_path) -> None:
                            try:
                                author_session.delete_file(rel)
                                refresh()
                                on_status(author_session.state.status_message)
                                ui.notify(author_session.state.status_message, type="info")
                            except Exception as exc:
                                ui.notify(str(exc), type="negative")

                        ui.button(icon="edit", on_click=_open_rename).props("flat dense size=xs")
                        ui.button(icon="delete", on_click=_delete_item).props("flat dense size=xs color=negative")


        outline_container.clear()
        with outline_container:
            for heading in st.outline or ["(no headings)"]:
                ui.label(f"• {heading}")

        images_container.clear()
        with images_container:
            if not st.images:
                ui.label("(none)").classes("text-xs text-slate-400")
            for img in st.images:
                snippet = f'#image("/{img}", width: 85%)'
                with ui.row().classes("w-full items-center justify-between no-wrap gap-1"):
                    ui.button(
                        Path(img).name,
                        icon="image",
                        on_click=lambda s=snippet: (
                            ui.clipboard.write(s),
                            ui.notify(f"Copied: {s}", type="info"),
                        ),
                    ).props("flat dense align=left color=dark").classes("flex-1 text-xs font-mono truncate")

                    def _open_rename_img(im=img) -> None:
                        nonlocal _rename_img_ref
                        _rename_img_ref = im
                        rn_img_name.set_value(Path(im).name)
                        rename_img_dialog.open()

                    def _delete_img(im=img) -> None:
                        try:
                            author_session.delete_image(im)
                            refresh()
                            on_status(author_session.state.status_message)
                            ui.notify(author_session.state.status_message, type="info")
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")

                    ui.button(icon="edit", on_click=_open_rename_img).props("flat dense size=xs")
                    ui.button(icon="delete", on_click=_delete_img).props("flat dense size=xs color=negative")

    refresh()
    return StudioPanelHandle(refresh=refresh, save=save)
