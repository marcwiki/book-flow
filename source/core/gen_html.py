"""Semantic HTML5 and XHTML fragment renderer for Book-Flow AST blocks."""

from __future__ import annotations

import html
import re

from .models import (
    Block,
    CallBlock,
    HeadingBlock,
    OUTLINE_FUNCS,
    ParagraphBlock,
    RawBlock,
    RenderContext,
    TocEntry,
    strip_label,
)
from .toc import resolve_outline_entries

HTML_IGNORED_CALLS: frozenset[str] = frozenset({
    "layout-cover",
    "chapter-counter-reset",
})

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

_INTERNAL_LINK_RE = re.compile(r"#link\(&lt;([a-zA-Z0-9_.:-]+)&gt;\)\[([^\]]+)\]")
_EXTERNAL_LINK_RE = re.compile(r'#link\("([^"]+)"\)\[([^\]]+)\]')
_LINEBREAK_RE = re.compile(r"\\\s+")
_BOLD_RE = re.compile(r"\*([^*]+)\*")
_ITALIC_RE = re.compile(r"(?<!\w)_([^_]+)_(?!\w)")
_CODE_RE = re.compile(r"`([^`]+)`")


def _resolve_href(target_label: str, ctx: RenderContext) -> str:
    """Builds the target HTML/XHTML URL for a cross-reference label."""
    if ctx.label_to_target and target_label in ctx.label_to_target:
        return f"{ctx.label_to_target[target_label]}{ctx.html_ext}#{target_label}"
    return f"#{target_label}"


def inline_to_html(text: str, ctx: RenderContext) -> str:
    """Converts Typst inline markup (links, bold, italic, code, line breaks) into HTML."""
    out = html.escape(text, quote=False)

    out = _INTERNAL_LINK_RE.sub(
        lambda m: f'<a href="{_resolve_href(m.group(1), ctx)}">{m.group(2)}</a>',
        out,
    )
    out = _EXTERNAL_LINK_RE.sub(
        r'<a href="\1" target="_blank" rel="noopener">\2</a>', out
    )
    out = _LINEBREAK_RE.sub("<br>\n", out)
    out = _BOLD_RE.sub(r"<strong>\1</strong>", out)
    out = _ITALIC_RE.sub(r"<em>\1</em>", out)
    out = _CODE_RE.sub(r"<code>\1</code>", out)

    return out


def render_toc_html(entries: list[TocEntry], ctx: RenderContext) -> str:
    """Renders outline entries as <nav>/<ul> in single-language or responsive bilingual rows."""
    if not entries:
        return ""

    # 1. Single-Language: 100 % unverändert wie bisher
    if not ctx.bilingual:
        tag = ctx.toc_tag
        lines: list[str] = [f'<{tag} class="book-toc">', "  <ul>"]
        for entry in entries:
            href = _resolve_href(entry.label, ctx)
            num_html = (
                f'<span class="toc-number">{entry.number}.</span> '
                if entry.number
                else ""
            )
            title_html = inline_to_html(entry.title, ctx)
            teaser_html = (
                f'\n      <p class="toc-teaser">{inline_to_html(entry.teaser, ctx)}</p>'
                if entry.teaser
                else ""
            )
            lines.append(
                f'    <li class="toc-level-{entry.level}">'
                f'<a href="{href}">{num_html}{title_html}</a>{teaser_html}'
                f"</li>"
            )
        lines.extend(["  </ul>", f"</{tag}>"])
        return "\n".join(lines)

    # 2. Bilingual: Responsive 2-Spalten-Layout analog zum Fließtext
    lines = ['<div class="book-toc book-toc-bilingual" role="navigation">']
    for entry in entries:
        href = _resolve_href(entry.label, ctx)
        num_html = (
            f'<span class="toc-number">{entry.number}.</span> '
            if entry.number
            else ""
        )

        src_raw = entry.src_title or entry.title
        tgt_raw = entry.title
        src_title_html = inline_to_html(src_raw, ctx)
        tgt_title_html = inline_to_html(tgt_raw, ctx)

        src_teaser_html = ""
        tgt_teaser_html = ""
        if entry.teaser or entry.src_teaser:
            src_t_raw = entry.src_teaser or entry.teaser or ""
            tgt_t_raw = entry.teaser or ""
            if src_t_raw:
                src_teaser_html = f'\n      <p class="toc-teaser">{inline_to_html(src_t_raw, ctx)}</p>'
            if tgt_t_raw:
                tgt_teaser_html = f'\n      <p class="toc-teaser">{inline_to_html(tgt_t_raw, ctx)}</p>'

        lines.append(
            f'  <div class="bilingual-row toc-entry toc-level-{entry.level}">\n'
            f'    <div class="bilingual-source" lang="{ctx.source_lang}">\n'
            f'      <p class="toc-link"><a href="{href}">{num_html}{src_title_html}</a></p>{src_teaser_html}\n'
            f'    </div>\n'
            f'    <div class="bilingual-target" lang="{ctx.lang}">\n'
            f'      <p class="toc-link"><a href="{href}">{num_html}{tgt_title_html}</a></p>{tgt_teaser_html}\n'
            f'    </div>\n'
            f'  </div>'
        )

    lines.append("</div>")
    return "\n".join(lines)


