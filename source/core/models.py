"""Core data structures, AST block definitions, and rendering contexts for Book-Flow."""

from __future__ import annotations

import re

from dataclasses import dataclass, field
import hashlib


# ==============================================================================
# 1. EXCEPTIONS
# ==============================================================================
class TypstSubsetError(Exception):
    """Raised when a Typst construct falls outside the supported Book-Flow subset."""


# ==============================================================================
# 2. AST BLOCKS (Parser Output)
# ==============================================================================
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


# ==============================================================================
# 3. DOCUMENT STRUCTURE & RENDERING MODELS
# ==============================================================================
@dataclass
class TocEntry:
    """Single entry in the resolved cross-chapter table of contents."""

    file_stem: str
    label: str
    level: int
    title: str
    teaser: str | None = None
    number: str = ""
    src_title: str | None = None   # for bilingual
    src_teaser: str | None = None  # for bilingual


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
class WatermarkInfo:
    """Buyer personalization metadata and forensic fingerprint for Social DRM editions."""

    buyer_name: str
    order_id: str
    fingerprint: str

    @classmethod
    def from_raw(cls, raw: str | None) -> WatermarkInfo | None:
        """Parses a 'Buyer Name|Order ID' string into a WatermarkInfo instance."""
        if not raw:
            return None
        buyer, _, order_id = raw.partition("|")
        buyer = buyer.strip() or "Unknown"
        order_id = order_id.strip() or "LOCAL-TEST"
        digest = hashlib.sha256(f"{order_id}:{buyer}".encode("utf-8")).hexdigest()
        return cls(buyer_name=buyer, order_id=order_id, fingerprint=digest[:12].upper())


@dataclass
class DeliveryOrder:
    """Incoming shop order payload used to trigger personalized bundle generation."""

    order_id: str
    customer_name: str
    customer_email: str
    book_id: str
    target_language: str

    def to_watermark(self) -> WatermarkInfo:
        """Creates a Social DRM WatermarkInfo object from the order details."""
        watermark = WatermarkInfo.from_raw(f"{self.customer_name}|{self.order_id}")
        assert watermark is not None
        return watermark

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
    toc_tag: str = "nav"  # Use "nav" for HTML5 and "div" for EPUB 3 fragments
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

@dataclass(frozen=True)
class ShippingAddress:
    """Normalized physical shipping destination."""

    name: str
    street: str
    city: str
    postal_code: str
    country_code: str  # ISO 3166-1 alpha-2, e.g. "CH", "DE", "AT"
    street2: str = ""
    state: str = ""
    phone: str = ""


@dataclass(frozen=True)
class ProductSpec:
    """Catalog mapping from an external shop product ID to Book-Flow outputs."""

    product_id: str
    book_id: str
    lang: str
    fulfillment: str = "print"  # "print" | "digital" | "both"
    lulu_pod_package_id: str = ""
    gelato_product_uid: str = ""


@dataclass(frozen=True)
class FulfillmentOrder:
    """Unified order model decoupled from any specific shop or print provider."""

    order_id: str
    customer_name: str
    customer_email: str
    items: list[tuple[ProductSpec, int]]  # (ProductSpec, quantity)
    shipping: ShippingAddress | None = None

    def to_watermark(self) -> WatermarkInfo:
        watermark = WatermarkInfo.from_raw(f"{self.customer_name}|{self.order_id}")
        assert watermark is not None
        return watermark

_LABEL_SUFFIX_RE = re.compile(r"\s*<[^>]+>\s*$")

def strip_label(text: str) -> str:
    """Removes a trailing Typst label like <title:main> and trims whitespace."""
    return _LABEL_SUFFIX_RE.sub("", text).strip()
