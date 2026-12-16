"""AST block definitions, document tree nodes, and rendering contexts for Book-Flow."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .fulfillment import WatermarkInfo

_LABEL_SUFFIX_RE = re.compile(r"\s*<[^>]+>\s*$")

def strip_label(text: str) -> str:
    """Removes a trailing Typst label like <title:main> and trims whitespace."""
    return _LABEL_SUFFIX_RE.sub("", text).strip()

class TypstSubsetError(Exception):
    """Raised when a Typst construct falls outside the supported Book-Flow subset."""

@dataclass(frozen=True)
class Block:
    """Base node representing a top-level chunk in a Typst source file."""

    raw: str

@dataclass(frozen=True)
class RawBlock(Block):
    """Unmodified Typst directive or comment (e.g., imports, #set, #show)."""

@dataclass(frozen=True)
class LabeledBlock(Block):
    """Base class for translatable blocks anchored by a trailing <label>."""

    label: str

    @property
    def css_classes(self) -> list[str]:
        """Extracts optional ':cl-...' style modifiers from the block label."""
        parts = self.label.split(":")
        return [part.removeprefix("cl-") for part in parts[1:] if part.startswith("cl-")]

@dataclass(frozen=True)
class HeadingBlock(LabeledBlock):
    """Section heading parsed from Typst '=' markers."""

    level: int
    text: str

@dataclass(frozen=True)
class ParagraphBlock(LabeledBlock):
    """Prose paragraph or list item block."""

    text: str

@dataclass(frozen=True)
class CallBlock(LabeledBlock):
    """Top-level macro call with optional named string arguments and bracketed body."""

    func: str
    params: dict[str, str] = field(default_factory=dict)
    body: str | None = None

@dataclass
class TocEntry:
    """Single entry in the resolved cross-chapter table of contents."""

    file_stem: str
    label: str
    level: int
    title: str
    teaser: str | None = None
    number: str = ""
    src_title: str | None = None
    src_teaser: str | None = None

OUTLINE_FUNCS: frozenset[str] = frozenset({
    "layout-main-toc",
    "layout-commentary-toc",
    "section-outline",
    "layout-sub-toc",
})

@dataclass
class DocNode:
    """Hierarchical tree node used to build linked Obsidian Knowledge Graphs (H1-H5)."""

    level: int
    title: str
    label: str
    source_filename: str = ""
    stem: str = ""
    own_blocks: list[Block] = field(default_factory=list)
    children: list[DocNode] = field(default_factory=list)

    @property
    def is_moc(self) -> bool:
        """Returns True if this node acts as a Map of Content (has children, TOC, or ':moc')."""
        if self.children or ":moc" in self.label:
            return True
        return any(
            isinstance(block, CallBlock) and block.func in OUTLINE_FUNCS
            for block in self.own_blocks
        )

@dataclass(frozen=True)
class BilingualText:
    """Resolved source and target text pair for a translatable block."""

    src: str
    tgt: str

    @property
    def is_different(self) -> bool:
        return strip_label(self.src) != strip_label(self.tgt)

@dataclass
class RenderContext:
    """Shared state passed to HTML, EPUB, and Obsidian renderers during a build."""

    lang: str
    translations: dict[str, str] = field(default_factory=dict)
    meta: dict[str, str] = field(default_factory=dict)
    toc_entries: list[TocEntry] = field(default_factory=list)
    label_to_target: dict[str, str] | None = None
    css_class: str = "book-pdf-look"
    stylesheet: str = "styles.css"
    watermark: WatermarkInfo | None = None
    html_ext: str = ".html"
    toc_tag: str = "nav"
    bilingual: bool = False
    source_lang: str = ""
    bilingual_breakpoint: int = 640

    def text_for(self, label: str, fallback: str) -> str:
        """Returns the translated string for a label, or falls back to the source text."""
        return self.translations.get(label, fallback)

    def heading_number_for(self, label: str) -> str | None:
        """Looks up the resolved section number for a heading label."""
        for entry in self.toc_entries:
            if entry.label == label and entry.number:
                return entry.number
        return None

    def resolve_pair(self, label: str, src_text: str) -> BilingualText:
        """Resolves (source, target) text pair for a label."""
        return BilingualText(src=src_text, tgt=self.translations.get(label, src_text))

    def resolve_call_params(
        self, block: CallBlock, *, use_target: bool = True
    ) -> dict[str, str]:
        """Resolves translatable named arguments on a CallBlock, preserving '_' parameters."""
        if not use_target:
            return dict(block.params)
        return {
            key: (
                val
                if key.startswith("_")
                else self.text_for(f"{block.label}.{key}", val)
            )
            for key, val in block.params.items()
        }