def _format_heading_inner(
    label: str, body_html: str, ctx: RenderContext
) -> tuple[str, bool]:
    """Formats heading inner HTML with an optional section number. Returns (html, is_numbered)."""
    number = ctx.heading_number_for(label)
    if not number:
        return body_html, False
    num_clean = number.rstrip(".")
    inner = (
        f'<span class="number">{html.escape(num_clean)}.</span>'
        f'<span class="text">{body_html}</span>'
    )
    return inner, True


def render_call_to_html(block: CallBlock, ctx: RenderContext) -> str:
    """Converts a Typst library macro call into semantic HTML."""
    if block.func in HTML_IGNORED_CALLS or block.func.startswith("meta-teaser"):
        return ""

    if block.func in OUTLINE_FUNCS:
        if not ctx.toc_entries:
            return ""
        return render_toc_html(resolve_outline_entries(block, ctx.toc_entries), ctx)

    body_raw = ctx.text_for(block.label, block.body.strip()) if block.body else ""
    body_html = inline_to_html(body_raw, ctx) if body_raw else ""
    resolved_params = ctx.resolve_call_params(block)

    if block.func == "meta-set":
        meta_key = html.escape(resolved_params.get("_key", "meta"))
        return f'<meta name="{meta_key}" content="{html.escape(body_raw)}">'

    data_attrs = " ".join(
        f'data-{k.lstrip("_")}="{html.escape(v)}"'
        for k, v in resolved_params.items()
        if k.startswith("_")
    )
    attr_str = f" {data_attrs}" if data_attrs else ""

    # 1. Two-column grid macros (summary-box and two-column-row)
    if block.func in TWO_COL_CALLS:
        param_key, span_cls = TWO_COL_CALLS[block.func]
        left_content = (
            inline_to_html(resolved_params[param_key], ctx)
            if param_key in resolved_params
            else ""
        )
        return (
            f'<p id="{block.label}" class="{block.func} typst-{block.func}"{attr_str}>'
            f'<span class="{span_cls}">{left_content}</span>'
            f'<span class="text">{body_html}</span></p>'
        )

    # 2. Known semantic book elements (h1-h5, styled p)
    if block.func in CALL_TAG_MAP:
        tag, css_classes = CALL_TAG_MAP[block.func]
        full_class = f"{css_classes} typst-{block.func}".strip()

        if tag.startswith("h"):
            inner, _ = _format_heading_inner(block.label, body_html, ctx)
        else:
            prefix = (
                f'<span class="call-title">{inline_to_html(resolved_params["title"], ctx)}</span> '
                if "title" in resolved_params
                else ""
            )
            inner = f"{prefix}{body_html}"

        return f'<{tag} id="{block.label}" class="{full_class}"{attr_str}>{inner}</{tag}>'

    # 3. Fallback container for custom/unknown macro calls
    title_html = (
        f'<div class="call-title">{inline_to_html(resolved_params["title"], ctx)}</div>\n  '
        if "title" in resolved_params
        else ""
    )
    return (
        f'<div id="{block.label}" class="typst-{block.func}"{attr_str}>\n'
        f'  {title_html}<div class="call-body">{body_html}</div>\n'
        f"</div>"
    )

def _wrap_bilingual_pair(
    source_html: str, target_html: str, ctx: RenderContext
) -> str:
    """Wraps source and target HTML blocks side-by-side when bilingual mode is active."""
    if not ctx.bilingual or not source_html or source_html == target_html:
        return target_html

    src_lang_attr = f' lang="{html.escape(ctx.source_lang)}"' if ctx.source_lang else ""
    tgt_lang_attr = f' lang="{html.escape(ctx.lang)}"' if ctx.lang else ""
    return (
        '<div class="bilingual-row">\n'
        f'  <div class="bilingual-source"{src_lang_attr}>{source_html}</div>\n'
        f'  <div class="bilingual-target"{tgt_lang_attr}>{target_html}</div>\n'
        "</div>"
    )

def _render_paragraph_or_code(
    raw_text: str,
    ctx: RenderContext,
    elem_id: str | None = None,
    cls_attr: str = "",
) -> str:
    """Renders fenced ``` or multiline ` code blocks as <pre><code> and normal text as <p>."""
    id_attr = f' id="{elem_id}"' if elem_id else ""
    stripped = raw_text.strip()
    if stripped.startswith("```") and stripped.endswith("```") and len(stripped) >= 6:
        lines = stripped.splitlines()
        lang = lines[0][3:].strip()
        lang_cls = f' class="language-{html.escape(lang)}"' if lang else ""
        code_body = "\n".join(lines[1:-1])
        return f"<pre{id_attr}{cls_attr}><code{lang_cls}>{html.escape(code_body)}</code></pre>"

    if stripped.startswith("`") and stripped.endswith("`") and "\n" in stripped:
        code_body = stripped[1:-1].strip("\r\n")
        return f"<pre{id_attr}{cls_attr}><code>{html.escape(code_body)}</code></pre>"

    return f"<p{id_attr}{cls_attr}>{inline_to_html(raw_text, ctx)}</p>"


