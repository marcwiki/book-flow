"""Shared HTML/CSS constants and Social DRM helpers for HTML5, EPUB 3, and Obsidian renderers."""

from __future__ import annotations

import html

from .publishing import RenderContext

# Two-column grid macros: func_name -> (typst_param_name, inner_span_class)
TWO_COL_CALLS: dict[str, tuple[str, str]] = {
    "summary-box": ("title", "title"),
    "two-column-row": ("label", "label"),
}

# Mapping of Typst layout macro names to (html_tag, css_classes)
CALL_TAG_MAP: dict[str, tuple[str, str]] = {
    # Headings (h1 through h5)
    "h1-serif": ("h1", "h1-serif"),
    "h1-serif-large": ("h1", "h1-serif-large"),
    "h1-cursive": ("h1", "h1-cursive"),
    "h1-comment": ("h1", "comment-title giant-font"),
    "h2-comment": ("h2", "comment numbered"),
    "h3-cursive": ("h3", "cursive"),
    "h3-caps": ("h3", "caps"),
    "h3-comment-cursive": ("h3", "comment cursive"),
    "h3-comment-serif": ("h3", "comment serif"),
    "h3-main-title": ("p", "comment serif h3-main-title"),
    "h4-cursive": ("h4", "cursive"),
    "h4-comment-cursive": ("h4", "comment cursive"),
    "h4-comment-serif": ("h4", "comment serif"),
    "h4-main-title": ("p", "comment serif h4-main-title"),
    "h5-comment": ("h5", "comment"),
    "h5-serif": ("h5", "serif"),
    # Styled body paragraphs (p)
    "dropcap-par": ("p", "first-normal wide"),
    "first-normal": ("p", "first-normal"),
    "extract": ("p", "extract"),
    "stichwort": ("p", "stichwort"),
    "no-indent": ("p", "no-indent"),
    "double-indent": ("p", "double-indent"),
    "title-author": ("p", "title-author"),
    "title-main": ("p", "title-main"),
    "title-sub": ("p", "title-sub"),
    "title-publisher": ("p", "title-publisher"),
    "align-right": ("p", "align-right"),
    "small-note": ("p", "small-note"),
    "intro-cursive": ("p", "intro-cursive"),
    "speaker": ("p", "speaker"),
    "par-h1-subcaps": ("p", "par-h1-subcaps"),
    "par-h1-subtitle": ("p", "par-h1-subtitle"),
    "meta-teaser-h3-caps": ("p", "meta-teaser-h3-caps"),
    "par-h2-lead": ("p", "par-h2-lead"),
    "par-h1-lead": ("p", "par-h1-lead"),
    "question-cursive": ("p", "question-cursive"),
    "dropcap-par-compact": ("p", "dropcap-par-compact"),
    "meta-teaser-h4-caps": ("p", "meta-teaser-h4-caps"),
    "meta-teaser-h5-cursive": ("p", "meta-teaser-h5-cursive"),
}

def render_exlibris_html(ctx: RenderContext | None) -> str:
    """Generates a subtle Social DRM exlibris box when ctx.watermark is set."""
    if ctx is None or ctx.watermark is None:
        return ""
    wm = ctx.watermark
    ex_title = ctx.meta.get("exlibris-title", "Exlibris — Personal Copy")
    ex_label = ctx.meta.get("exlibris-label", "Licensed to")
    return (
        f'<div class="license-exlibris" data-license-id="{html.escape(wm.fingerprint, quote=True)}">\n'
        f'  <p class="exlibris-title">{html.escape(ex_title)}</p>\n'
        f'  <p class="exlibris-text">{html.escape(ex_label)} <strong>{html.escape(wm.buyer_name)}</strong> '
        f'(<code>{html.escape(wm.order_id)}</code> · <code>{html.escape(wm.fingerprint)}</code>)</p>\n'
        "</div>\n"
    )

def build_bilingual_media_css(breakpoint: int) -> str:
    """Returns the responsive @media CSS rules collapsing side-by-side bilingual rows on narrow screens."""
    bp = max(int(breakpoint), 200)
    return (
        f"    @media (max-width: {bp}px) {{\n"
        "      .bilingual-row { grid-template-columns: 1fr; gap: 0.4rem; }\n"
        "      .bilingual-source { border-right: none; border-left: 2px solid rgba(128, 128, 128, 0.35); padding-right: 0; padding-left: 0.75rem; font-size: 0.92em; }\n"
        "    }\n"
    )
