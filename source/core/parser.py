"""Tree-sitter-backed AST parser and syntax linter for Book-Flow Typst manuscripts."""

from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path
import re

from tree_sitter import Node, Parser
from tree_sitter_language_pack import get_language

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
from .segmentation import DEFAULT_SEGMENTATION_RULES, SegmentationRule, segment_text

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

FORBIDDEN_SCRIPT_NODES: frozenset[str] = frozenset({
    "for",
    "while",
})

_PARSER = Parser(get_language("typst"))

_LABEL_PATTERN = re.compile(r"<([a-zA-Z0-9_.:-]+)>")
_TRAILING_LABEL_PATTERN = re.compile(r"\s*<([a-zA-Z0-9_.:-]+)>\s*$")
_INLINE_CALL_RE = re.compile(r"#([a-zA-Z_][a-zA-Z0-9_-]*)\s*\[")

def _node_text(source_bytes: bytes, node: Node) -> str:
    return source_bytes[node.start_byte : node.end_byte].decode("utf-8")

def _make_auto_label(content: str, seen_hashes: Counter[str], prefix: str = "blk") -> str:
    """Generates a deterministic content-addressed ID when no explicit <label> is present."""
    normalized = " ".join(content.split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]
    occ = seen_hashes[digest]
    seen_hashes[digest] += 1
    return f"{prefix}_{digest}" if occ == 0 else f"{prefix}_{digest}#{occ}"

def _find_error_node(node: Node) -> Node | None:
    """Finds the first syntax error node in the tree-sitter AST."""
    if node.type == "ERROR" or node.is_missing:
        return node
    for child in node.children:
        err = _find_error_node(child)
        if err is not None:
            return err
    return None

def _check_forbidden_constructs(node: Node, source_bytes: bytes, filename: str) -> None:
    """Rejects imperative scripting loops (#for, #while) that break multi-format export."""
    if node.type in FORBIDDEN_SCRIPT_NODES:
        line_no = node.start_point[0] + 1
        snippet = _node_text(source_bytes, node).splitlines()[0]
        raise TypstSubsetError(
            f"[{filename}:{line_no}] Scripting construct '{node.type}' is not supported in Book-Flow:\n{snippet}"
        )
    for child in node.children:
        _check_forbidden_constructs(child, source_bytes, filename)

def _extract_call_details(
    call_node: Node, source_bytes: bytes
) -> tuple[str, dict[str, str], str | None]:
    """
    Extracts `(func_name, params, trailing_content_body)` from a tree-sitter `call` node.
    Handles `#func[body]`, `#func(key: "val")[body]`, and positional arguments like
    `#figure(image("..."), caption: "...")`.
    """
    params: dict[str, str] = {}
    content_body: str | None = None

    # Find trailing `[...]` content argument if present
    content_nodes = [c for c in call_node.children if c.type == "content"]
    if content_nodes:
        c_node = content_nodes[-1]
        raw_c = _node_text(source_bytes, c_node)
        if raw_c.startswith("[") and raw_c.endswith("]"):
            content_body = raw_c[1:-1]

    # Walk down `item` chain to find function name and `(key: "val", pos_arg)` group
    curr: Node | None = call_node
    func_name = ""
    while curr is not None:
        if curr.type == "ident":
            func_name = _node_text(source_bytes, curr)
            break
        if curr.type == "call":
            pos_idx = 0
            for child in curr.children:
                if child.type == "group":
                    for item in child.children:
                        if item.type == "tagged":
                            field_node = item.child_by_field_name("field")
                            val_nodes = [
                                t for t in item.children if t != field_node and t.type not in (":", ",")
                            ]
                            if field_node and val_nodes:
                                key = _node_text(source_bytes, field_node)
                                val_node = val_nodes[-1]
                                val_raw = _node_text(source_bytes, val_node)
                                if val_raw.startswith('"') and val_raw.endswith('"'):
                                    params[key] = val_raw[1:-1]
                                elif (
                                    val_node.type == "content"
                                    and val_raw.startswith("[")
                                    and val_raw.endswith("]")
                                ):
                                    params[key] = val_raw[1:-1]
                        elif item.type not in ("(", ")", ",", " ", "\n") and _node_text(source_bytes, item).strip():
                            # Positional argument (e.g. `image("images/foo.png", width: 95%)`)
                            params[f"_pos{pos_idx}"] = _node_text(source_bytes, item).strip()
                            pos_idx += 1

            curr = curr.child_by_field_name("item")
        else:
            break

    return func_name, params, content_body


