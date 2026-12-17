"""Abstract base class for AST block renderers (HTML, EPUB, Typst, Obsidian)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from .publishing import (
    Block,
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
    RawBlock,
    RenderContext,
)


class BaseBlockRenderer(ABC):
    """Template-method base renderer dispatching AST blocks to format-specific hooks."""

    def __init__(self, ctx: RenderContext) -> None:
        self.ctx = ctx

    def render_blocks(self, blocks: list[Block], separator: str = "\n") -> str:
        """Renders a sequence of AST blocks, skipping empty outputs."""
        parts: list[str] = []
        for block in blocks:
            rendered = self.render_block(block)
            if rendered:
                parts.append(rendered)
        return separator.join(parts)

    def render_block(self, block: Block) -> str:
        """Dispatches a single AST block to its typed handler."""
        if isinstance(block, RawBlock):
            return self.render_raw(block)
        if isinstance(block, HeadingBlock):
            return self.render_heading(block)
        if isinstance(block, ParagraphBlock):
            return self.render_paragraph(block)
        if isinstance(block, CallBlock):
            return self.render_call(block)
        return ""

    @abstractmethod
    def render_raw(self, block: RawBlock) -> str: ...

    @abstractmethod
    def render_heading(self, block: HeadingBlock) -> str: ...

    @abstractmethod
    def render_paragraph(self, block: ParagraphBlock) -> str: ...

    @abstractmethod
    def render_call(self, block: CallBlock) -> str: ...
