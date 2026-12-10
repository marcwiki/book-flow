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
    strip_label,
)
from .toc import detect_heading_level

# Matches unescaped double quotes not preceded by a backslash
_UNESCAPED_QUOTE = re.compile(r'(?<!\\)"')

def _escape_typst_str(value: str) -> str:
    """Escapes unescaped double quotes inside Typst string literals."""
    return _UNESCAPED_QUOTE.sub(r'\"', value)

def _render_call_block_single(
    block: CallBlock, translations: dict[str, str], use_target: bool
) -> str:
    """Renders a single language version of a CallBlock without duplicate labels."""
    if block.label.startswith("_outline_"):
        return block.raw

    param_parts: list[str] = []
    for param_name, param_val in block.params.items():
        if param_name.startswith("_") or not use_target:
            final_val = param_val
        else:
            final_val = translations.get(f"{block.label}.{param_name}", param_val)
        param_parts.append(f'{param_name}: "{_escape_typst_str(final_val)}"')

    args_str = f"({', '.join(param_parts)})" if param_parts else ""
    label_suffix = f" <{block.label}>" if not use_target else ""  # Label nur 1x vergeben!

    if block.body is None:
        return f"#{block.func}{args_str}{label_suffix}"

    body_text = (
        translations.get(block.label, block.body.strip())
        if use_target
        else block.body.strip()
    )
    if "\n" in block.body:
        return f"#{block.func}{args_str}[\n  {body_text}\n]{label_suffix}"
    return f"#{block.func}{args_str}[{body_text}]{label_suffix}"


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
    bilingual: bool = False,
        stacked_funcs: set[str] | None = None,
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
                    if bilingual:
                        raw_text = raw_text.replace(
                            "book-template.with(", "book-template.with(bilingual: true, "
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
            if bilingual:
                src_text = block.text
                tgt_text = translations.get(block.label, src_text)
                if strip_label(src_text) == strip_label(tgt_text):
                    out_chunks.append(f"{'=' * block.level} {src_text} <{block.label}>")
                else:
                    # Überschrift zweisprachig (Label bleibt am deutschen Original für Verweise)
                    out_chunks.append(
                        f"{'=' * block.level} #bilingual-head[{src_text}][{tgt_text}] <{block.label}>"
                    )
            else:
                text = translations.get(block.label, block.text)
                out_chunks.append(f"{'=' * block.level} {text} <{block.label}>")

        elif isinstance(block, ParagraphBlock):
            if bilingual:
                src_text = block.text
                tgt_text = translations.get(block.label, src_text)
                if strip_label(src_text) == strip_label(tgt_text):
                    out_chunks.append(f"{src_text} <{block.label}>")
                else:
                    out_chunks.append(
                        f"#bilingual-pair[\n  {src_text}\n][\n  {tgt_text}\n] <{block.label}>"
                    )
            else:
                text = translations.get(block.label, block.text)
                out_chunks.append(f"{text} <{block.label}>")

        elif isinstance(block, CallBlock):
            if bilingual:
                if block.label.startswith("_outline_"):
                    out_chunks.append(block.raw)
                elif detect_heading_level(block) is not None and block.body is not None:
                    # Übergreifende Behandlung für ALLE Heading-Makros (h1-*, h2-*, h3-*, h4-*, h5-*)
                    src_body = block.body.strip()
                    tgt_body = translations.get(block.label, src_body)
                    if strip_label(src_body) == strip_label(tgt_body):
                        out_chunks.append(_render_call_block(block, {}))
                    else:
                        param_parts = [
                            f'{k}: "{_escape_typst_str(translations.get(f"{block.label}.{k}", v) if not k.startswith("_") else v)}"'
                            for k, v in block.params.items()
                        ]
                        args_str = f"({', '.join(param_parts)})" if param_parts else ""
                        out_chunks.append(
                            f"#{block.func}{args_str}[#bilingual-head[{src_body}][{tgt_body}]] <{block.label}>"
                        )
                elif block.func == "meta-teaser" and block.body is not None:
                    src_body = block.body.strip()
                    tgt_body = translations.get(block.label, src_body)
                    if strip_label(src_body) == strip_label(tgt_body):
                        out_chunks.append(_render_call_block(block, {}))
                    else:
                        out_chunks.append(
                            f"#meta-teaser[#bilingual-pair[{src_body}][{tgt_body}]] <{block.label}>"
                        )

                else:
                    src_call = _render_call_block_single(block, translations, use_target=False)
                    tgt_call = _render_call_block_single(block, translations, use_target=True)
                    is_stacked = (
                        block.func.startswith(("grid_", "grid-"))
                        or (stacked_funcs is not None and block.func in stacked_funcs)
                    )
                    if strip_label(src_call) == strip_label(tgt_call):
                        # Identischer Block (z. B. reines Bild ohne Text) -> nur 1x rendern
                        out_chunks.append(src_call)
                    elif is_stacked:
                        # Nur explizit konfigurierte Grid-Makros untereinander setzen
                        out_chunks.append(
                            f"{src_call}\n#bilingual-block[\n  {tgt_call}\n]"
                        )
                    else:
                        # Alle anderen Makros (Initiale, Einzüge etc.) nebeneinander
                        out_chunks.append(
                            f"#bilingual-pair[\n  {src_call}\n][\n  {tgt_call}\n]"
                        )
            else:
                out_chunks.append(_render_call_block(block, translations))

    return "\n\n".join(out_chunks) + "\n"
