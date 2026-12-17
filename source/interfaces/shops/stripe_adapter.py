"""Stripe Checkout webhook adapter implementing the ShopAdapter protocol."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

import httpx

from source.core.config import Settings, get_settings
from source.core.fulfillment import FulfillmentOrder, ProductSpec, ShippingAddress

STRIPE_API_BASE = "https://api.stripe.com/v1"


class StripeShopAdapter:
    """Verifies Stripe webhooks and normalizes checkout.session.completed events."""

    def __init__(
        self,
        webhook_secret: str | None = None,
        api_key: str | None = None,
        tolerance_seconds: int = 300,
        settings: Settings | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self.webhook_secret = (
            webhook_secret
            if webhook_secret is not None
            else cfg.stripe_webhook_secret.get_secret_value()
        )
        self.api_key = (
            api_key if api_key is not None else cfg.stripe_secret_key.get_secret_value()
        )
        self.tolerance_seconds = tolerance_seconds

    def verify_signature(self, raw_body: bytes, headers: dict[str, str]) -> bool:
        """Validates Stripe-Signature header (t=...,v1=...) via HMAC-SHA256."""
        sig_header = headers.get("stripe-signature") or headers.get("Stripe-Signature")
        if not sig_header or not self.webhook_secret:
            return False

        parts: dict[str, str] = {}
        for item in sig_header.split(","):
            key, _, val = item.strip().partition("=")
            if key and val:
                parts[key] = val

        timestamp_str = parts.get("t")
        v1_sig = parts.get("v1")
        if not timestamp_str or not v1_sig or not timestamp_str.isdigit():
            return False

        if abs(time.time() - int(timestamp_str)) > self.tolerance_seconds:
            return False

        signed_payload = f"{timestamp_str}.".encode("utf-8") + raw_body
        expected = hmac.new(
            self.webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, v1_sig)

    def _fetch_session_line_items(self, session_id: str) -> list[dict[str, Any]]:
        """Retrieves purchased line items from Stripe Checkout Session API."""
        if not self.api_key:
            raise RuntimeError("STRIPE_SECRET_KEY is required to fetch session line items.")

        url = f"{STRIPE_API_BASE}/checkout/sessions/{session_id}/line_items"
        resp = httpx.get(
            url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            params={"limit": 25},
            timeout=15.0,
        )
        resp.raise_for_status()
        return resp.json().get("data", [])

    def parse_order(
        self, raw_body: bytes, catalog: dict[str, ProductSpec]
    ) -> FulfillmentOrder | None:
        """Parses checkout.session.completed into a FulfillmentOrder."""
        event = json.loads(raw_body.decode("utf-8"))
        if event.get("type") != "checkout.session.completed":
            return None

        session = event["data"]["object"]
        session_id = session["id"]
        order_id = session.get("client_reference_id") or session_id

        customer_details = session.get("customer_details") or {}
        customer_email = customer_details.get("email") or session.get("customer_email") or ""
        customer_name = customer_details.get("name") or "Valued Reader"

        # Parse physical shipping address if collected by Stripe Checkout
        shipping: ShippingAddress | None = None
        ship_block = session.get("shipping_details") or customer_details
        addr = ship_block.get("address") if isinstance(ship_block, dict) else None
        if addr and addr.get("country"):
            shipping = ShippingAddress(
                name=ship_block.get("name") or customer_name,
                street=addr.get("line1") or "",
                street2=addr.get("line2") or "",
                city=addr.get("city") or "",
                state=addr.get("state") or "",
                postal_code=addr.get("postal_code") or "",
                country_code=addr["country"].upper(),
                phone=customer_details.get("phone") or "",
            )

        matched_items: list[tuple[ProductSpec, int]] = []
        for item in self._fetch_session_line_items(session_id):
            price = item.get("price") or {}
            product_id = price.get("product")
            if isinstance(product_id, dict):
                product_id = product_id.get("id")
            if product_id in catalog:
                qty = int(item.get("quantity") or 1)
                matched_items.append((catalog[product_id], qty))

        if not matched_items:
            return None

        return FulfillmentOrder(
            order_id=order_id,
            customer_name=customer_name,
            customer_email=customer_email,
            items=matched_items,
            shipping=shipping,
        )
