"""Lossless subset parser and syntax linter for Book-Flow Typst manuscripts."""

from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path
import re
from .segmentation import DEFAULT_SEGMENTATION_RULES, SegmentationRule, segment_text

from .publishing import (
    Block,
    CallBlock,
    HeadingBlock,
    LabeledBlock,
    OUTLINE_FUNCS,
    ParagraphBlock,
    RawBlock,
    TypstSubsetError,
)
from .segmentation import SegmentationRule, segment_text

IGNORED_FUNCS: frozenset[str] = frozenset({
    "v",
    "h",
    "show",
    "set",
    "pagebreak",
    "colbreak",
    "import",
    "include",
})

_LABEL_PATTERN = re.compile(r"<([a-zA-Z0-9_.:-]+)>")
_TRAILING_LABEL_PATTERN = re.compile(r"\s*<([a-zA-Z0-9_.:-]+)>\s*$")
_FUNC_PATTERN = re.compile(r"^#([a-zA-Z_][a-zA-Z0-9_-]*)")
_HEADING_PATTERN = re.compile(r"^(=+)\s+(.+)$")
_ARG_PATTERN = re.compile(r'([a-zA-Z_][a-zA-Z0-9_-]*)\s*:\s*"((?:\\.|[^"\\])*)"')
_QUOTED_STR_RE = re.compile(r'"(?:\\.|[^"\\])*"')


def _count_unquoted_brackets(line: str) -> int:
    """Returns net '[' minus ']' count outside quoted string literals."""
    unquoted = _QUOTED_STR_RE.sub("", line)
    return unquoted.count("[") - unquoted.count("]")


def parse_args(arg_str: str) -> dict[str, str]:
    """Extracts named string parameters (key: "value") from a Typst argument list."""
    return {match.group(1): match.group(2) for match in _ARG_PATTERN.finditer(arg_str)}


def _make_auto_label(content: str, seen_hashes: Counter[str], prefix: str = "blk") -> str:
    """Generates a deterministic content-addressed ID when no explicit <label> is present."""
    normalized = " ".join(content.split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]
    occ = seen_hashes[digest]
    seen_hashes[digest] += 1
    return f"{prefix}_{digest}" if occ == 0 else f"{prefix}_{digest}#{occ}"


def find_balanced(
    text: str, start: int, open_ch: str, close_ch: str
) -> tuple[str, int]:
    """Finds the substring enclosed by balanced delimiters, ignoring quoted strings."""
    if start >= len(text) or text[start] != open_ch:
        raise TypstSubsetError(f"Expected '{open_ch}' at position {start}")

    depth = 0
    in_string = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if ch == '"' and (idx == 0 or text[idx - 1] != "\\"):
            in_string = not in_string
        elif not in_string:
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return text[start + 1 : idx], idx + 1

    raise TypstSubsetError(f"Unbalanced delimiter '{open_ch}' starting at position {start}")


def _split_into_chunks(source: str) -> list[str]:
    """Splits Typst source on blank lines or trailing <labels> outside [...] blocks."""
    chunks: list[str] = []
    current: list[str] = []
    bracket_depth = 0

    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("//") and bracket_depth == 0:
            if current:
                chunks.append("\n".join(current))
                current = []
            chunks.append(line)
            continue

        bracket_depth += _count_unquoted_brackets(line)
        if not stripped and bracket_depth == 0:
            if current:
                chunks.append("\n".join(current))
                current = []
        else:
            current.append(line)
            if bracket_depth == 0 and _TRAILING_LABEL_PATTERN.search(stripped):
                chunks.append("\n".join(current))
                current = []

    if current:
        chunks.append("\n".join(current))
    return chunks


