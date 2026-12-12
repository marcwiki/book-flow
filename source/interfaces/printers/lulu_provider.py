"""Lulu Print API provider (used for EU, UK, US, and worldwide book fulfillment)."""

from __future__ import annotations

import os
from typing import Any

import httpx

from source.core.models import FulfillmentOrder, ProductSpec


class LuluPrintProvider:
    """Submits print-ready interior and full-wrap cover PDFs to Lulu Print API."""

    name = "lulu"

    def __init__(
        self,
        client_key: str | None = None,
        client_secret: str | None = None,
        contact_email: str | None = None,
        sandbox: bool | None = None,
        shipping_level: str = "MAIL",
    ) -> None:
        self.client_key = client_key or os.getenv("LULU_CLIENT_KEY", "")
        self.client_secret = client_secret or os.getenv("LULU_CLIENT_SECRET", "")
        self.contact_email = contact_email or os.getenv("LULU_CONTACT_EMAIL", "orders@example.com")
        use_sandbox = (
            sandbox
            if sandbox is not None
            else os.getenv("LULU_SANDBOX", "false").lower() in ("1", "true", "yes")
        )
        self.base_url = (
            "https://lulu.com" if use_sandbox else "https://lulu.com"
        )
        self.shipping_level = shipping_level

    def _get_access_token(self) -> str:
        if not self.client_key or not self.client_secret:
            raise RuntimeError("LULU_CLIENT_KEY and LULU_CLIENT_SECRET are required.")

        token_url = f"{self.base_url}/auth/realms/glasgow/protocol/openid-connect/token"
        resp = httpx.post(
            token_url,
            auth=(self.client_key, self.client_secret),
            data={"grant_type": "client_credentials"},
            timeout=15.0,
        )
        resp.raise_for_status()
        return str(resp.json()["access_token"])

    def submit_print_job(
        self,
        order: FulfillmentOrder,
        spec: ProductSpec,
        quantity: int,
        interior_url: str,
        cover_url: str,
    ) -> str:
        if order.shipping is None:
            raise ValueError(f"Order {order.order_id} missing shipping address.")
        if not spec.lulu_pod_package_id:
            raise ValueError(f"Product {spec.product_id} has no lulu_pod_package_id.")

        token = self._get_access_token()
        payload: dict[str, Any] = {
            "contact_email": self.contact_email,
            "external_id": f"{order.order_id}-{spec.book_id}-{spec.lang}",
            "shipping_level": self.shipping_level,
            "shipping_address": {
                "name": order.shipping.name,
                "street1": order.shipping.street,
                "street2": order.shipping.street2,
                "city": order.shipping.city,
                "state_code": order.shipping.state,
                "postcode": order.shipping.postal_code,
                "country_code": order.shipping.country_code,
                "phone_number": order.shipping.phone or "+41000000000",
                "email": order.customer_email,
            },
            "line_items": [
                {
                    "external_id": f"{spec.product_id}-1",
                    "printable_normalization": {
                        "pod_package_id": spec.lulu_pod_package_id,
                        "interior": {"source_url": interior_url},
                        "cover": {"source_url": cover_url},
                    },
                    "quantity": quantity,
                    "title": f"{spec.book_id} ({spec.lang})",
                }
            ],
        }

        resp = httpx.post(
            f"{self.base_url}/print-jobs/",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
            timeout=20.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return str(data["id"])
