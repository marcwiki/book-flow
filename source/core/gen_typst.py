import re
from .models import (
    Block,
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
    RawBlock,
    WatermarkInfo,
)

# Findet unescaped Anführungszeichen (nicht von \ angeführt)
_UNESCAPED_QUOTE = re.compile(r'(?<!\\)"')


def _escape_typst_str(value: str) -> str:
  """Stellt sicher, dass doppelte Anführungszeichen in Typst-Strings escaped sind."""
  return _UNESCAPED_QUOTE.sub(r'\"', value)


def _render_call_block(b: CallBlock, translations: dict[str, str]) -> str:
  """Rendert einen einzelnen Typst-Funktionsaufruf inklusive übersetzter Parameter und Body."""
  if b.label.startswith("_outline_"):
    return b.raw

  param_parts: list[str] = []
  for p_name, p_val in b.params.items():
    if p_name.startswith("_"):
      final_val = p_val
    else:
      final_val = translations.get(f"{b.label}.{p_name}", p_val)
    param_parts.append(f'{p_name}: "{_escape_typst_str(final_val)}"')

  args_str = f"({', '.join(param_parts)})" if param_parts else ""

  if b.body is None:
    return f"#{b.func}{args_str} <{b.label}>"

  body_text = translations.get(b.label, b.body.strip())
  if "\n" in b.body:
    return f"#{b.func}{args_str}[\n  {body_text}\n] <{b.label}>"
  return f"#{b.func}{args_str}[{body_text}] <{b.label}>"


def render_typst_file(
    filename: str,
    blocks: list[Block],
    translations: dict[str, str],
    source_lang: str,
    target_lang: str,
    watermark: WatermarkInfo | None = None,
) -> str:
  """Rendert eine Liste von AST-Blöcken zurück in eine gültige Typst-Datei."""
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
  for b in blocks:
    if isinstance(b, RawBlock):
      raw_text = b.raw
      if filename == "main.typ":
        if "book-template.with" in raw_text:
          raw_text = raw_text.replace(
              f'lang: "{source_lang}"', f'lang: "{target_lang}"'
          )
        # Direkt nach dem #import-Block (oder vor #show) einfügen:
        if watermark_line and not watermark_inserted and "#import" not in raw_text and not raw_text.strip().startswith("//"):
          out_chunks.append(watermark_line)
          watermark_inserted = True
      out_chunks.append(raw_text)
      continue


    elif isinstance(b, HeadingBlock):
      text = translations.get(b.label, b.text)
      out_chunks.append(f"{'=' * b.level} {text} <{b.label}>")

    elif isinstance(b, ParagraphBlock):
      text = translations.get(b.label, b.text)
      out_chunks.append(f"{text} <{b.label}>")

    elif isinstance(b, CallBlock):
      out_chunks.append(_render_call_block(b, translations))

  return "\n\n".join(out_chunks) + "\n"
