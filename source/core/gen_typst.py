"""Lossless Typst source code reconstructor for translated target editions."""

from __future__ import annotations

import re

from .publishing import (
    Block,
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
    RawBlock,
    RenderContext,
    strip_label,
)
from .fulfillment import WatermarkInfo
from .renderer_base import BaseBlockRenderer
from .toc import detect_heading_level

_UNESCAPED_QUOTE = re.compile(r'(?<!\\)"')


def _escape_typst_str(value: str) -> str:
    """Escapes unescaped double quotes inside Typst string literals."""
    return _UNESCAPED_QUOTE.sub(r'\"', value)


class TypstRenderer(BaseBlockRenderer):
    """Reconstructs valid Typst source files from AST blocks and RenderContext."""

    def __init__(
        self, ctx: RenderContext, filename: str = "", *, pod: bool = False
    ) -> None:
        super().__init__(ctx)
        self.filename = filename
        self.pod = pod
        self._prologue_inserted = False
        self._prologue_lines: list[str] = []

        if filename == "main.typ":
            if ctx.watermark is not None:
                buyer = _escape_typst_str(ctx.watermark.buyer_name)
                order = _escape_typst_str(ctx.watermark.order_id)
                fp = _escape_typst_str(ctx.watermark.fingerprint)
                self._prologue_lines.append(
                    f'#set-watermark(buyer: "{buyer}", order: "{order}", hash: "{fp}")'
                )
            if pod:
                self._prologue_lines.append("#set-pod()")


    def _format_args(self, block: CallBlock, *, use_target: bool = True) -> str:
        """Formats positional (_pos0, _pos1) and named parameters for a CallBlock."""
        params = self.ctx.resolve_call_params(block, use_target=use_target)
        pos_parts = [
            v for k, v in sorted(params.items()) if k.startswith("_pos")
        ]
        named_parts = [
            f'{k}: "{_escape_typst_str(v)}"'
            for k, v in params.items()
            if not k.startswith("_pos")
        ]
        all_parts = pos_parts + named_parts
        return f"({', '.join(all_parts)})" if all_parts else ""

    def _format_call(
        self,
        block: CallBlock,
        *,
        use_target: bool = True,
        include_label: bool = True,
    ) -> str:
        """Formats a single CallBlock in source or target language."""
        if block.label.startswith("_"):
            return block.raw

        args_str = self._format_args(block, use_target=use_target)
        label_str = f" <{block.label}>" if include_label else ""

        if block.body is None:
            return f"#{block.func}{args_str}{label_str}"

        pair = self.ctx.resolve_pair(block.label, block.body.strip())
        body = pair.tgt if use_target else pair.src
        if "\n" in block.body:
            return f"#{block.func}{args_str}[\n  {body}\n]{label_str}"
        return f"#{block.func}{args_str}[{body}]{label_str}"


    def render_raw(self, block: RawBlock) -> str:
        raw_text = block.raw
        if self.filename != "main.typ":
            return raw_text

        if "book-template.with" in raw_text:
            if self.ctx.source_lang:
                raw_text = raw_text.replace(
                    f'lang: "{self.ctx.source_lang}"', f'lang: "{self.ctx.lang}"'
                )
            if self.ctx.bilingual:
                raw_text = raw_text.replace(
                    "book-template.with(", "book-template.with(bilingual: true, "
                )
            if self.pod:
                raw_text = raw_text.replace(
                    "book-template.with(", "book-template.with(pod: true, "
                )

        if (
                self._prologue_lines
                and not self._prologue_inserted
                and "#import" not in raw_text
                and not raw_text.strip().startswith("//")
        ):
            self._prologue_inserted = True
            prologue = "\n".join(self._prologue_lines)
            return f"{prologue}\n\n{raw_text}"

        return raw_text

    def render_heading(self, block: HeadingBlock) -> str:
        pair = self.ctx.resolve_pair(block.label, block.text)
        prefix = "=" * block.level
        if self.ctx.bilingual and pair.is_different:
            return f"{prefix} #bilingual-head[{pair.src}][{pair.tgt}] <{block.label}>"
        text = pair.src if self.ctx.bilingual else pair.tgt
        return f"{prefix} {text} <{block.label}>"

    def render_paragraph(self, block: ParagraphBlock) -> str:
        pair = self.ctx.resolve_pair(block.label, block.text)
        if self.ctx.bilingual and pair.is_different:
            return f"#bilingual-pair[\n  {pair.src}\n][\n  {pair.tgt}\n] <{block.label}>"
        text = pair.src if self.ctx.bilingual else pair.tgt
        return f"{text} <{block.label}>"

    def render_call(self, block: CallBlock) -> str:
        if not self.ctx.bilingual:
            return self._format_call(block, use_target=True, include_label=True)

        if block.label.startswith("_"):
            return block.raw

        if detect_heading_level(block) is not None and block.body is not None:
            pair = self.ctx.resolve_pair(block.label, block.body.strip())
            if not pair.is_different:
                return self._format_call(block, use_target=False, include_label=True)
            args_str = self._format_args(block, use_target=True)
            return f"#{block.func}{args_str}[#bilingual-head[{pair.src}][{pair.tgt}]] <{block.label}>"

        if block.func == "meta-teaser" and block.body is not None:
            pair = self.ctx.resolve_pair(block.label, block.body.strip())
            if not pair.is_different:
                return self._format_call(block, use_target=False, include_label=True)
            return f"#meta-teaser[#bilingual-pair[{pair.src}][{pair.tgt}]] <{block.label}>"

        src_call = self._format_call(block, use_target=False, include_label=True)
        tgt_call = self._format_call(block, use_target=True, include_label=False)

        if strip_label(src_call) == strip_label(tgt_call):
            return src_call
        if block.func.startswith(("grid_", "grid-")):
            return f"{src_call}\n#bilingual-block[\n  {tgt_call}\n]"
        return f"#bilingual-pair[\n  {src_call}\n][\n  {tgt_call}\n]"


def render_typst_file(
    filename: str,
    blocks: list[Block],
    translations: dict[str, str],
    source_lang: str,
    target_lang: str,
    watermark: WatermarkInfo | None = None,
    bilingual: bool = False,
    pod: bool = False,
) -> str:
    """Reconstructs a valid Typst source file from AST blocks and target translations."""
    ctx = RenderContext(
        lang=target_lang,
        translations=translations,
        watermark=watermark,
        bilingual=bilingual,
        source_lang=source_lang,
    )
    return TypstRenderer(ctx, filename=filename, pod=pod).render_blocks(blocks, separator="\n\n") + "\n"
