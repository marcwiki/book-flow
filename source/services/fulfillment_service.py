"""Domain service orchestrating digital bundle builds, emails, and hybrid PoD fulfillment."""

from __future__ import annotations

from pathlib import Path
import shutil
import yaml
from dataclasses import asdict
import json

from source.services.file_lock import interprocess_lock
from source.services.job_queue import SqliteJobQueue
from source.core.build_bundle import create_delivery_bundle
from source.core.config import Settings, get_settings
from source.core.delivery import send_bundle_email
from source.core.fulfillment import DeliveryOrder, FulfillmentOrder, ProductSpec, ShippingAddress
from source.core.publishing import TypstSubsetError
from source.core.runner import run_pipeline
from source.interfaces.pod_ports import sign_pod_file_url
from source.interfaces.pod_router import HybridPrintRouter, OrderLedger
from source.interfaces.printers.gelato_provider import GelatoPrintProvider
from source.interfaces.printers.lulu_provider import LuluPrintProvider


def _grant_shop_library_access(
        self,
        *,
        buyer_email: str,
        buyer_name: str,
        book_id: str,
        target_lang: str,
        order_id: str,
) -> None:
    """Records completed digital fulfillment in the NiceGUI ShopSession library (if `.book` exists)."""
    shop = ShopSession(
        books_dir=self.settings.workspace_root / "out",
        shop_db_path=self.settings.workspace_root / "data" / "bookshop.sqlite3",
        deliverables_dir=self.settings.workspace_root / "out" / "deliverables",
    )
    try:
        shop.set_customer(email=buyer_email, name=buyer_name)
        shop.record_purchase(
            book_id=book_id,
            lang=target_lang,
            order_id=order_id,
        )
    except FileNotFoundError:
        pass

def serialize_delivery_order(order: DeliveryOrder) -> str:
    return json.dumps(asdict(order), ensure_ascii=False)


def deserialize_delivery_order(raw: str) -> DeliveryOrder:
    return DeliveryOrder(**json.loads(raw))


def serialize_fulfillment_order(order: FulfillmentOrder) -> str:
    data = {
        "order_id": order.order_id,
        "customer_name": order.customer_name,
        "customer_email": order.customer_email,
        "items": [
            {"spec": asdict(spec), "quantity": qty} for spec, qty in order.items
        ],
        "shipping": asdict(order.shipping) if order.shipping else None,
    }
    return json.dumps(data, ensure_ascii=False)


def deserialize_fulfillment_order(raw: str) -> FulfillmentOrder:
    data = json.loads(raw)
    items = [
        (ProductSpec(**entry["spec"]), int(entry["quantity"]))
        for entry in data["items"]
    ]
    shipping = (
        ShippingAddress(**data["shipping"]) if data.get("shipping") else None
    )
    return FulfillmentOrder(
        order_id=data["order_id"],
        customer_name=data["customer_name"],
        customer_email=data["customer_email"],
        items=items,
        shipping=shipping,
    )


