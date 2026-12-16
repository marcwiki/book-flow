"""E-commerce, shipping, and fulfillment domain models for Book-Flow."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib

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
        if watermark is None:
            raise ValueError(
                f"Could not create watermark from order '{self.order_id}'."
            )
        return watermark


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
        if watermark is None:
            raise ValueError(
                f"Could not create watermark from order '{self.order_id}'."
            )
        return watermark