def render_html_fragment(blocks: list[Block], ctx: RenderContext) -> str:
    """Renders a list of AST blocks into a semantic HTML fragment."""
    html_parts: list[str] = []

    for block in blocks:
        if isinstance(block, RawBlock):
            stripped = block.raw.strip()
            if stripped.startswith("//"):
                comment_text = stripped.lstrip("/").strip()
                html_parts.append(f"<!-- {html.escape(comment_text)} -->")
            continue

        if isinstance(block, HeadingBlock):
            lvl = min(max(block.level, 1), 6)
            classes = list(block.css_classes)
            target_text = inline_to_html(ctx.text_for(block.label, block.text), ctx)
            inner_html, is_numbered = _format_heading_inner(block.label, target_text, ctx)
            if is_numbered and "numbered" not in classes:
                classes.append("numbered")

            class_attr = f' class="{" ".join(classes)}"' if classes else ""
            heading_html = f'<h{lvl} id="{block.label}"{class_attr}>{inner_html}</h{lvl}>'

            if (
                lvl == 2
                and "comment" in classes
                and "h2-comment-second-line" in ctx.meta
            ):
                sub = inline_to_html(ctx.meta["h2-comment-second-line"], ctx)
                heading_html += f'\n<p class="h2-comment-subtitle">{sub}</p>'

            if ctx.bilingual:
                src_text = inline_to_html(block.text, ctx)
                src_inner, _ = _format_heading_inner(block.label, src_text, ctx)
                src_html = f"<h{lvl}{class_attr}>{src_inner}</h{lvl}>"
                html_parts.append(_wrap_bilingual_pair(src_html, heading_html, ctx))
            else:
                html_parts.append(heading_html)

        elif isinstance(block, ParagraphBlock):
            cls_attr = f' class="{" ".join(block.css_classes)}"' if block.css_classes else ""
            tgt_raw = ctx.text_for(block.label, block.text)
            target_el = _render_paragraph_or_code(tgt_raw, ctx, elem_id=block.label, cls_attr=cls_attr)

            if ctx.bilingual and tgt_raw != block.text:
                src_el = _render_paragraph_or_code(block.text, ctx, cls_attr=cls_attr)
                html_parts.append(_wrap_bilingual_pair(src_el, target_el, ctx))
            else:
                html_parts.append(target_el)

        elif isinstance(block, CallBlock):
            rendered = render_call_to_html(block, ctx)
            if not rendered:
                continue
            if ctx.bilingual and block.func not in OUTLINE_FUNCS and block.func != "meta-set":
                src_ctx = RenderContext(
                    lang=ctx.source_lang or ctx.lang,
                    translations={},
                    meta=ctx.meta,
                    toc_entries=ctx.toc_entries,
                    label_to_target=ctx.label_to_target,
                    css_class=ctx.css_class,
                    stylesheet=ctx.stylesheet,
                    html_ext=ctx.html_ext,
                    toc_tag=ctx.toc_tag,
                )
                src_rendered = re.sub(
                    r'\s+id="[^"]+"', "", render_call_to_html(block, src_ctx), count=1
                )
                html_parts.append(_wrap_bilingual_pair(src_rendered, rendered, ctx))
            else:
                html_parts.append(rendered)

    return "\n".join(html_parts)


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


def wrap_html_document(
    title: str,
    lang: str,
    body_html: str,
    css_class: str = "book-pdf-look",
    stylesheet: str = "styles.css",
    ctx: RenderContext | None = None,
) -> str:
    """Wraps an HTML fragment inside a complete HTML5 document."""
    body_attr = f' class="{html.escape(css_class)}"' if css_class else ""

    license_meta = ""
    if ctx is not None and ctx.watermark is not None:
        license_meta = (
            f'\n  <meta name="license-id" content="{html.escape(ctx.watermark.fingerprint, quote=True)}">'
        )

    exlibris_block = render_exlibris_html(ctx)

    bilingual_style = ""
    if ctx is not None and ctx.bilingual:
        bp = max(int(ctx.bilingual_breakpoint), 200)
        if bp != 640:
            bilingual_style = (
                "\n  <style>\n"
                f"    @media (max-width: {bp}px) {{\n"
                "      .bilingual-row { grid-template-columns: 1fr; gap: 0.4rem; }\n"
                "      .bilingual-source { border-right: none; border-left: 2px solid rgba(128, 128, 128, 0.35); padding-right: 0; padding-left: 0.75rem; font-size: 0.92em; }\n"
                "    }\n"
                "  </style>"
            )

    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{html.escape(lang)}">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        f'  <meta name="viewport" content="width=device-width, initial-scale=1">{license_meta}\n'
        f"  <title>{html.escape(title)}</title>\n"
        f'  <link rel="stylesheet" href="{html.escape(stylesheet)}">{bilingual_style}\n'
        
        "</head>\n"
        f"<body{body_attr}>\n"
        f"{exlibris_block}{body_html}\n"
        "</body>\n"
        "</html>\n"
    )