class FulfillmentService:
    """Executes digital and print-on-demand fulfillment workflows independently of HTTP."""

    def __init__(
        self,
        settings: Settings | None = None,
        ledger: OrderLedger | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.ledger = ledger or OrderLedger(
            self.settings.workspace_root / "workspace" / "orders.db"
        )

    def register_queue_handlers(self, queue: SqliteJobQueue) -> None:
        """Binds digital and print fulfillment handlers to the given job queue."""
        queue.register_handler(
            "digital",
            lambda raw: self.process_digital_order(deserialize_delivery_order(raw)),
        )
        queue.register_handler(
            "fulfillment",
            lambda raw: self.process_fulfillment_order(deserialize_fulfillment_order(raw)),
        )

    def enqueue_digital(
        self, queue: SqliteJobQueue, order: DeliveryOrder, max_attempts: int = 5
    ) -> int:
        return queue.enqueue(
            job_type="digital",
            dedupe_key=f"digital:{order.order_id}:{order.book_id}:{order.target_language}",
            payload_json=serialize_delivery_order(order),
            max_attempts=max_attempts,
        )

    def enqueue_fulfillment(
        self, queue: SqliteJobQueue, order: FulfillmentOrder, max_attempts: int = 5
    ) -> int:
        return queue.enqueue(
            job_type="fulfillment",
            dedupe_key=f"fulfillment:{order.order_id}",
            payload_json=serialize_fulfillment_order(order),
            max_attempts=max_attempts,
        )


    # Helper-Methode in FulfillmentService ergänzen:
    def _book_lock_path(self, book_id: str) -> Path:
        return self.settings.workspace_root / "workspace" / "locks" / f"{book_id}.lock"

    def load_catalog_and_router(
        self,
    ) -> tuple[dict[str, ProductSpec], HybridPrintRouter]:
        """Loads shop_catalog.yaml and configures the country-based PoD router."""
        providers = {
            "gelato": GelatoPrintProvider(settings=self.settings),
            "lulu": LuluPrintProvider(settings=self.settings),
        }
        catalog_path = self.settings.resolved_catalog_path
        if not catalog_path.is_file():
            return {}, HybridPrintRouter(providers=providers)

        raw = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
        routing_cfg = raw.get("routing", {})
        default_prov = routing_cfg.get("default_provider", "lulu")
        overrides = routing_cfg.get("country_overrides", {"CH": "gelato"})

        catalog: dict[str, ProductSpec] = {}
        for prod_id, entry in (raw.get("products") or {}).items():
            catalog[prod_id] = ProductSpec(
                product_id=str(prod_id),
                book_id=str(entry["book_id"]),
                lang=str(entry["lang"]),
                fulfillment=str(entry.get("fulfillment", "print")),
                lulu_pod_package_id=str(entry.get("lulu_pod_package_id", "")),
                gelato_product_uid=str(entry.get("gelato_product_uid", "")),
            )

        router = HybridPrintRouter(
            providers=providers,
            default_provider=default_prov,
            country_overrides=overrides,
        )
        return catalog, router

    def stage_pod_pdfs(
        self,
        order_id: str,
        spec: ProductSpec,
        artifacts_dir: Path,
    ) -> tuple[str, str]:
        """Copies generated PoD interior + cover PDFs to staging and returns signed URLs."""
        is_bilingual = "-" in spec.lang
        target_lang = spec.lang.split("-")[-1] if is_bilingual else spec.lang
        prefix = (
            f"{spec.book_id}_{spec.lang}_pod"
            if is_bilingual
            else f"{spec.book_id}_{target_lang}_pod"
        )

        interior_src = artifacts_dir / f"{prefix}.pdf"
        cover_src = artifacts_dir / f"{prefix}_cover.pdf"
        if not interior_src.is_file() or not cover_src.is_file():
            raise FileNotFoundError(
                f"PoD PDFs missing in '{artifacts_dir}': expected '{interior_src.name}' and '{cover_src.name}'"
            )

        order_stage_dir = self.settings.pod_staging_dir / order_id
        order_stage_dir.mkdir(parents=True, exist_ok=True)

        shutil.copy2(interior_src, order_stage_dir / interior_src.name)
        shutil.copy2(cover_src, order_stage_dir / cover_src.name)

        interior_url = sign_pod_file_url(
            f"{order_id}/{interior_src.name}", settings=self.settings
        )
        cover_url = sign_pod_file_url(
            f"{order_id}/{cover_src.name}", settings=self.settings
        )
        return interior_url, cover_url

    def process_digital_order(self, order: DeliveryOrder) -> Path:
        """Builds personalized formats, packages ZIP bundle, and emails the customer."""
        cfg = self.settings.workspace_root / "books" / order.book_id / "config.yaml"
        artifacts_dir = self.settings.workspace_root / "out" / order.book_id
        bundles_dir = self.settings.workspace_root / "workspace" / "bundles"
        bundles_dir.mkdir(parents=True, exist_ok=True)

        if not cfg.is_file():
            raise FileNotFoundError(f"Book configuration not found: {cfg}")

        watermark = order.to_watermark()
        with interprocess_lock(self._book_lock_path(order.book_id)):  # bzw. spec.book_id
            run_pipeline(cfg, mode="build", watermark=watermark)
            bundle_path = create_delivery_bundle(
                order=order,
                artifacts_dir=artifacts_dir,
                bundle_output_dir=bundles_dir,
            )

        send_bundle_email(order, bundle_path, settings=self.settings)
        db_path = self.settings.workspace_root / "data" / "bookflow.db"
        send_bundle_email(order, bundle_path, settings=self.settings)
        self._grant_shop_library_access(
            buyer_email=order.customer_email,
            buyer_name=order.customer_name,
            book_id=order.book_id,
            target_lang=order.target_language,
            order_id=order.order_id,
        )
        return bundle_path

    def process_fulfillment_order(
        self,
        order: FulfillmentOrder,
        router: HybridPrintRouter | None = None,
    ) -> None:
        """Executes print (Gelato/Lulu) and/or digital bundle delivery for all order items."""
        if router is None:
            _, router = self.load_catalog_and_router()

        watermark = order.to_watermark()
        bundles_dir = self.settings.workspace_root / "workspace" / "bundles"
        bundles_dir.mkdir(parents=True, exist_ok=True)

        for idx, (spec, qty) in enumerate(order.items, start=1):
            item_key = f"{order.order_id}:{idx}:{spec.product_id}"
            existing = self.ledger.get_existing_job(item_key)
            if existing:
                print(f"[IDEMPOTENT-SKIP] {item_key} already fulfilled ({existing}).")
                continue

            cfg = self.settings.workspace_root / "books" / spec.book_id / "config.yaml"
            artifacts_dir = self.settings.workspace_root / "out" / spec.book_id
            if not cfg.is_file():
                raise FileNotFoundError(f"Book configuration not found: {cfg}")

            # --- PHASE 1: Im Lock (nur Dateien bauen & kopieren) ---
            with interprocess_lock(self._book_lock_path(spec.book_id)):
                run_pipeline(cfg, mode="build", watermark=watermark)

                bundle_path = None
                digital_order = None
                if spec.fulfillment in ("digital", "both"):
                    digital_order = DeliveryOrder(
                        order_id=order.order_id,
                        customer_name=order.customer_name,
                        customer_email=order.customer_email,
                        book_id=spec.book_id,
                        target_language=spec.lang,
                    )
                    bundle_path = create_delivery_bundle(
                        order=digital_order,
                        artifacts_dir=artifacts_dir,
                        bundle_output_dir=bundles_dir,
                    )

                interior_url = ""
                cover_url = ""
                if spec.fulfillment in ("print", "both"):
                    interior_url, cover_url = self.stage_pod_pdfs(
                        order.order_id, spec, artifacts_dir
                    )

            # --- PHASE 2: Ohne Lock (Netzwerk-Calls & Datenbank) ---
            if bundle_path and digital_order:
                send_bundle_email(digital_order, bundle_path, settings=self.settings)
                item_order_id = (
                    order.order_id
                    if len(order.items) == 1
                    else f"{order.order_id}-{idx}"
                )
                self._grant_shop_library_access(
                    buyer_email=order.customer_email,
                    buyer_name=order.customer_name,
                    book_id=spec.book_id,
                    target_lang=spec.lang,
                    order_id=item_order_id,
                )

            if spec.fulfillment in ("print", "both"):
                provider = router.select_provider(order)
                job_id = provider.submit_print_job(
                    order=order,
                    spec=spec,
                    quantity=qty,
                    interior_url=interior_url,
                    cover_url=cover_url,
                )
                self.ledger.record_job(item_key, provider.name, job_id)
                print(
                    f"[POD-SUCCESS] Order {order.order_id} -> {provider.name} "
                    f"(job={job_id}, country={order.shipping.country_code if order.shipping else '?'})"
                )
            else:
                self.ledger.record_job(item_key, "digital-email", "sent")