def _validate_single_top_label(stripped: str, filename: str) -> None:
    """Ensures a top-level block carries at most one trailing segment <label>."""
    top_labels: list[str] = []
    paren_depth = 0
    in_str = False
    in_code = False
    idx = 0

    while idx < len(stripped):
        ch = stripped[idx]
        if ch == "`" and not in_str:
            in_code = not in_code
        elif not in_code:
            if ch == '"' and (idx == 0 or stripped[idx - 1] != "\\"):
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    paren_depth += 1
                elif ch == ")":
                    paren_depth = max(0, paren_depth - 1)
                elif ch == "<" and paren_depth == 0:
                    match = _LABEL_PATTERN.match(stripped[idx:])
                    if match:
                        top_labels.append(match.group(1))
                        idx += match.end()
                        continue
        idx += 1

    if len(top_labels) > 1:
        raise TypstSubsetError(
            f"[{filename}] Multiple labels ({', '.join(top_labels)}) in one block:\n{stripped}"
        )


def _extract_func_parts(
    text: str, func_end: int, label: str, filename: str
) -> tuple[dict[str, str], str | None]:
    """Extracts named arguments (...) and optional content body [...] of a macro call."""
    pos = func_end
    args_raw = ""
    if pos < len(text) and text[pos] == "(":
        args_raw, pos = find_balanced(text, pos, "(", ")")

    content_body: str | None = None
    rest = text[pos:].lstrip()

    if rest.startswith("["):
        content_body, end_pos = find_balanced(rest, 0, "[", "]")
        if rest[end_pos:].strip():
            raise TypstSubsetError(
                f"[{filename}] Unexpected trailing text after content block in <{label}>"
            )
    elif rest:
        raise TypstSubsetError(
            f"[{filename}] Unsupported syntax in macro call <{label}>: {rest}"
        )

    return parse_args(args_raw), content_body


def parse_document(source: str, filename: str = "") -> list[Block]:
    """Parses a single Typst source string into an ordered list of AST blocks."""
    blocks: list[Block] = []
    seen_auto_hashes: Counter[str] = Counter()

    for chunk in _split_into_chunks(source):
        stripped = chunk.strip()

        # 1. Blank and comment-only chunks
        if not stripped or all(
            line.strip().startswith("//") for line in stripped.splitlines()
        ):
            blocks.append(RawBlock(raw=chunk))
            continue

        _validate_single_top_label(stripped, filename)

        func_match = _FUNC_PATTERN.match(stripped)
        if func_match and func_match.group(1) in IGNORED_FUNCS:
            blocks.append(RawBlock(raw=chunk))
            continue

        label_match = _TRAILING_LABEL_PATTERN.search(stripped)
        explicit_label = label_match.group(1) if label_match else None
        body_without_label = (
            stripped[: label_match.start()].rstrip() if label_match else stripped
        )

        # 2. Macro calls (labeled or unlabeled)
        if func_match:
            func_name = func_match.group(1)
            params, content_body = _extract_func_parts(
                body_without_label,
                func_match.end(),
                explicit_label or func_name,
                filename,
            )

            label = explicit_label
            if label is None:
                if func_name in OUTLINE_FUNCS:
                    label = f"_outline_{filename}_{len(blocks)}"
                elif content_body is None and not any(
                    not key.startswith("_") for key in params
                ):
                    blocks.append(RawBlock(raw=chunk))
                    continue
                else:
                    # Deterministische ID aus Funktionsname + Parametern + Body
                    fingerprint = f"{func_name}|{sorted(params.items())}|{content_body or ''}"
                    label = _make_auto_label(fingerprint, seen_auto_hashes)

            blocks.append(
                CallBlock(
                    raw=chunk,
                    func=func_name,
                    label=label,
                    params=params,
                    body=content_body,
                )
            )
            continue

        # 3. Headings (=, ==, ...)
        heading_match = _HEADING_PATTERN.match(body_without_label)
        if heading_match:
            heading_text = heading_match.group(2).strip()
            label = explicit_label or _make_auto_label(heading_text, seen_auto_hashes)
            blocks.append(
                HeadingBlock(
                    raw=chunk,
                    level=len(heading_match.group(1)),
                    label=label,
                    text=heading_text,
                )
            )
            continue

        # 4. Regular prose paragraph or list item (now valid with or without <label>)
        label = explicit_label or _make_auto_label(body_without_label, seen_auto_hashes)
        blocks.append(
            ParagraphBlock(raw=chunk, label=label, text=body_without_label)
        )

    return blocks

