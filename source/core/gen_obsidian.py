"""Obsidian Markdown and semantic HTML block renderer with block anchors (^id) and wikilinks."""

from __future__ import annotations

import re

from .gen_html import CALL_TAG_MAP, TWO_COL_CALLS
from .models import (
    Block,
    CallBlock,
    HeadingBlock,
    OUTLINE_FUNCS,
    ParagraphBlock,
    RawBlock,
    RenderContext,
    TocEntry,
)
from .toc import HEADING_CALLS, resolve_outline_entries

OBSIDIAN_IGNORED_CALLS: frozenset[str] = frozenset({
    "layout-cover",
    "chapter-counter-reset",
    "meta-set",
})

UMLAUT_MAP = str.maketrans({
    "ä": "ae",
    "ö": "oe",
    "ü": "ue",
    "Ä": "Ae",
    "Ö": "Oe",
    "Ü": "Ue",
    "ß": "ss",
})

_INTERNAL_LINK_RE = re.compile(r"#link\(<([a-zA-Z0-9_.:-]+)>\)\[([^\]]+)\]")
_EXTERNAL_LINK_RE = re.compile(r'#link\("([^"]+)"\)\[([^\]]+)\]')
_LINEBREAK_RE = re.compile(r"\\\s+")
_BOLD_RE = re.compile(r"\*([^*]+)\*")


def sanitize_obsidian_id(label: str) -> str:
    """Converts Typst labels and filenames into clean ASCII Obsidian block IDs."""
    expanded = label.translate(UMLAUT_MAP)
    clean = re.sub(r"[^a-zA-Z0-9-]+", "-", expanded)
    return re.sub(r"-+", "-", clean).strip("-")


def slugify_filename(text: str, max_len: int = 45) -> str:
    """Generates a clean lowercase note slug with expanded German umlauts."""
    clean = re.sub(r"[*_`<>#\[\]()]", "", text)
    clean = clean.translate(UMLAUT_MAP)
    clean = re.sub(r"[^a-zA-Z0-9-]+", "-", clean).strip("-").lower()
    return clean[:max_len].rstrip("-") or "section"


def _resolve_wikilink(
    raw_label: str, link_text: str, ctx: RenderContext, as_html: bool = False
) -> str:
    """Builds an Obsidian wikilink or an internal Obsidian HTML <a> tag."""
    obs_id = sanitize_obsidian_id(raw_label)
    clean_link_text = re.sub(r"\s+", " ", link_text).strip()

    if ctx.label_to_target and raw_label in ctx.label_to_target:
        target_stem = sanitize_obsidian_id(ctx.label_to_target[raw_label])
        target = f"{target_stem}#^{obs_id}"
    else:
        target = f"#^{obs_id}"

    if as_html:
        return (
            f'<a data-href="{target}" href="{target}"'
            f' class="internal-link">{clean_link_text}</a>'
        )
    return f"[[{target}|{clean_link_text}]]"


def inline_to_obsidian(
    text: str, ctx: RenderContext, as_html: bool = False
) -> str:
    """Converts Typst inline markup into Obsidian Markdown or HTML."""
    out = _INTERNAL_LINK_RE.sub(
        lambda m: _resolve_wikilink(m.group(1), m.group(2), ctx, as_html=as_html),
        text,
    )
    if as_html:
        out = _EXTERNAL_LINK_RE.sub(
            r'<a href="\1" target="_blank" rel="noopener">\2</a>', out
        )
        out = _LINEBREAK_RE.sub("<br>", out)
        out = _BOLD_RE.sub(r"<strong>\1</strong>", out)
    else:
        out = _EXTERNAL_LINK_RE.sub(r"[\2](\1)", out)
        out = _LINEBREAK_RE.sub("  \n", out)
        out = _BOLD_RE.sub(r"**\1**", out)
    return out


def render_toc_obsidian(entries: list[TocEntry], ctx: RenderContext) -> str:
    """Renders outline entries as a nested Obsidian wikilink list."""
    if not entries:
        return ""

    min_level = min(e.level for e in entries)
    lines: list[str] = []
    for entry in entries:
        indent = "  " * max(0, entry.level - min_level)
        num_prefix = f"{entry.number.rstrip('.')}. " if entry.number else ""
        title_md = inline_to_obsidian(entry.title, ctx)
        wikilink = _resolve_wikilink(entry.label, f"{num_prefix}{title_md}", ctx)
        lines.append(f"{indent}- {wikilink}")
        if entry.teaser:
            lines.append(f"{indent}  > {inline_to_obsidian(entry.teaser, ctx)}")
    return "\n".join(lines)


def _format_heading_obsidian(
    lvl: int,
    label: str,
    text_md: str,
    base_classes: list[str],
    ctx: RenderContext,
) -> str:
    """Formats a heading (H1-H5) with CSS classes, optional section number, and ^block-id."""
    obs_id = sanitize_obsidian_id(label)
    classes = list(base_classes)

    number = ctx.heading_number_for(label)
    if number:
        if "numbered" not in classes:
            classes.append("numbered")
        num_clean = number.rstrip(".")
        inner_html = (
            f'<span class="number">{num_clean}.</span>'
            f'<span class="text">{text_md}</span>'
        )
    else:
        inner_html = text_md

    if classes:
        class_str = " ".join(classes)
        heading_out = (
            f'<h{lvl} id="{obs_id}" class="{class_str}">{inner_html}</h{lvl}>'
        )
    else:
        heading_out = f"{'#' * lvl} {inner_html}"

    if (
        lvl == 2
        and "comment" in classes
        and "h2-comment-second-line" in ctx.meta
    ):
        sub = inline_to_obsidian(ctx.meta["h2-comment-second-line"], ctx)
        heading_out += f'\n<p class="h2-comment-subtitle">{sub}</p>'

    return f"{heading_out}\n\n^{obs_id}"


