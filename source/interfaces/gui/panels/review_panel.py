"""Lector & Review panel for normalized source and translation comments."""

from __future__ import annotations

from collections.abc import Callable
from nicegui import ui

from source.interfaces.gui.panels import StudioPanelHandle
from source.interfaces.ui_i18n import t
from source.services.review_session import ReviewSession


def build_review_panel(
    review_tab: ui.tab,
    review_session: ReviewSession,
    *,
    on_status: Callable[[str], None],
) -> StudioPanelHandle:
    """Builds Panel 4 (Lector & Review Comments) and returns its refresh handle."""
    with ui.tab_panel(review_tab).classes("p-3 w-full h-full flex flex-col gap-3 overflow-y-auto"):
        # --- Top Control Bar: Scope, Target Language & Chapter ---
        with ui.row().classes("w-full gap-4 items-center flex-wrap shrink-0"):
            scope_sel = (
                ui.select(
                    options={
                        "source": t("review_scope_source"),
                        "translation": t("review_scope_translation"),
                    },
                    value=review_session.state.scope,
                    on_change=lambda e: (
                        review_session.set_scope(str(e.value)),
                        refresh(),
                    ),
                )
                .mark("review-scope-select")
                .props("dense outlined")
                .classes("w-64")
            )

            lang_inp = (
                ui.input(t("review_target_lang"), value=review_session.state.target_lang)
                .mark("review-lang-input")
                .props("dense outlined")
                .classes("w-28")
            )

            def _apply_lang() -> None:
                clean = lang_inp.value.strip().lower()
                if clean:
                    review_session.set_scope("translation", target_lang=clean)
                    refresh()

            lang_inp.on("keydown.enter", lambda _: _apply_lang())

            chap_sel = ui.select(
                options=review_session.state.chapters,
                value=review_session.state.active_stem or None,
                label=t("review_chapter"),
                on_change=lambda e: (
                    review_session.select_chapter(str(e.value)) if e.value else None,
                    refresh(),
                ),
            ).props("dense outlined").classes("w-56")

        # --- Main Split: Paragraphs/Segments (Left) vs. Comment Thread (Right) ---
        with ui.row().classes("w-full flex-1 min-h-[320px] gap-4 items-stretch no-wrap"):
            with ui.card().classes("flex-1 h-full min-h-0 p-3 flex flex-col"):
                ui.label(t("review_blocks_header")).classes(
                    "font-bold text-xs uppercase text-slate-500 mb-2 shrink-0")
                items_col = ui.column().classes("w-full flex-1 min-h-0 overflow-y-auto gap-2 pr-1")

            with ui.card().classes("w-96 h-full min-h-0 p-3 flex flex-col"):
                thread_title = ui.label("").classes("font-bold text-xs uppercase text-slate-500 mb-2 shrink-0")
                thread_col = ui.column().classes("w-full flex-1 min-h-0 overflow-y-auto gap-2 pr-1")
                ui.separator().classes("my-2 shrink-0")

                comment_inp = (
                    ui.textarea(placeholder=t("review_comment_ph"))
                    .mark("review-comment-input")
                    .props("outlined rows=3")
                    .classes("w-full text-sm")
                )

                def _post_comment() -> None:
                    try:
                        review_session.add_comment(comment_inp.value)
                        comment_inp.set_value("")
                        refresh()
                        on_status(review_session.state.status_message)
                        ui.notify(review_session.state.status_message, type="positive")
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                post_btn = (
                    ui.button(
                        t("review_post_comment"),
                        icon="add_comment",
                        on_click=_post_comment,
                    )
                    .mark("review-post-btn")
                    .props("unelevated color=primary size=sm")
                    .classes("self-end mt-1")
                )
                readonly_lbl = ui.label(t("review_read_only_hint")).classes("text-xs text-slate-400")

    def refresh() -> None:
        review_session.refresh()
        st = review_session.state

        scope_sel.set_value(st.scope)
        lang_inp.set_value(st.target_lang)
        lang_inp.set_visibility(st.scope == "translation")
        chap_sel.set_options(st.chapters, value=st.active_stem or None)

        post_btn.set_visibility(st.can_comment)
        comment_inp.set_visibility(st.can_comment)
        readonly_lbl.set_visibility(not st.can_comment)

        items_col.clear()
        with items_col:
            for item in st.items:
                is_sel = item.anchor == st.selected_anchor
                border_cls = "border-primary bg-blue-50/40" if is_sel else "border-slate-200"

                def _pick(anc=item.anchor) -> None:
                    review_session.select_anchor(anc)
                    refresh()

                with ui.card().on("click", _pick).classes(
                    f"w-full p-2.5 border cursor-pointer shadow-none {border_cls}"
                ):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(item.anchor).classes("text-xs font-mono text-slate-400")
                        with ui.row().classes("items-center gap-2"):
                            if item.open_comments > 0:
                                ui.badge(str(item.open_comments), color="amber-8").classes("text-xs")
                            if st.scope == "translation" and st.can_approve:
                                def _toggle_approve(e, anc=item.anchor) -> None:
                                    try:
                                        review_session.set_segment_approval(anc, approved=bool(e.value))
                                        refresh()
                                        on_status(review_session.state.status_message)
                                    except Exception as exc:
                                        ui.notify(str(exc), type="negative")

                                ui.checkbox(
                                    t("review_approved"),
                                    value=(item.segment_status == "approved"),
                                    on_change=_toggle_approve,
                                ).props("dense").classes("text-xs")

                    ui.label(item.source_text).classes("text-sm text-slate-800 whitespace-pre-wrap mt-1")
                    if st.scope == "translation":
                        ui.label(item.target_text or "—").classes(
                            "text-sm text-emerald-900 bg-emerald-50/60 p-1.5 rounded whitespace-pre-wrap mt-1"
                        )

        thread_title.set_text(t("review_thread_header", anchor=st.selected_anchor or "-"))
        thread_col.clear()
        with thread_col:
            if not st.thread:
                ui.label(t("review_no_comments")).classes("text-xs text-slate-400")
            for cmt in st.thread:
                card_bg = "bg-slate-50 opacity-75" if cmt.status == "resolved" else "bg-amber-50/50"
                with ui.card().classes(f"w-full p-2.5 border shadow-none {card_bg}"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(f"{cmt.actor_name} · {cmt.created_at[:16]}").classes(
                            "text-xs font-semibold text-slate-600"
                        )
                        next_st = "open" if cmt.status == "resolved" else "resolved"
                        btn_lbl = t("review_reopen") if cmt.status == "resolved" else t("review_resolve")

                        def _toggle_cmt(cid=cmt.id, target_st=next_st) -> None:
                            review_session.set_comment_status(cid, target_st)
                            refresh()
                            on_status(review_session.state.status_message)

                        ui.button(btn_lbl, on_click=_toggle_cmt).mark(
                            "review-toggle-status-btn"
                        ).props("outline size=sm color=primary")

                    ui.label(cmt.body).classes("text-sm text-slate-800 whitespace-pre-wrap mt-1")

    refresh()
    return StudioPanelHandle(refresh=refresh)