def _is_standalone_directive(node: Node, source_bytes: bytes) -> bool:
    """Returns True if `node` is a top-level `#import`, `#include`, `#show`, `#set`, or standalone macro call."""
    if node.type != "code":
        return False
    # Must start at column 0 (beginning of a line, not mid-sentence inline `#footnote[...]`)
    if node.start_point[1] != 0:
        return False
    inner = next((c for c in node.children if c.type not in ("#", ";")), None)
    if inner is None:
        return False
    if inner.type in IGNORED_FUNCS:
        return True
    if inner.type == "call":
        func_name, _, content_body = _extract_call_details(inner, source_bytes)
        return (
                func_name in IGNORED_FUNCS
                or func_name in OUTLINE_FUNCS
                or func_name == "meta-set"
                or content_body is not None
        )
    return False


def _split_top_level_units(root: Node, source_bytes: bytes) -> list[tuple[str, Node | None]]:
    """
    Walks the tree-sitter AST (`source_file` -> `section` -> `content`) and yields
    top-level logical chunks `(raw_text, primary_ast_node)`.
    """
    units: list[tuple[str, Node | None]] = []

    def _walk_container(container: Node) -> None:
        buf_nodes: list[Node] = []

        def _flush_buf() -> None:
            if not buf_nodes:
                return
            start = buf_nodes[0].start_byte
            end = buf_nodes[-1].end_byte
            raw = source_bytes[start:end].decode("utf-8")
            non_ws = [
                n for n in buf_nodes
                if n.type not in ("parbreak", "comment") and _node_text(source_bytes, n).strip()
            ]
            primary = non_ws[0] if len(non_ws) == 1 and non_ws[0].type == "code" else None
            units.append((raw, primary))
            buf_nodes.clear()

        children = container.children
        idx = 0
        while idx < len(children):
            child = children[idx]
            ctype = child.type

            if ctype in ("section", "content"):
                _flush_buf()
                _walk_container(child)
            elif ctype == "heading":
                _flush_buf()
                units.append((_node_text(source_bytes, child), child))
            elif ctype in ("parbreak", "comment"):
                _flush_buf()
                units.append((_node_text(source_bytes, child), None))
            elif _is_standalone_directive(child, source_bytes):
                _flush_buf()
                # Also absorb an optional trailing `<label>` on the same line (e.g. `#meta-set(...)[...] <meta:title>`)
                end_byte = child.end_byte
                if idx + 1 < len(children) and children[idx + 1].type == "label":
                    between = source_bytes[end_byte : children[idx + 1].start_byte]
                    if b"\n" not in between:
                        idx += 1
                        end_byte = children[idx].end_byte
                units.append((source_bytes[child.start_byte : end_byte].decode("utf-8"), child))
            else:
                buf_nodes.append(child)
                if ctype == "label":
                    tail_slice = source_bytes[child.end_byte : child.end_byte + 2].decode("utf-8", errors="ignore")
                    if tail_slice.startswith("\n") or tail_slice == "":
                        _flush_buf()
            idx += 1

        _flush_buf()

    _walk_container(root)
    return units

def _validate_single_top_label(stripped: str, filename: str) -> None:
    """Ensures a top-level block carries at most one trailing segment <label>."""
    top_labels: list[str] = []
    bracket_depth = 0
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
                if ch == "[":
                    bracket_depth += 1
                elif ch == "]":
                    bracket_depth = max(0, bracket_depth - 1)
                elif ch == "(":
                    paren_depth += 1
                elif ch == ")":
                    paren_depth = max(0, paren_depth - 1)
                elif ch == "<" and bracket_depth == 0 and paren_depth == 0:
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

