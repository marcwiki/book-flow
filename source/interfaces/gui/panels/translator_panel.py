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

    def _chapter_options() -> dict[str, str]:
        stems = translator_session.state.chapter_stems or ["main"]
        progress = translator_session.get_chapter_progress()
        options: dict[str, str] = {}
        for stem in stems:
            done, total = progress.get(stem, (0, 0))
            if total > 0:
                pct = int(round((done / total) * 100))
                rem = max(0, total - done)
                badge = "100% ✓" if rem == 0 else f"{pct}% ({rem} offen)"
                options[stem] = f"{stem} — {badge}"
            else:
                options[stem] = stem
        return options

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
                                    options=_chapter_options(),
                                    value=translator_session.state.active_stem or "main",
                                    on_change=lambda e: _select_chapter(str(e.value)),
                                )
                                .mark("cat-chapter-select")
                                .props("dense outlined")
                                .classes("w-48")
                            )

                    with ui.row().classes("w-full items-center gap-1.5"):
                        search_input = (
                            ui.input(placeholder="Suchen (Quelle & Ziel)...")
                            .mark("cat-search-input")
                            .props("dense outlined clearable")
                            .classes("flex-1 text-xs")
                        )
                        search_count_lbl = ui.label("").classes("text-xs text-slate-500 font-mono")
                        ui.button(
                            icon="travel_explore",
                            on_click=lambda: _jump_next_book_hit(),
                        ).props("flat dense size=sm color=primary").tooltip("Nächster Treffer im ganzen Buch")

                    search_input.on_value_change(lambda _: refresh())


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

                    auto_save_timer = ui.timer(
                        1.5,
                        lambda: _auto_save_if_dirty(),
                        active=False,
                        once=True,
                    )

                    def _on_editor_change() -> None:
                        cur = translator_session.current_segment
                        if cur is None:
                            return
                        if (cat_editor.value or "").strip() != (cur.target_text or "").strip():
                            auto_save_timer.activate()

                    cat_editor.on_value_change(lambda _: _on_editor_change())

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
                    ui.button(
                        t("preview_pdf"),
                        icon="picture_as_pdf",
                        on_click=lambda: save(True),
                    ).mark("cat-preview-pdf-btn").props("outline color=secondary size=sm")
                    ui.separator()
                    ui.label(t("tm_header")).classes("font-bold text-xs uppercase text-slate-500")
                    tm_matches_col = ui.column().classes("w-full gap-1.5 overflow-y-auto")

    def _auto_save_if_dirty() -> None:
        auto_save_timer.deactivate()
        cur = translator_session.current_segment
        if cur is None:
            return
        current_val = (cat_editor.value or "").strip()
        if current_val != (cur.target_text or "").strip():
            try:
                translator_session.save_segment_translation(current_val, auto_preview=False)
                on_status(f"Auto-saved [{cur.segment_key}]")
            except PermissionError:
                pass

    def _select_lang(lang: str) -> None:
        if lang == translator_session.target_lang:
            return
        _auto_save_if_dirty()
        translator_session.set_target_lang(lang)
        refresh()
        on_status(translator_session.state.status_message)

    def _select_chapter(chapter_stem: str) -> None:
        if chapter_stem == translator_session.state.active_stem:
            return
        _auto_save_if_dirty()
        translator_session.select_chapter(chapter_stem)
        refresh()
        on_status(translator_session.state.status_message)

    def _select_segment(index: int) -> None:
        if index == translator_session.state.selected_index:
            return
        _auto_save_if_dirty()
        translator_session.select_segment(index)
        refresh()

    def _jump_next_book_hit() -> None:
        q = (search_input.value or "").strip()
        if not q:
            return
        hits = translator_session.search_across_chapters(q)
        if not hits:
            ui.notify(f"no hit for '{q}' in book.", type="warning")
            return
        cur_stem = translator_session.state.active_stem
        cur_idx = translator_session.state.selected_index
        # Look for next hit (Wrap-around)
        next_hit = next(
            ((s, i) for s, i, _ in hits if (s > cur_stem) or (s == cur_stem and i > cur_idx)),
            (hits[0][0], hits[0][1]),
        )
        _auto_save_if_dirty()
        if next_hit[0] != cur_stem:
            translator_session.select_chapter(next_hit[0])
        translator_session.select_segment(next_hit[1])
        refresh()
        on_status(f"Treffer in {next_hit[0]} (#{next_hit[1] + 1}) — {len(hits)} gesamt")


    def save(auto_preview: bool = False) -> None:
        auto_save_timer.deactivate()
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
            chapter_select.set_options(_chapter_options(), value=st.active_stem)

        cur = translator_session.current_segment
        cat_source_label.set_value(cur.source_text if cur else "(no segment)")
        cat_editor.set_value(cur.target_text if cur else "")

        query = (search_input.value or "").strip().lower()
        visible_items = [
            (idx, seg)
            for idx, seg in enumerate(st.segments)
            if not query
               or query in seg.source_text.lower()
               or query in seg.target_text.lower()
               or query in seg.segment_key.lower()
        ]
        search_count_lbl.set_text(f"{len(visible_items)}/{len(st.segments)}" if query else "")

        segments_col.clear()
        with segments_col:
            for idx, seg in visible_items:
                is_sel = idx == st.selected_index
                bg = "bg-blue-50 border-blue-400 selected-seg-card" if is_sel else "bg-white border-slate-200"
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
            ui.timer(
                0.05,
                lambda: ui.run_javascript(
                    "document.querySelector('.selected-seg-card')?.scrollIntoView({block: 'nearest', behavior: 'smooth'});"
                ),
                once=True,
            )

    refresh()
    return StudioPanelHandle(refresh=refresh, save=save)
