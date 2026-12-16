"""Backwards-compatible facade re-exporting publishing and fulfillment models."""

from __future__ import annotations

from .fulfillment import (
    DeliveryOrder,
    FulfillmentOrder,
    ProductSpec,
    ShippingAddress,
    WatermarkInfo,
)
from .publishing import (
    OUTLINE_FUNCS,
    BilingualText,
    Block,
    CallBlock,
    DocNode,
    HeadingBlock,
    LabeledBlock,
    ParagraphBlock,
    RawBlock,
    RenderContext,
    TocEntry,
    TypstSubsetError,
    strip_label,
)

__all__ = [
    "OUTLINE_FUNCS",
    "BilingualText",
    "Block",
    "CallBlock",
    "DeliveryOrder",
    "DocNode",
    "FulfillmentOrder",
    "HeadingBlock",
    "LabeledBlock",
    "ParagraphBlock",
    "ProductSpec",
    "RawBlock",
    "RenderContext",
    "ShippingAddress",
    "TocEntry",
    "TypstSubsetError",
    "WatermarkInfo",
    "strip_label",
]
