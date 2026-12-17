"""Port interfaces and signed URL helpers for interchangeable shops and print providers."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Protocol

from source.core.config import Settings, get_settings
from source.core.fulfillment import FulfillmentOrder, ProductSpec


class ShopAdapter(Protocol):
    """Contract for normalizing incoming store webhooks."""

    def verify_signature(self, raw_body: bytes, headers: dict[str, str]) -> bool: ...
    def parse_order(
        self, raw_body: bytes, catalog: dict[str, ProductSpec]
    ) -> FulfillmentOrder | None: ...


class PrintProvider(Protocol):
    """Contract for submitting print-ready PDFs to a Print-on-Demand service."""

    name: str

    def submit_print_job(
        self,
        order: FulfillmentOrder,
        spec: ProductSpec,
        quantity: int,
        interior_url: str,
        cover_url: str,
    ) -> str: ...


def sign_pod_file_url(
    rel_path: str,
    ttl_seconds: int = 86400,
    settings: Settings | None = None,
) -> str:
    """Creates a time-limited HMAC-signed HTTPS URL for Gelato/Lulu PDF ingestion."""
    cfg = settings or get_settings()
    secret = cfg.pod_file_secret.get_secret_value().encode("utf-8")
    expires = int(time.time()) + ttl_seconds
    msg = f"{rel_path}:{expires}".encode("utf-8")
    sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return f"{cfg.public_base_url}/pod-files/{rel_path}?expires={expires}&sig={sig}"


def verify_pod_file_token(
    rel_path: str,
    expires: int,
    sig: str,
    settings: Settings | None = None,
) -> bool:
    """Validates a signed download request from a Print-on-Demand server."""
    if time.time() > expires:
        return False
    cfg = settings or get_settings()
    secret = cfg.pod_file_secret.get_secret_value().encode("utf-8")
    msg = f"{rel_path}:{expires}".encode("utf-8")
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)