def render_call_to_obsidian(block: CallBlock, ctx: RenderContext) -> str:
    """Converts a Typst library macro call into semantic HTML or Obsidian callouts."""
    if block.func in OBSIDIAN_IGNORED_CALLS or block.func.startswith("meta-teaser"):
        return ""

    if block.func in OUTLINE_FUNCS:
        if not ctx.toc_entries:
            return ""
        return render_toc_obsidian(
            resolve_outline_entries(block, ctx.toc_entries), ctx
        )

    obs_id = sanitize_obsidian_id(block.label)
    body_raw = ctx.text_for(block.label, block.body.strip()) if block.body else ""
    body_md = inline_to_obsidian(body_raw, ctx) if body_raw else ""
    resolved_params = ctx.resolve_call_params(block)

    # 1. Heading macros (including resolved section numbers and CSS classes)
    if block.func in HEADING_CALLS:
        lvl = min(HEADING_CALLS[block.func], 6)
        return _format_heading_obsidian(lvl, block.label, body_md, block.css_classes, ctx)

    # 2. Two-column grid macros (summary-box & two-column-row)
    if block.func in TWO_COL_CALLS:
        param_key, span_cls = TWO_COL_CALLS[block.func]
        body_html = inline_to_obsidian(body_raw, ctx, as_html=True) if body_raw else ""
        left_content = (
            inline_to_obsidian(resolved_params[param_key], ctx, as_html=True)
            if param_key in resolved_params
            else ""
        )
        return (
            f'<div class="{block.func} typst-{block.func}">'
            f'<span class="{span_cls}">{left_content}</span>'
            f'<span class="text">{body_html}</span>'
            f"</div>\n\n^{obs_id}"
        )

    # 3. Mapped semantic elements from CALL_TAG_MAP
    if block.func in CALL_TAG_MAP:
        tag, css_classes = CALL_TAG_MAP[block.func]
        full_class = f"{css_classes} typst-{block.func}".strip()

        if tag.startswith("h"):
            number = ctx.heading_number_for(block.label)
            if number:
                num_clean = number.rstrip(".")
                inner = (
                    f'<span class="number">{num_clean}.</span>'
                    f'<span class="text">{body_md}</span>'
                )
            else:
                inner = body_md
        else:
            prefix = (
                f'<span class="call-title">{inline_to_obsidian(resolved_params["title"], ctx, as_html=True)}</span> '
                if "title" in resolved_params
                else ""
            )
            inner = f"{prefix}{body_md}"

        return f'<{tag} class="{full_class}">{inner}</{tag}>\n\n^{obs_id}'

    # 4. Fallback: render unknown macro calls as native Obsidian callouts
    callout_type = resolved_params.get("_type", block.func)
    title_md = (
        inline_to_obsidian(resolved_params["title"], ctx)
        if "title" in resolved_params
        else ""
    )

    quoted_lines = [f"> [!{callout_type}] {title_md}".rstrip()]
    if body_md:
        for line in body_md.splitlines():
            quoted_lines.append(f"> {line}" if line.strip() else ">")
    quoted_lines.extend(["", f"^{obs_id}"])

    return "\n".join(quoted_lines)

def _format_obsidian_source_callout(
    source_text: str, target_text: str, ctx: RenderContext
) -> str:
    """Formats a collapsed Obsidian callout containing the original source segment."""
    if not ctx.bilingual or not source_text or source_text.strip() == target_text.strip():
        return ""
    header_lang = f" ({ctx.source_lang.upper()})" if ctx.source_lang else ""
    src_md = inline_to_obsidian(source_text.strip(), ctx)
    quoted = [f"> [!quote]- Original{header_lang}"]
    for line in src_md.splitlines():
        quoted.append(f"> {line}" if line.strip() else ">")
    return "\n".join(quoted)


def render_obsidian_blocks(blocks: list[Block], ctx: RenderContext) -> str:
    """Renders a list of AST blocks (excluding frontmatter) into Obsidian Markdown."""
    md_parts: list[str] = []

    for block in blocks:
        if isinstance(block, RawBlock):
            stripped = block.raw.strip()
            if stripped.startswith("//"):
                comment_text = stripped.lstrip("/").strip()
                md_parts.append(f"%% {comment_text} %%")
            continue

        if isinstance(block, HeadingBlock):
            lvl = min(max(block.level, 1), 6)
            target_raw = ctx.text_for(block.label, block.text)
            text = inline_to_obsidian(target_raw, ctx)
            md_parts.append(
                _format_heading_obsidian(lvl, block.label, text, block.css_classes, ctx)
            )
            callout = _format_obsidian_source_callout(block.text, target_raw, ctx)
            if callout:
                md_parts.append(callout)

        elif isinstance(block, ParagraphBlock):
            obs_id = sanitize_obsidian_id(block.label)
            target_raw = ctx.text_for(block.label, block.text)
            text = inline_to_obsidian(target_raw, ctx)
            md_parts.append(f"{text}\n\n^{obs_id}")
            callout = _format_obsidian_source_callout(block.text, target_raw, ctx)
            if callout:
                md_parts.append(callout)

        elif isinstance(block, CallBlock):
            rendered = render_call_to_obsidian(block, ctx)
            if rendered:
                md_parts.append(rendered)
                if block.body and block.func not in OUTLINE_FUNCS:
                    target_raw = ctx.text_for(block.label, block.body.strip())
                    callout = _format_obsidian_source_callout(
                        block.body.strip(), target_raw, ctx
                    )
                    if callout:
                        md_parts.append(callout)

    return "\n\n".join(md_parts)

