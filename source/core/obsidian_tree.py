"""Builds and renders the hierarchical Obsidian Knowledge Vault tree (H1-H5 MOCs & leaves)."""

from __future__ import annotations

from pathlib import Path
import re

from .gen_obsidian import (
    render_obsidian_blocks,
    sanitize_obsidian_id,
    slugify_filename,
)
from .models import (
    Block,
    CallBlock,
    DocNode,
    HeadingBlock,
    LabeledBlock,
    OUTLINE_FUNCS,
    RenderContext,
)
from .toc import detect_heading_level

_FILE_CODE_PATTERN = re.compile(r"^([a-zA-Z0-9]+_[0-9]+)")


def _extract_heading_info(
    block: Block, ctx: RenderContext
) -> tuple[int, str, str] | None:
    """Detects H1-H5 headings via toc.detect_heading_level and resolves their translated title."""
    if isinstance(block, CallBlock) and block.func in OUTLINE_FUNCS:
        return None

    level = detect_heading_level(block)
    if level is None or not (1 <= level <= 5):
        return None

    if isinstance(block, HeadingBlock):
        title = ctx.text_for(block.label, block.text)
        return level, title, block.label

    if isinstance(block, CallBlock):
        fallback = block.body.strip() if block.body else block.func
        title = ctx.text_for(block.label, fallback)
        return level, title, block.label

    return None


def _extract_typst_file_code(filename: str) -> str:
    """Extracts the sortable prefix from a Typst filename (e.g. '01_00_part_one.typ' -> '01-00')."""
    stem = Path(filename).stem
    match = _FILE_CODE_PATTERN.match(stem)
    raw_code = match.group(1) if match else stem
    return sanitize_obsidian_id(raw_code)


def _create_headingless_file_node(
    filename: str, blocks: list[Block], ctx: RenderContext
) -> DocNode:
    """Creates a top-level DocNode for files that contain no explicit H1-H5 headings."""
    clean_name = re.sub(r"^[a-zA-Z0-9]+_[0-9]+_", "", Path(filename).stem)
    fallback_title = clean_name.replace("_", " ").title() or Path(filename).stem

    for block in blocks:
        if (
            isinstance(block, CallBlock)
            and block.func in ("title-main", "h1-outline")
            and block.body
        ):
            fallback_title = ctx.text_for(block.label, block.body.strip())
            break

    return DocNode(
        level=1,
        title=fallback_title,
        label=f"file-{Path(filename).stem}",
        source_filename=filename,
        own_blocks=list(blocks),
    )


def build_book_tree(
    chapter_files: list[tuple[str, list[Block]]],
    ctx: RenderContext,
    book_prefix: str = "b1",
) -> DocNode:
    """Constructs a book-wide hierarchical tree across all included .typ files."""
    book_root = DocNode(
        level=0, title="BookRoot", label="book-root", stem=book_prefix
    )
    stack: list[DocNode] = [book_root]

    for filename, blocks in chapter_files:
        has_heading = any(_extract_heading_info(b, ctx) is not None for b in blocks)
        if not has_heading:
            node = _create_headingless_file_node(filename, blocks, ctx)
            book_root.children.append(node)
            stack = [book_root, node]
            continue

        for block in blocks:
            h_info = _extract_heading_info(block, ctx)
            if h_info is not None:
                lvl, title, label = h_info
                while len(stack) > 1 and stack[-1].level >= lvl:
                    stack.pop()

                node = DocNode(
                    level=lvl,
                    title=title,
                    label=label,
                    source_filename=filename,
                    own_blocks=[block],
                )
                stack[-1].children.append(node)
                stack.append(node)
            elif len(stack) == 1 and book_root.children:
                # Attach leading blocks before the first heading to the first top-level node
                book_root.children[0].own_blocks.append(block)
            else:
                stack[-1].own_blocks.append(block)

    def assign_stems_and_labels(
        node: DocNode, parent_prefix: str, sibling_idx: int | None = None
    ) -> None:
        if node.level == 0:
            current_prefix = parent_prefix
        else:
            own_file_code = _extract_typst_file_code(node.source_filename)
            compact_code = re.sub(r"-00$", "", own_file_code)
            own_base = f"{book_prefix}-{compact_code}"

            if (
                node.level == 1
                or parent_prefix == book_prefix
                or not parent_prefix.startswith(own_base)
            ):
                current_prefix = own_base
            else:
                typst_h2_num = (
                    ctx.heading_number_for(node.label) if node.level == 2 else None
                )
                if typst_h2_num:
                    num_clean = typst_h2_num.rstrip(".")
                    idx_str = num_clean.zfill(2) if num_clean.isdigit() else num_clean
                else:
                    idx_str = f"{sibling_idx:02d}" if sibling_idx is not None else "01"
                current_prefix = f"{parent_prefix}-{idx_str}"

            slug = slugify_filename(node.title)
            has_sub_mocs = any(child.is_moc for child in node.children)
            sort_prefix = f"{current_prefix}-00" if has_sub_mocs else current_prefix
            node.stem = sanitize_obsidian_id(f"{sort_prefix}-{slug}")

            if ctx.label_to_target is not None:
                for blk in node.own_blocks:
                    if isinstance(blk, LabeledBlock):
                        ctx.label_to_target[blk.label] = node.stem

        for idx, child in enumerate(node.children, start=1):
            assign_stems_and_labels(child, current_prefix, sibling_idx=idx)

    assign_stems_and_labels(book_root, book_prefix)
    return book_root


def _build_frontmatter(node: DocNode, ctx: RenderContext) -> str:
    """Generates YAML frontmatter metadata for a generated Obsidian note."""
    safe_title = node.title.replace('"', "'")
    role = "moc" if node.is_moc else "leaf"
    lines = [
        "---",
        f'title: "{safe_title}"',
        f"source_file: {node.source_filename}",
        f"level: {node.level}",
        f"role: {role}",
        f"lang: {ctx.lang}",
        "cssclasses:",
        f"  - {ctx.css_class}",
    ]
    if ctx.watermark is not None:
        safe_buyer = ctx.watermark.buyer_name.replace('"', "'")
        lines.extend([
            f'licensed_to: "{safe_buyer}"',
            f'license_id: "{ctx.watermark.fingerprint}"',
        ])
    lines.append("---")
    return "\n".join(lines)


def render_book_tree_to_files(
    book_root: DocNode, ctx: RenderContext
) -> dict[str, str]:
    """Renders all chapter and leaf nodes (level >= 1) into {'moc/...' | 'content/...': markdown}."""
    files: dict[str, str] = {}

    def walk(node: DocNode) -> None:
        if node.level > 0:
            subfolder = "moc" if node.is_moc else "content"
            parts: list[str] = [_build_frontmatter(node, ctx)]

            if node.own_blocks:
                body_md = render_obsidian_blocks(node.own_blocks, ctx)
                if body_md:
                    parts.append(body_md)

            if node.children:
                embeds = [f"![[{child.stem}]]" for child in node.children]
                parts.append("\n\n".join(embeds))

            files[f"{subfolder}/{node.stem}.md"] = "\n\n".join(parts).strip() + "\n"

        for child in node.children:
            walk(child)

    walk(book_root)
    return files
