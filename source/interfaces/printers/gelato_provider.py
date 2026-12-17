"""Gelato Print-on-Demand provider (used for local Swiss / CH fulfillment)."""

from __future__ import annotations

from typing import Any

import httpx

from source.core.config import Settings, get_settings
from source.core.fulfillment import FulfillmentOrder, ProductSpec

GELATO_ORDER_API = "https://order.gelatoapis.com/v4/orders"


class GelatoPrintProvider:
    """Submits print jobs with signed interior + cover PDF URLs to Gelato."""

    name = "gelato"

    def __init__(
        self,
        api_key: str | None = None,
        currency: str = "CHF",
        shipment_method_uid: str = "normal",
        settings: Settings | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self.api_key = api_key if api_key is not None else cfg.gelato_api_key.get_secret_value()
        self.currency = currency
        self.shipment_method_uid = shipment_method_uid

    @staticmethod
    def _split_name(full_name: str) -> tuple[str, str]:
        parts = full_name.strip().split(" ", 1)
        return (parts[0], parts[1]) if len(parts) == 2 else (parts[0], ".")

    def submit_print_job(
        self,
        order: FulfillmentOrder,
        spec: ProductSpec,
        quantity: int,
        interior_url: str,
        cover_url: str,
    ) -> str:
        if not self.api_key:
            raise RuntimeError("GELATO_API_KEY is not configured.")
        if order.shipping is None:
            raise ValueError(f"Order {order.order_id} missing shipping address.")
        if not spec.gelato_product_uid:
            raise ValueError(f"Product {spec.product_id} has no gelato_product_uid.")

        first_name, last_name = self._split_name(order.shipping.name)
        payload: dict[str, Any] = {
            "orderType": "order",
            "orderReferenceId": f"{order.order_id}-{spec.book_id}-{spec.lang}",
            "customerReferenceId": order.customer_email,
            "currency": self.currency,
            "shipmentMethodUid": self.shipment_method_uid,
            "items": [
                {
                    "itemReferenceId": f"{spec.product_id}-1",
                    "productUid": spec.gelato_product_uid,
                    "quantity": quantity,
                    "files": [
                        {"type": "default", "url": interior_url},
                        {"type": "cover", "url": cover_url},
                    ],
                }
            ],
            "shippingAddress": {
                "firstName": first_name,
                "lastName": last_name,
                "addressLine1": order.shipping.street,
                "addressLine2": order.shipping.street2,
                "city": order.shipping.city,
                "postCode": order.shipping.postal_code,
                "country": order.shipping.country_code,
                "email": order.customer_email,
                "phone": order.shipping.phone,
            },
        }

        resp = httpx.post(
            GELATO_ORDER_API,
            headers={"X-API-KEY": self.api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=20.0,
        )
        if resp.status_code == 409:
            # An order with this orderReferenceId already exists in Gelato
            return str(payload["orderReferenceId"])
        resp.raise_for_status()
        data = resp.json()
        return str(data.get("id") or data.get("orderReferenceId"))

