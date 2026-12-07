"""Lossless Typst source code reconstructor for translated target editions."""

from __future__ import annotations

import re

from .models import (
    Block,
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
    RawBlock,
    WatermarkInfo,
)

# Matches unescaped double quotes not preceded by a backslash
_UNESCAPED_QUOTE = re.compile(r'(?<!\\)"')


def _escape_typst_str(value: str) -> str:
    """Escapes unescaped double quotes inside Typst string literals."""
    return _UNESCAPED_QUOTE.sub(r'\"', value)


def _render_call_block(block: CallBlock, translations: dict[str, str]) -> str:
    """Reconstructs a top-level Typst macro call with translated parameters and body."""
    if block.label.startswith("_outline_"):
        return block.raw

    param_parts: list[str] = []
    for param_name, param_val in block.params.items():
        if param_name.startswith("_"):
            final_val = param_val
        else:
            final_val = translations.get(f"{block.label}.{param_name}", param_val)
        param_parts.append(f'{param_name}: "{_escape_typst_str(final_val)}"')

    args_str = f"({', '.join(param_parts)})" if param_parts else ""

    if block.body is None:
        return f"#{block.func}{args_str} <{block.label}>"

    body_text = translations.get(block.label, block.body.strip())
    if "\n" in block.body:
        return f"#{block.func}{args_str}[\n  {body_text}\n] <{block.label}>"
    return f"#{block.func}{args_str}[{body_text}] <{block.label}>"


def render_typst_file(
    filename: str,
    blocks: list[Block],
    translations: dict[str, str],
    source_lang: str,
    target_lang: str,
    watermark: WatermarkInfo | None = None,
) -> str:
    """Reconstructs a valid Typst source file from AST blocks and target translations."""
    out_chunks: list[str] = []

    watermark_line: str | None = None
    if filename == "main.typ" and watermark is not None:
        buyer = _escape_typst_str(watermark.buyer_name)
        order = _escape_typst_str(watermark.order_id)
        fp = _escape_typst_str(watermark.fingerprint)
        watermark_line = (
            f'#set-watermark(buyer: "{buyer}", order: "{order}", hash: "{fp}")'
        )

    watermark_inserted = False
    for block in blocks:
        if isinstance(block, RawBlock):
            raw_text = block.raw
            if filename == "main.typ":
                if "book-template.with" in raw_text:
                    raw_text = raw_text.replace(
                        f'lang: "{source_lang}"', f'lang: "{target_lang}"'
                    )
                # Inject the Social DRM watermark right after #import (before #show rules)
                if (
                    watermark_line
                    and not watermark_inserted
                    and "#import" not in raw_text
                    and not raw_text.strip().startswith("//")
                ):
                    out_chunks.append(watermark_line)
                    watermark_inserted = True
            out_chunks.append(raw_text)

        elif isinstance(block, HeadingBlock):
            text = translations.get(block.label, block.text)
            out_chunks.append(f"{'=' * block.level} {text} <{block.label}>")

        elif isinstance(block, ParagraphBlock):
            text = translations.get(block.label, block.text)
            out_chunks.append(f"{text} <{block.label}>")

        elif isinstance(block, CallBlock):
            out_chunks.append(_render_call_block(block, translations))

    return "\n\n".join(out_chunks) + "\n"
