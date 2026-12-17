"""Obsidian Markdown and semantic HTML block renderer with block anchors (^id) and wikilinks."""

from __future__ import annotations

import re

from .html_shared import CALL_TAG_MAP, TWO_COL_CALLS
from .publishing import (
    BilingualText,
    Block,
    CallBlock,
    HeadingBlock,
    OUTLINE_FUNCS,
    ParagraphBlock,
    RawBlock,
    RenderContext,
    TocEntry,
)
from .renderer_base import BaseBlockRenderer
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


class ObsidianRenderer(BaseBlockRenderer):
    """Renders AST blocks into Obsidian Markdown / semantic HTML with ^block-ids."""

    def _with_source_callout(self, rendered: str, pair: BilingualText) -> str:
        """Appends a collapsed original-language quote callout when bilingual mode is active."""
        if not self.ctx.bilingual or not pair.src.strip() or not pair.is_different:
            return rendered

        header_lang = f" ({self.ctx.source_lang.upper()})" if self.ctx.source_lang else ""
        src_md = inline_to_obsidian(pair.src.strip(), self.ctx)
        quoted = [f"> [!quote]- Original{header_lang}"]
        for line in src_md.splitlines():
            quoted.append(f"> {line}" if line.strip() else ">")
        return f"{rendered}\n\n" + "\n".join(quoted)

    def _format_heading(
        self,
        lvl: int,
        label: str,
        text_md: str,
        base_classes: list[str],
        *,
        include_subtitle: bool = True,
    ) -> str:
        """Formats a heading (H1-H5) with CSS classes, optional section number, and ^block-id."""
        obs_id = sanitize_obsidian_id(label)
        classes = list(base_classes)

        number = self.ctx.heading_number_for(label)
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
            heading_out = (
                f'<h{lvl} id="{obs_id}" class="{" ".join(classes)}">{inner_html}</h{lvl}>'
            )
        else:
            heading_out = f"{'#' * lvl} {inner_html}"

        if (
            include_subtitle
            and lvl == 2
            and "comment" in classes
            and "h2-comment-second-line" in self.ctx.meta
        ):
            sub = inline_to_obsidian(self.ctx.meta["h2-comment-second-line"], self.ctx)
            heading_out += f'\n<p class="h2-comment-subtitle">{sub}</p>'

        return f"{heading_out}\n\n^{obs_id}"

    def render_raw(self, block: RawBlock) -> str:
        stripped = block.raw.strip()
        if stripped.startswith("//"):
            comment_text = stripped.lstrip("/").strip()
            return f"%% {comment_text} %%"
        return ""

    def render_heading(self, block: HeadingBlock) -> str:
        lvl = min(max(block.level, 1), 6)
        pair = self.ctx.resolve_pair(block.label, block.text)
        text = inline_to_obsidian(pair.tgt, self.ctx)
        rendered = self._format_heading(lvl, block.label, text, block.css_classes)
        return self._with_source_callout(rendered, pair)

    def render_paragraph(self, block: ParagraphBlock) -> str:
        obs_id = sanitize_obsidian_id(block.label)
        pair = self.ctx.resolve_pair(block.label, block.text)
        text = inline_to_obsidian(pair.tgt, self.ctx)
        return self._with_source_callout(f"{text}\n\n^{obs_id}", pair)

    def render_call(self, block: CallBlock) -> str:
        if block.func in OBSIDIAN_IGNORED_CALLS or block.func.startswith("meta-teaser"):
            return ""

        if block.func in OUTLINE_FUNCS:
            if not self.ctx.toc_entries:
                return ""
            return render_toc_obsidian(
                resolve_outline_entries(block, self.ctx.toc_entries), self.ctx
            )

        obs_id = sanitize_obsidian_id(block.label)
        pair = self.ctx.resolve_pair(
            block.label, block.body.strip() if block.body else ""
        )
        body_md = inline_to_obsidian(pair.tgt, self.ctx) if pair.tgt else ""
        resolved_params = self.ctx.resolve_call_params(block)

        # 1. Heading macros
        if block.func in HEADING_CALLS:
            lvl = min(HEADING_CALLS[block.func], 6)
            rendered = self._format_heading(lvl, block.label, body_md, block.css_classes)
            return self._with_source_callout(rendered, pair)

        # 2. Two-column grid macros
        if block.func in TWO_COL_CALLS:
            param_key, span_cls = TWO_COL_CALLS[block.func]
            body_html = (
                inline_to_obsidian(pair.tgt, self.ctx, as_html=True)
                if pair.tgt
                else ""
            )
            left_content = (
                inline_to_obsidian(resolved_params[param_key], self.ctx, as_html=True)
                if param_key in resolved_params
                else ""
            )
            rendered = (
                f'<div class="{block.func} typst-{block.func}">'
                f'<span class="{span_cls}">{left_content}</span>'
                f'<span class="text">{body_html}</span>'
                f"</div>\n\n^{obs_id}"
            )
            return self._with_source_callout(rendered, pair)

        # 3. Mapped semantic elements from CALL_TAG_MAP
        if block.func in CALL_TAG_MAP:
            tag, css_classes = CALL_TAG_MAP[block.func]
            full_class = f"{css_classes} typst-{block.func}".strip()

            if tag.startswith("h"):
                lvl = int(tag[1])
                rendered = self._format_heading(
                    lvl,
                    block.label,
                    body_md,
                    full_class.split(),
                    include_subtitle=False,
                )
            else:
                prefix = (
                    f'<span class="call-title">{inline_to_obsidian(resolved_params["title"], self.ctx, as_html=True)}</span> '
                    if "title" in resolved_params
                    else ""
                )
                rendered = f'<{tag} class="{full_class}">{prefix}{body_md}</{tag}>\n\n^{obs_id}'

            return self._with_source_callout(rendered, pair)

        # 4. Fallback: native Obsidian callouts
        callout_type = resolved_params.get("_type", block.func)
        title_md = (
            inline_to_obsidian(resolved_params["title"], self.ctx)
            if "title" in resolved_params
            else ""
        )

        quoted_lines = [f"> [!{callout_type}] {title_md}".rstrip()]
        if body_md:
            if body_md:
                for line in body_md.splitlines():
                    quoted_lines.append(f"> {line}" if line.strip() else ">")
            quoted_lines.extend(["", f"^{obs_id}"])

            return self._with_source_callout("\n".join(quoted_lines), pair)

def render_obsidian_blocks(blocks: list[Block], ctx: RenderContext) -> str:
            """Renders a list of AST blocks (excluding frontmatter) into Obsidian Markdown."""
            return ObsidianRenderer(ctx).render_blocks(blocks, separator="\n\n")
