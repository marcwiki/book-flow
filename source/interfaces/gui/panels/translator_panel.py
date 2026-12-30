"""Translator Studio panel (CAT segment grid, target editor & fuzzy TM suggestions)."""

from __future__ import annotations

from collections.abc import Callable
from nicegui import ui

from source.interfaces.gui.panels import StudioPanelHandle
from source.services.translator_session import TranslatorSession
from source.interfaces.ui_i18n import t

def build_translator_panel(
    translator_tab: ui.tab,
    translator_session: TranslatorSession,
    *,
    on_status: Callable[[str], None],
) -> StudioPanelHandle:

    """Builds Panel 2 (CAT Translator Studio) and returns its refresh/save handle."""
    with ui.tab_panel(translator_tab).classes("p-0 h-full"):
        with ui.splitter(value=52).classes("w-full h-full border rounded") as cat_split:
            with cat_split.before:
                with ui.column().classes("w-full h-full p-3 gap-2"):
                    with ui.row().classes("w-full items-center justify-between gap-2"):
                        header_lbl = ui.label(
                            t(
                                "segments_header",
                                src=translator_session.source_lang,
                                tgt=translator_session.target_lang,
                            )
                        ).classes("font-bold text-sm text-slate-700")

                        with ui.row().classes("items-center gap-2"):
                            lang_select = (
                                ui.select(
                                    options=translator_session.available_target_langs(),
                                    value=translator_session.target_lang,
                                    on_change=lambda e: _select_lang(str(e.value)),
                                )
                                .mark("cat-lang-select")
                                .props("dense outlined")
                                .classes("w-24")
                            )

                            chapter_select = (
                                ui.select(
                                    options=translator_session.state.chapter_stems or ["main"],
                                    value=translator_session.state.active_stem or "main",
                                    on_change=lambda e: _select_chapter(str(e.value)),
                                )
                                .mark("cat-chapter-select")
                                .props("dense outlined")
                                .classes("w-48")
                            )

                    with ui.scroll_area().classes("w-full flex-1 pr-1") as seg_scroll:
                        segments_col = ui.column().classes("w-full gap-1.5")

            with cat_split.after:
                with ui.column().classes("w-full h-full p-3 gap-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(t("source_segment")).classes("font-bold text-xs uppercase text-slate-500")
                        ui.button(
                            t("copy_source"),
                            icon="content_copy",
                            on_click=lambda: (
                                ui.clipboard.write(cat_source_label.value),
                                ui.notify(t("copied_to_clipboard"), type="info"),
                            ),
                        ).props("flat dense size=sm color=primary")

                    cat_source_label = (
                        ui.textarea(value="")
                        .mark("cat-source-text")
                        .props("readonly filled autogrow")
                        .classes("w-full text-sm select-text")
                    )

                    ui.label(t("target_translation")).classes("font-bold text-xs uppercase text-slate-500")
                    cat_editor = (
                        ui.textarea(placeholder=t("enter_translation_ph"))
                        .mark("cat-target-editor")
                        .props("outlined rows=5")
                        .classes("w-full font-sans text-sm")
                    )

                    with ui.row().classes("w-full justify-between items-center"):
                        ui.button(
                            t("save_segment"),
                            icon="check",
                            on_click=lambda: save(False),
                        ).mark("cat-save-btn").props("color=primary size=sm")
                        ui.button(
                            t("save_and_next"),
                            icon="arrow_forward",
                            on_click=lambda: _save_and_next(),
                        ).mark("cat-save-next-btn").props("outline color=primary size=sm")

                    ui.separator()
                    ui.label(t("tm_header")).classes("font-bold text-xs uppercase text-slate-500")
                    tm_matches_col = ui.column().classes("w-full gap-1.5 overflow-y-auto")

    def _select_lang(lang: str) -> None:
        if lang == translator_session.target_lang:
            return
        translator_session.set_target_lang(lang)
        refresh()
        on_status(translator_session.state.status_message)

    def _select_chapter(chapter_stem: str) -> None:
        translator_session.select_chapter(chapter_stem)
        refresh()
        on_status(translator_session.state.status_message)

    def _select_segment(index: int) -> None:
        translator_session.select_segment(index)
        refresh()

    def save(auto_preview: bool = False) -> None:
        try:
            translator_session.save_segment_translation(cat_editor.value, auto_preview=auto_preview)
            refresh()
            on_status(translator_session.state.status_message)
        except PermissionError as exc:
            ui.notify(str(exc), type="negative")

    def _save_and_next() -> None:
        save(False)
        translator_session.next_segment()
        refresh()

    def refresh() -> None:
        st = translator_session.state
        header_lbl.set_text(
            t("segments_header", src=translator_session.source_lang, tgt=translator_session.target_lang)
        )
        langs = translator_session.available_target_langs()
        if langs and lang_select.value != translator_session.target_lang:
            lang_select.set_options(langs, value=translator_session.target_lang)
        if st.chapter_stems:
            chapter_select.set_options(st.chapter_stems, value=st.active_stem)

        cur = translator_session.current_segment
        cat_source_label.set_value(cur.source_text if cur else "(no segment)")
        cat_editor.set_value(cur.target_text if cur else "")

        segments_col.clear()
        with segments_col:
            for idx, seg in enumerate(st.segments):
                is_sel = idx == st.selected_index
                bg = "bg-blue-50 border-blue-400" if is_sel else "bg-white border-slate-200"
                with ui.card().classes(f"w-full p-2.5 border cursor-pointer {bg}").on(
                    "click", lambda i=idx: _select_segment(i)
                ):
                    with ui.row().classes("w-full items-center justify-between text-xs"):
                        ui.label(seg.segment_key).classes("font-mono font-semibold text-slate-600")
                        ui.badge(
                            seg.status,
                            color="green" if seg.status == "translated" else "amber",
                        )
                    ui.label(seg.source_text).classes("text-xs text-slate-800 line-clamp-2 mt-1")
                    if seg.target_text:
                        ui.label(seg.target_text).classes("text-xs text-emerald-700 line-clamp-2 mt-0.5")

        tm_matches_col.clear()
        with tm_matches_col:
            if not st.fuzzy_matches:
                ui.label(t("no_fuzzy_matches")).classes("text-xs text-slate-400")
            for idx, match in enumerate(st.fuzzy_matches, start=1):
                with ui.card().classes("w-full p-2 bg-amber-50/60 border border-amber-200"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.badge(f"#{idx} • {match.score:.0f}%", color="amber")
                        ui.button(
                            t("insert"),
                            on_click=lambda txt=match.target_text: cat_editor.set_value(txt),
                        ).props("flat dense size=xs color=primary")
                    ui.label(match.target_text).classes("text-xs text-slate-800 mt-1")

        if st.segments:
            weights = [
                1.0 + len(s.source_text) / 90.0 + (1.0 + len(s.target_text) / 90.0 if s.target_text else 0.0)
                for s in st.segments
            ]
            total_w = sum(weights)
            center_w = sum(weights[: st.selected_index]) + weights[st.selected_index] * 0.5
            viewport_w = 7.0  # entspricht ca. 3–4 sichtbaren Karten im Fenster
            scrollable_w = max(1.0, total_w - viewport_w)
            ratio = max(0.0, min(1.0, (center_w - viewport_w * 0.5) / scrollable_w))
            seg_scroll.scroll_to(percent=ratio)

    refresh()
    return StudioPanelHandle(refresh=refresh, save=save)