def parse_document(source: str, filename: str = "") -> list[Block]:
    """Parses a Typst source string using tree-sitter into an ordered list of AST blocks."""
    source_bytes = source.encode("utf-8")
    tree = _PARSER.parse(source_bytes)
    root = tree.root_node

    if root.has_error:
        err_node = _find_error_node(root)
        line_no = (err_node.start_point[0] + 1) if err_node else 1
        snippet = _node_text(source_bytes, err_node) if err_node else source[:80]
        raise TypstSubsetError(
            f"[{filename}:{line_no}] Typst syntax error near:\n{snippet}"
        )

    _check_forbidden_constructs(root, source_bytes, filename)

    blocks: list[Block] = []
    seen_auto_hashes: Counter[str] = Counter()

    for raw_chunk, primary_node in _split_top_level_units(root, source_bytes):
        stripped = raw_chunk.strip()

        # 1. Blank lines and comment-only chunks
        if not stripped or all(
            line.strip().startswith("//") for line in stripped.splitlines()
        ):
            blocks.append(RawBlock(raw=raw_chunk))
            continue

        _validate_single_top_label(stripped, filename)

        label_match = _TRAILING_LABEL_PATTERN.search(stripped)
        explicit_label = label_match.group(1) if label_match else None
        body_without_label = (
            stripped[: label_match.start()].rstrip() if label_match else stripped
        )

        # 2. Standalone Code / Macro Call (`#import`, `#show`, `#include`, `#func(...)[...]`)
        if primary_node is not None and primary_node.type == "code":
            inner_code = next(
                (c for c in primary_node.children if c.type not in ("#", ";")), None
            )
            if inner_code is not None and inner_code.type in IGNORED_FUNCS:
                blocks.append(RawBlock(raw=raw_chunk))
                continue

            call_child = inner_code if (inner_code and inner_code.type == "call") else None
            if call_child is not None:
                func_name, params, content_body = _extract_call_details(call_child, source_bytes)
                if func_name in IGNORED_FUNCS:
                    blocks.append(RawBlock(raw=raw_chunk))
                    continue

                label = explicit_label
                if label is None:
                    if func_name in OUTLINE_FUNCS:
                        label = f"_outline_{filename}_{len(blocks)}"
                    elif content_body is None and not any(
                        not key.startswith("_") for key in params
                    ):
                        blocks.append(RawBlock(raw=raw_chunk))
                        continue
                    else:
                        fingerprint = f"{func_name}|{sorted(params.items())}|{content_body or ''}"
                        label = _make_auto_label(fingerprint, seen_auto_hashes)

                blocks.append(
                    CallBlock(
                        raw=raw_chunk,
                        func=func_name,
                        label=label,
                        params=params,
                        body=content_body,
                    )
                )
                continue

        # 3. Headings (`=`, `==`, ...)
        if primary_node is not None and primary_node.type == "heading":
            eq_match = re.match(r"^(=+)\s+(.+)$", body_without_label, re.DOTALL)
            level = len(eq_match.group(1)) if eq_match else 1
            heading_text = eq_match.group(2).strip() if eq_match else body_without_label.lstrip("= ").strip()
            label = explicit_label or _make_auto_label(heading_text, seen_auto_hashes)
            blocks.append(
                HeadingBlock(
                    raw=raw_chunk,
                    level=level,
                    label=label,
                    text=heading_text,
                )
            )
            continue

        # 4. Regular prose paragraph, list, quote, or inline-macro paragraph
        label = explicit_label or _make_auto_label(body_without_label, seen_auto_hashes)
        blocks.append(
            ParagraphBlock(raw=raw_chunk, label=label, text=body_without_label)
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


# --- Rekursive Extraktion verschachtelter Blöcke & Fussnoten (`#footnote[...]`, `#box[...]`) ---

def _extract_nested_inline_calls(text: str) -> list[tuple[int, int, str, str]]:
    """
    Finds balanced inline `#func[...]` calls (such as `#footnote[...]` or nested `#quote[...]`)
    and returns `(start_idx, end_idx, func_name, inner_content)`.
    """
    spans: list[tuple[int, int, str, str]] = []
    pos = 0
    while pos < len(text):
        match = _INLINE_CALL_RE.search(text, pos)
        if not match:
            break
        func_name = match.group(1)
        if func_name in IGNORED_FUNCS:
            pos = match.end()
            continue

        bracket_start = match.end() - 1
        depth = 0
        in_str = False
        end_idx = -1
        for idx in range(bracket_start, len(text)):
            ch = text[idx]
            if ch == '"' and (idx == 0 or text[idx - 1] != "\\"):
                in_str = not in_str
            elif not in_str:
                if ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        end_idx = idx + 1
                        break
        if end_idx > bracket_start:
            inner = text[bracket_start + 1 : end_idx - 1]
            spans.append((match.start(), end_idx, func_name, inner))
            pos = end_idx
        else:
            pos = match.end()
    return spans


def extract_translatable_segments(
    blocks: list[Block],
    rules: list[SegmentationRule] | None = None,
) -> list[tuple[str, str]]:
    """
    Extrahiert alle übersetzbaren Satz-Segmente `(segment_key, source_text)` inklusive
    verschachtelter Inline-Calls (z. B. `#footnote[...]`) in Dokumentreihenfolge.
    """
    effective_rules = rules if rules is not None else DEFAULT_SEGMENTATION_RULES
    segments: list[tuple[str, str]] = []

    def _emit_recursive(base_key: str, raw_text: str) -> None:
        stripped_raw = raw_text.strip()
        nested = _extract_nested_inline_calls(stripped_raw)

        # Wenn der gesamte Block aus einem einzigen #macro[...] besteht (z. B. #meta-teaser[...]),
        # direkt den Inhalt unter `base_key` extrahieren (kein `#meta-teaser[{0}]`-Wrapper!)
        if len(nested) == 1 and nested[0][0] == 0 and nested[0][1] == len(stripped_raw):
            _emit_recursive(base_key, nested[0][3].strip())
            return

        outer_text = stripped_raw
        for idx, (s_idx, e_idx, func_name, _) in reversed(list(enumerate(nested))):
            outer_text = f"{outer_text[:s_idx]}#{func_name}[{{{idx}}}]{outer_text[e_idx:]}"

        sents = [s for s in segment_text(outer_text, effective_rules) if s]
        if len(sents) == 1:
            segments.append((base_key, sents[0]))
        else:
            for idx, sent in enumerate(sents):
                segments.append((f"{base_key}:{idx}", sent))

        for idx, (_, _, func_name, inner_text) in enumerate(nested):
            _emit_recursive(f"{base_key}~{func_name}{idx}", inner_text.strip())


    for block in blocks:
        if not isinstance(block, LabeledBlock) or block.label.startswith("_"):
            continue

        if isinstance(block, (HeadingBlock, ParagraphBlock)):
            _emit_recursive(block.label, block.text)
        elif isinstance(block, CallBlock):
            for param_name, param_val in block.params.items():
                if not param_name.startswith("_"):
                    _emit_recursive(f"{block.label}.{param_name}", param_val)
            if block.body is not None:
                _emit_recursive(block.label, block.body.strip())

    return segments


def resolve_block_translations(
    blocks: list[Block],
    db_translations: dict[str, str],
    rules: list[SegmentationRule] | None = None,
) -> dict[str, str]:
    """
    Setzt satzweise und verschachtelt übersetzte Segmente wieder zu vollständigen
    Typst-Blöcken zusammen, damit alle Builder (PDF, EPUB, HTML, Obsidian) direkt laufen.
    """
    effective_rules = rules if rules is not None else DEFAULT_SEGMENTATION_RULES
    merged: dict[str, str] = dict(db_translations)

    def _reassemble_recursive(base_key: str, raw_text: str) -> str | None:
        stripped_raw = raw_text.strip()
        nested = _extract_nested_inline_calls(stripped_raw)

        # If the entire block is a single `#macro[...]` wrapper (e.g. `#meta-teaser[...]`),
        # reassemble the inner content directly under `base_key` and re-wrap it.
        if len(nested) == 1 and nested[0][0] == 0 and nested[0][1] == len(stripped_raw):
            func_name = nested[0][2]
            inner_res = _reassemble_recursive(base_key, nested[0][3].strip())
            if inner_res is not None:
                wrapped = f"#{func_name}[{inner_res}]"
                merged[base_key] = wrapped
                return wrapped
            return None

        if base_key in db_translations:
            outer_translated = db_translations[base_key]
            has_any = True
        else:
            outer_source = stripped_raw
            for idx, (s_idx, e_idx, func_name, _) in reversed(list(enumerate(nested))):
                outer_source = f"{outer_source[:s_idx]}#{func_name}[{{{idx}}}]{outer_source[e_idx:]}"

            sents = segment_text(outer_source, effective_rules)
            if len(sents) <= 1:
                outer_translated = outer_source
                has_any = False
            else:
                has_any = any(f"{base_key}:{idx}" in db_translations for idx in range(len(sents)))
                translated_parts = [
                    db_translations.get(f"{base_key}:{idx}", orig)
                    for idx, orig in enumerate(sents)
                ]
                outer_translated = " ".join(translated_parts)

        for idx, (_, _, func_name, inner_text) in enumerate(nested):
            sub_key = f"{base_key}~{func_name}{idx}"
            sub_translated = _reassemble_recursive(sub_key, inner_text.strip())
            if sub_translated is not None:
                has_any = True
                outer_translated = outer_translated.replace(
                    f"#{func_name}[{{{idx}}}]", f"#{func_name}[{sub_translated}]"
                )
            else:
                outer_translated = outer_translated.replace(
                    f"#{func_name}[{{{idx}}}]", f"#{func_name}[{inner_text}]"
                )

        if has_any:
            merged[base_key] = outer_translated
            return outer_translated
        return None


    for block in blocks:
        if not isinstance(block, LabeledBlock) or block.label.startswith("_"):
            continue

        if isinstance(block, (HeadingBlock, ParagraphBlock)):
            _reassemble_recursive(block.label, block.text)
        elif isinstance(block, CallBlock):
            for param_name, param_val in block.params.items():
                if not param_name.startswith("_"):
                    _reassemble_recursive(f"{block.label}.{param_name}", param_val)
            if block.body is not None:
                _reassemble_recursive(block.label, block.body.strip())

    return merged