def parse_folder(folder: Path) -> dict[str, list[Block]]:
    """Parses all .typ files in a folder and enforces uniqueness only for explicit <labels>."""
    all_files = sorted(folder.glob("*.typ"))
    typst_files = sorted(all_files, key=lambda p: (p.name != "main.typ", p.name))

    parsed_files: dict[str, list[Block]] = {}
    seen_explicit_labels: dict[str, str] = {}

    for file_path in typst_files:
        blocks = parse_document(
            file_path.read_text(encoding="utf-8"), filename=file_path.name
        )
        for block in blocks:
            if isinstance(block, LabeledBlock) and not block.label.startswith("blk_"):
                if block.label in seen_explicit_labels:
                    raise TypstSubsetError(
                        f"Duplicate explicit label <{block.label}> in '{file_path.name}' "
                        f"(already defined in '{seen_explicit_labels[block.label]}')"
                    )
                seen_explicit_labels[block.label] = file_path.name
        parsed_files[file_path.name] = blocks

    return parsed_files

def extract_translatable_segments(
    blocks: list[Block],
    rules: list[SegmentationRule] | None = None,
) -> list[tuple[str, str]]:
    """
    Extrahiert alle übersetzbaren Satz-Segmente (segment_key, source_text) in Dokumentreihenfolge.
    Kompatibel mit `sync_book_segments` in `tm_repository.py`.
    """
    segments: list[tuple[str, str]] = []

    def _emit(base_key: str, raw_text: str) -> None:
        effective_rules = rules if rules is not None else DEFAULT_SEGMENTATION_RULES
        sents = segment_text(raw_text, effective_rules)
        sents = [s for s in sents if s]
        if len(sents) == 1:
            segments.append((base_key, sents[0]))
        else:
            for idx, sent in enumerate(sents):
                segments.append((f"{base_key}:{idx}", sent))

    for block in blocks:
        if not isinstance(block, LabeledBlock) or block.label.startswith("_"):
            continue

        if isinstance(block, (HeadingBlock, ParagraphBlock)):
            _emit(block.label, block.text)
        elif isinstance(block, CallBlock):
            for param_name, param_val in block.params.items():
                if not param_name.startswith("_"):
                    _emit(f"{block.label}.{param_name}", param_val)
            if block.body is not None:
                _emit(block.label, block.body.strip())

    return segments


def resolve_block_translations(
    blocks: list[Block],
    db_translations: dict[str, str],
    rules: list[SegmentationRule] | None = None,
) -> dict[str, str]:
    """
    Setzt satzweise übersetzte Segmente (key:0, key:1, ...) wieder zu Block-Übersetzungen
    zusammen, damit deine bestehenden Builder (gen_typst, gen_epub, etc.) unverändert laufen.
    """
    merged: dict[str, str] = dict(db_translations)

    def _reassemble(base_key: str, raw_text: str) -> None:
        if base_key in merged:
            return
        effective_rules = rules if rules is not None else DEFAULT_SEGMENTATION_RULES
        sents = segment_text(raw_text, effective_rules)
        if len(sents) <= 1:
            return
        translated_parts = [
            db_translations.get(f"{base_key}:{idx}", orig)
            for idx, orig in enumerate(sents)
        ]
        if any(f"{base_key}:{idx}" in db_translations for idx in range(len(sents))):
            merged[base_key] = " ".join(translated_parts)

    for block in blocks:
        if not isinstance(block, LabeledBlock) or block.label.startswith("_"):
            continue

        if isinstance(block, (HeadingBlock, ParagraphBlock)):
            _reassemble(block.label, block.text)
        elif isinstance(block, CallBlock):
            for param_name, param_val in block.params.items():
                if not param_name.startswith("_"):
                    _reassemble(f"{block.label}.{param_name}", param_val)
            if block.body is not None:
                _reassemble(block.label, block.body.strip())

    return merged
