"""Country-based PoD provider router with SQLite idempotency guard."""

from __future__ import annotations

from pathlib import Path

from source.services.db import sqlite_connection, sqlite_transaction
from source.core.fulfillment import FulfillmentOrder
from source.interfaces.pod_ports import PrintProvider


class OrderLedger:
    """Lightweight SQLite store preventing duplicate print jobs on webhook retries."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        with sqlite_transaction(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_orders (
                    order_id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    external_job_id TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def get_existing_job(self, order_id: str) -> str | None:
        with sqlite_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT external_job_id FROM processed_orders WHERE order_id = ?",
                (order_id,),
            ).fetchone()
            return str(row["external_job_id"]) if row else None

    def record_job(self, order_id: str, provider: str, external_job_id: str) -> None:
        with sqlite_transaction(self.db_path) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO processed_orders (order_id, provider, external_job_id) VALUES (?, ?, ?)",
                (order_id, provider, external_job_id),
            )

class HybridPrintRouter:
    """Routes Swiss orders to Gelato (local CH print) and all others to Lulu."""

    def __init__(
        self,
        providers: dict[str, PrintProvider],
        default_provider: str = "lulu",
        country_overrides: dict[str, str] | None = None,
    ) -> None:
        self.providers = providers
        self.default_provider = default_provider
        self.country_overrides = {
            k.upper(): v for k, v in (country_overrides or {"CH": "gelato"}).items()
        }

    def select_provider(self, order: FulfillmentOrder) -> PrintProvider:
        if order.shipping is None:
            raise ValueError(f"Order {order.order_id} has no shipping address for PoD.")
        country = order.shipping.country_code.upper()
        provider_key = self.country_overrides.get(country, self.default_provider)
        if provider_key not in self.providers:
            raise KeyError(f"Configured print provider '{provider_key}' is not registered.")
        return self.providers[provider_key]
