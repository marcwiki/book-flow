"""FastAPI shop order webhook server with HMAC verification, digital bundles, and hybrid PoD."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
import shutil
import threading
import yaml

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from source.core.config import Settings, get_settings
from source.core.build_bundle import create_delivery_bundle
from source.core.delivery import send_bundle_email
from source.core.models import (
    DeliveryOrder,
    FulfillmentOrder,
    ProductSpec,
    TypstSubsetError,
)
from source.interfaces.pod_router import HybridPrintRouter, OrderLedger
from source.core.runner import run_pipeline
from source.interfaces.pod_ports import sign_pod_file_url, verify_pod_file_token
from source.interfaces.printers.gelato_provider import GelatoPrintProvider
from source.interfaces.printers.lulu_provider import LuluPrintProvider
from source.interfaces.shops.stripe_adapter import StripeShopAdapter

app = FastAPI(title="Book-Flow Publishing & Hybrid PoD Webhook")

BUILD_LOCK = threading.Lock()
STRIPE_ADAPTER = StripeShopAdapter()

def get_order_ledger(settings: Settings | None = None) -> OrderLedger:
    cfg = settings or get_settings()
    return OrderLedger(cfg.workspace_root / "workspace" / "orders.db")

# ==============================================================================
# 1. CATALOG & HYBRID ROUTER LOADER
# ==============================================================================
def load_catalog_and_router(
    settings: Settings | None = None,
) -> tuple[dict[str, ProductSpec], HybridPrintRouter]:
    cfg = settings or get_settings()
    catalog_path = cfg.resolved_catalog_path
    if not catalog_path.is_file():
        return {}, HybridPrintRouter(
            providers={
                "gelato": GelatoPrintProvider(),
                "lulu": LuluPrintProvider(),
            }
        )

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
        providers={
            "gelato": GelatoPrintProvider(),
            "lulu": LuluPrintProvider(),
        },
        default_provider=default_prov,
        country_overrides=overrides,
    )
    return catalog, router


# ==============================================================================
# 2. LEGACY / GENERIC DIGITAL WEBHOOK (/webhooks/shop-order)
# ==============================================================================
class ShopOrderPayload(BaseModel):
    """JSON payload received from a generic digital store checkout webhook."""

    order_id: str
    customer_name: str
    customer_email: str
    book_id: str
    target_language: str

    def to_domain(self) -> DeliveryOrder:
        return DeliveryOrder(**self.model_dump())


def verify_signature(
    payload_body: bytes,
    signature_header: str | None,
    settings: Settings | None = None,
) -> bool:
    if not signature_header:
        return False
    cfg = settings or get_settings()
    secret = cfg.shop_webhook_secret.get_secret_value().encode("utf-8")
    expected_sig = hmac.new(secret, payload_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_sig, signature_header)



def process_order_pipeline(order: DeliveryOrder) -> None:
    """Background worker for generic digital-only orders."""
    app_settings = get_settings()
    cfg = app_settings.workspace_root / "books" / order.book_id / "config.yaml"
    artifacts_dir = app_settings.workspace_root / "out" / order.book_id
    bundles_dir = app_settings.workspace_root / "workspace" / "bundles"
    bundles_dir.mkdir(parents=True, exist_ok=True)

    try:
        if not cfg.is_file():
            raise FileNotFoundError(f"Book configuration not found: {cfg}")

        watermark = order.to_watermark()
        with BUILD_LOCK:
            run_pipeline(cfg, mode="build", watermark=watermark)
            bundle_path = create_delivery_bundle(
                order=order,
                artifacts_dir=artifacts_dir,
                bundle_output_dir=bundles_dir,
            )

        send_bundle_email(order, bundle_path)
        print(f"[SUCCESS] Digital bundle '{bundle_path}' -> {order.customer_email}")
    except TypstSubsetError as exc:
        print(f"[TYPST-ERROR] Order {order.order_id}: {exc}")
    except Exception as exc:
        print(f"[ERROR] Order {order.order_id} failed: {exc}")


@app.post("/webhooks/shop-order", status_code=202)
async def handle_shop_order(
    request: Request,
    background_tasks: BackgroundTasks,
    x_shop_signature: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    raw_body = await request.body()
    if not verify_signature(raw_body, x_shop_signature, settings=settings):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    payload = ShopOrderPayload.model_validate_json(raw_body)
    order = payload.to_domain()
    background_tasks.add_task(process_order_pipeline, order)

    return {
        "status": "accepted",
        "order_id": order.order_id,
        "message": "Digital build pipeline started.",
    }



# ==============================================================================
# 3. STRIPE + HYBRID POD / DIGITAL FULFILLMENT (/webhooks/stripe)
# ==============================================================================
def _stage_pod_pdfs(
    order_id: str,
    spec: ProductSpec,
    artifacts_dir: Path,
) -> tuple[str, str]:
    """Copies generated PoD interior + cover PDFs to staging and returns signed HTTPS URLs."""
    # Bilingual lang tags look like 'de-en', monolingual like 'de'
    is_bilingual = "-" in spec.lang
    target_lang = spec.lang.split("-")[-1] if is_bilingual else spec.lang
    prefix = f"{spec.book_id}_{spec.lang}_pod" if is_bilingual else f"{spec.book_id}_{target_lang}_pod"

    interior_src = artifacts_dir / f"{prefix}.pdf"
    cover_src = artifacts_dir / f"{prefix}_cover.pdf"
    if not interior_src.is_file() or not cover_src.is_file():
        raise FileNotFoundError(
            f"PoD PDFs missing in '{artifacts_dir}': expected '{interior_src.name}' and '{cover_src.name}'"
        )

    app_settings = get_settings()
    order_stage_dir = app_settings.pod_staging_dir / order_id
    order_stage_dir.mkdir(parents=True, exist_ok=True)

    interior_dst = order_stage_dir / interior_src.name
    cover_dst = order_stage_dir / cover_src.name
    shutil.copy2(interior_src, interior_dst)
    shutil.copy2(cover_src, cover_dst)

    interior_url = sign_pod_file_url(f"{order_id}/{interior_src.name}")
    cover_url = sign_pod_file_url(f"{order_id}/{cover_src.name}")
    return interior_url, cover_url


def process_fulfillment_order(
    order: FulfillmentOrder, router: HybridPrintRouter
) -> None:
    """Background worker handling print (Gelato/Lulu) and/or digital bundle delivery."""
    watermark = order.to_watermark()
    app_settings = get_settings()
    bundles_dir = app_settings.workspace_root / "workspace" / "bundles"
    bundles_dir.mkdir(parents=True, exist_ok=True)

    try:
        for idx, (spec, qty) in enumerate(order.items, start=1):
            item_key = f"{order.order_id}:{idx}:{spec.product_id}"
            ledger = get_order_ledger(app_settings)
            existing = ledger.get_existing_job(item_key)
            if existing:
                print(f"[IDEMPOTENT-SKIP] {item_key} already fulfilled ({existing}).")
                continue

            cfg = app_settings.workspace_root / "books" / spec.book_id / "config.yaml"
            artifacts_dir = app_settings.workspace_root / "out" / spec.book_id
            if not cfg.is_file():
                raise FileNotFoundError(f"Book configuration not found: {cfg}")

            with BUILD_LOCK:
                run_pipeline(cfg, mode="build", watermark=watermark)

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
                    send_bundle_email(digital_order, bundle_path)

                if spec.fulfillment in ("print", "both"):
                    interior_url, cover_url = _stage_pod_pdfs(
                        order.order_id, spec, artifacts_dir
                    )
                    provider = router.select_provider(order)
                    job_id = provider.submit_print_job(
                        order=order,
                        spec=spec,
                        quantity=qty,
                        interior_url=interior_url,
                        cover_url=cover_url,
                    )
                    ledger.record_job(item_key, provider.name, job_id)
                    print(
                        f"[POD-SUCCESS] Order {order.order_id} -> {provider.name} "
                        f"(job={job_id}, country={order.shipping.country_code if order.shipping else '?'})"
                    )
                else:
                    ledger.record_job(item_key, "digital-email", "sent")

    except Exception as exc:
        print(f"[FULFILLMENT-ERROR] Order {order.order_id} failed: {exc}")


@app.post("/webhooks/stripe", status_code=202)
async def handle_stripe_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
) -> dict[str, str]:
    """Receives Stripe Checkout events, verifies signature, and triggers hybrid fulfillment."""
    raw_body = await request.body()
    headers = dict(request.headers)

    if not STRIPE_ADAPTER.verify_signature(raw_body, headers):
        raise HTTPException(status_code=401, detail="Invalid Stripe webhook signature")

    catalog, router = load_catalog_and_router()
    order = STRIPE_ADAPTER.parse_order(raw_body, catalog)
    if order is None:
        return {"status": "ignored", "message": "Event type or product not configured."}

    background_tasks.add_task(process_fulfillment_order, order, router)
    return {
        "status": "accepted",
        "order_id": order.order_id,
        "message": f"Queued {len(order.items)} item(s) for fulfillment.",
    }


# ==============================================================================
# 4. SIGNED POD PDF DOWNLOAD ENDPOINT (FOR GELATO / LULU INGESTION)
# ==============================================================================
@app.get("/pod-files/{rel_path:path}")
async def serve_signed_pod_file(
    rel_path: str,
    expires: int = Query(...),
    sig: str = Query(...),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    """Serves staged interior/cover PDFs to Gelato/Lulu via time-limited HMAC URLs."""
    if not verify_pod_file_token(rel_path, expires, sig, settings=settings):
        raise HTTPException(status_code=403, detail="Invalid or expired file token")

    staging_dir = settings.pod_staging_dir
    candidate = (staging_dir / rel_path).resolve()
    if not str(candidate).startswith(str(staging_dir)) or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Staged PDF not found")

    return FileResponse(
        path=candidate, media_type="application/pdf", filename=candidate.name
    )



@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


def main() -> None:
    """Entry point for the 'bookflow-server' command-line tool."""
    import uvicorn

    app_settings = get_settings()
    uvicorn.run(
        "source.interfaces.webhook_server:app",
        host=app_settings.bookflow_host,
        port=app_settings.bookflow_port,
    )


if __name__ == "__main__":
    main()
