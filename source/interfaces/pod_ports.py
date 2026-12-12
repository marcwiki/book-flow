"""Port interfaces and signed URL helpers for interchangeable shops and print providers."""

from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path
import time
from typing import Any, Protocol

from source.core.models import FulfillmentOrder, ProductSpec

POD_FILE_SECRET = os.getenv("POD_FILE_SECRET", os.getenv("SHOP_WEBHOOK_SECRET", "change_me"))
PUBLIC_BASE_URL = os.getenv("BOOKFLOW_PUBLIC_URL", "http://localhost:8000").rstrip("/")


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


def sign_pod_file_url(rel_path: str, ttl_seconds: int = 86400) -> str:
    """Creates a time-limited HMAC-signed HTTPS URL for Gelato/Lulu PDF ingestion."""
    expires = int(time.time()) + ttl_seconds
    msg = f"{rel_path}:{expires}".encode("utf-8")
    sig = hmac.new(POD_FILE_SECRET.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{PUBLIC_BASE_URL}/pod-files/{rel_path}?expires={expires}&sig={sig}"


def verify_pod_file_token(rel_path: str, expires: int, sig: str) -> bool:
    """Validates a signed download request from a Print-on-Demand server."""
    if time.time() > expires:
        return False
    msg = f"{rel_path}:{expires}".encode("utf-8")
    expected = hmac.new(POD_FILE_SECRET.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
