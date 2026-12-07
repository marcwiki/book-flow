from pathlib import Path
import re
from typing import Callable

from .models import Block, CallBlock, HeadingBlock, RawBlock, TocEntry

HEADING_CALLS: dict[str, int] = {
    "h1-serif": 1,
    "h1-serif-large": 1,
    "h1-cursive": 1,
    "h1-comment": 1,
    "h2-comment": 2,
    "h3-cursive": 3,
    "h3-caps": 3,
    "h3-comment-cursive": 3,
    "h3-comment-serif": 3,
    "h4-cursive": 4,
    "h4-comment-cursive": 4,
    "h4-comment-serif": 4,
    "h5-serif": 5,
    "h5-comment": 5,
}

_LABEL_IN_CALL = re.compile(r"<([a-zA-Z0-9_.:-]+)>")
_HEADING_PREFIX = re.compile(r"^h([1-6])-")


def detect_heading_level(block: Block) -> int | None:
  """Ermittelt die Überschriften-Ebene (1–6) eines Blocks oder gibt None zurück."""
  if isinstance(block, HeadingBlock):
    return block.level

  if isinstance(block, CallBlock) and not block.label.startswith("h1-outline"):
    if block.func in HEADING_CALLS:
      return HEADING_CALLS[block.func]
    match = _HEADING_PREFIX.match(block.label)
    if match:
      return int(match.group(1))

  return None


def _find_following_teaser(
    following_blocks: list[Block], translations: dict[str, str]
) -> str:
  """Sucht bis zur nächsten Überschrift nach einem #meta-teaser* Block."""
  for block in following_blocks:
    if detect_heading_level(block) is not None:
      break
    if isinstance(block, CallBlock) and block.func.startswith("meta-teaser"):
      if block.body:
        return translations.get(block.label, block.body.strip())
      break
  return ""


def build_book_toc(
    included_files: list[str],
    parsed_files: dict[str, list[Block]],
    get_trans: Callable[[str], dict[str, str]],
) -> list[TocEntry]:
  """Erstellt das vollständige, übersetzte Inhaltsverzeichnis über alle Buch-Dateien."""
  entries: list[TocEntry] = []
  h2_counter = 0

  for filename in included_files:
    blocks = parsed_files.get(filename, [])
    stem = Path(filename).stem
    trans = get_trans(stem)

    for idx, block in enumerate(blocks):
      if (
          isinstance(block, RawBlock)
          and block.raw.strip().startswith("#chapter-counter-reset")
      ) or (
          isinstance(block, CallBlock)
          and block.func == "chapter-counter-reset"
      ):
        h2_counter = 0
        continue

      level = detect_heading_level(block)
      if level is None:
        continue

      if isinstance(block, HeadingBlock):
        title = trans.get(block.label, block.text)
      else:
        assert isinstance(block, CallBlock)
        title = trans.get(block.label, block.body.strip()) if block.body else ""

      num_str = ""
      if level == 2 and "numbered" in block.css_classes:
        h2_counter += 1
        num_str = str(h2_counter)
        # Verhindert doppelte Nummerierung, falls Übersetzer z. B. "10. Titel" geschrieben hat
        title = re.sub(rf"^{re.escape(num_str)}\.\s*", "", title)

      teaser = _find_following_teaser(blocks[idx + 1 :], trans)

      entries.append(
          TocEntry(
              file_stem=stem,
              label=block.label,
              level=level,
              title=title,
              teaser=teaser,
              number=num_str,
          )
      )

  return entries


def resolve_outline_entries(
    call: CallBlock, all_entries: list[TocEntry]
) -> list[TocEntry]:
  """Filtert die passenden TOC-Einträge für #layout-main-toc, #layout-commentary-toc etc."""
  match = _LABEL_IN_CALL.search(call.raw)
  target_label = match.group(1) if match else None
  target_idx = (
      next(
          (i for i, e in enumerate(all_entries) if e.label == target_label),
          None,
      )
      if target_label
      else None
  )

  # 1. #layout-main-toc(before: <h1-id-8:comment>)
  if call.func == "layout-main-toc":
    return list(all_entries[:target_idx]) if target_idx is not None else list(all_entries)

  # 2. #layout-commentary-toc(<h1-id-8:comment>)
  if call.func == "layout-commentary-toc":
    if target_idx is None:
      return []
    return [e for e in all_entries[target_idx:] if e.level == 2]

  # 3. #layout-sub-toc(<h2-id-...>) oder #section-outline(<h2-id-...>)
  if call.func in ("layout-sub-toc", "section-outline"):
    if target_idx is None:
      return []
    result: list[TocEntry] = []
    for entry in all_entries[target_idx + 1 :]:
      if entry.level <= 2:
        break
      result.append(entry)
    return result

  return []
