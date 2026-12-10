"""FastAPI shop order webhook server with HMAC-SHA256 verification and async bundle delivery."""

from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path
import threading

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from source.core.build_bundle import create_delivery_bundle
from source.core.delivery import send_bundle_email
from source.core.models import DeliveryOrder, TypstSubsetError
from source.core.runner import run_pipeline

app = FastAPI(title="Book-Flow Publishing & Delivery Webhook")

WEBHOOK_SECRET = os.getenv("SHOP_WEBHOOK_SECRET", "change_me_in_production")
WORKSPACE_ROOT = Path(os.getenv("BOOKFLOW_WORKSPACE", ".")).resolve()
BUILD_LOCK = threading.Lock()


class ShopOrderPayload(BaseModel):
    """JSON payload received from the online store checkout webhook."""

    order_id: str
    customer_name: str
    customer_email: str
    book_id: str
    target_language: str

    def to_domain(self) -> DeliveryOrder:
        """Converts the validated HTTP payload into a core DeliveryOrder object."""
        return DeliveryOrder(**self.model_dump())


def verify_signature(payload_body: bytes, signature_header: str | None) -> bool:
    """Validates the HMAC-SHA256 signature header against the raw request body."""
    if not signature_header:
        return False
    expected_sig = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"), payload_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected_sig, signature_header)


def process_order_pipeline(order: DeliveryOrder) -> None:
    """Background worker: watermark -> build -> package ZIP -> send email."""
    cfg = WORKSPACE_ROOT / "books" / order.book_id / "config.yaml"
    artifacts_dir = WORKSPACE_ROOT / "out" / order.book_id
    bundles_dir = WORKSPACE_ROOT / "workspace" / "bundles"
    bundles_dir.mkdir(parents=True, exist_ok=True)

    try:
        if not cfg.is_file():
            raise FileNotFoundError(f"Book configuration not found: {cfg}")

        watermark = order.to_watermark()

        # Serialize builds per output directory to prevent concurrent file collisions
        with BUILD_LOCK:
            run_pipeline(cfg, mode="build", watermark=watermark)
            bundle_path = create_delivery_bundle(
                order=order,
                artifacts_dir=artifacts_dir,
                bundle_output_dir=bundles_dir,
            )

        send_bundle_email(order, bundle_path)
        print(
            f"[SUCCESS] Bundle ready at '{bundle_path}' -> Delivered to {order.customer_email}"
        )

    except TypstSubsetError as exc:
        print(f"[TYPST-ERROR] Order {order.order_id}: {exc}")
    except Exception as exc:
        print(f"[ERROR] Order {order.order_id} failed: {exc}")


@app.post("/webhooks/shop-order", status_code=202)
async def handle_shop_order(
    request: Request,
    background_tasks: BackgroundTasks,
    x_shop_signature: str | None = Header(default=None),
) -> dict[str, str]:
    """Receives an order webhook, verifies its signature, and queues async fulfillment."""
    raw_body = await request.body()

    if not verify_signature(raw_body, x_shop_signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    payload = ShopOrderPayload.model_validate_json(raw_body)
    order = payload.to_domain()

    background_tasks.add_task(process_order_pipeline, order)

    return {
        "status": "accepted",
        "order_id": order.order_id,
        "message": "Build pipeline and delivery bundle creation started.",
    }


def main() -> None:
    """Entry point for the 'bookflow-server' command-line tool."""
    import uvicorn

    host = os.getenv("BOOKFLOW_HOST", "0.0.0.0")
    port = int(os.getenv("BOOKFLOW_PORT", "8000"))
    uvicorn.run("source.interfaces.webhook_server:app", host=host, port=port)


if __name__ == "__main__":
    main()

