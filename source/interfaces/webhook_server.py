import hashlib
import hmac
import os
import threading
from pathlib import Path
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from source.core.build_bundle import create_delivery_bundle
from source.core.models import DeliveryOrder, TypstSubsetError
from source.core.runner import run_pipeline
from source.core.delivery import send_bundle_email

app = FastAPI(title="Translation & Publishing Webhook")

WEBHOOK_SECRET = os.getenv("SHOP_WEBHOOK_SECRET", "dein_geheimer_shop_key")
BUILD_LOCK = threading.Lock()

class ShopOrderPayload(BaseModel):
    order_id: str
    customer_name: str
    customer_email: str
    book_id: str
    target_language: str

    def to_domain(self) -> DeliveryOrder:
        return DeliveryOrder(**self.model_dump())

def verify_signature(payload_body: bytes, signature_header: str | None) -> bool:
    if not signature_header:
        return False
    expected_sig = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"), payload_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected_sig, signature_header)

def process_order_pipeline(order: DeliveryOrder) -> None:
    """Hintergrund-Worker: Wasserzeichen -> Pipeline -> Bundle schnüren."""
    cfg = Path("books") / order.book_id / "config.yaml"
    artifacts_dir = Path("out") / order.book_id
    bundles_dir = Path("workspace/bundles")
    bundles_dir.mkdir(parents=True, exist_ok=True)

    try:
        if not cfg.is_file():
            raise FileNotFoundError(f"Buch-Konfiguration nicht gefunden: {cfg}")

        watermark = order.to_watermark()

        # Lock verhindert Kollisionen in out/<book_id>, falls 2 Bestellungen gleichzeitig eintreffen
        with BUILD_LOCK:
            run_pipeline(cfg, mode="build", watermark=watermark)
            bundle_path = create_delivery_bundle(
                order=order,
                artifacts_dir=artifacts_dir,
                bundle_output_dir=bundles_dir,
            )

        send_bundle_email(order, bundle_path)
        print(f"[ERFOLG] Bundle bereit unter: {bundle_path} -> Sende an {order.customer_email}")

    except TypstSubsetError as exc:
        print(f"[TYPST-FEHLER] Bestellung {order.order_id}: {exc}")
    except Exception as exc:
        print(f"[FEHLER] Bestellung {order.order_id} fehlgeschlagen: {exc}")

@app.post("/webhooks/shop-order", status_code=202)
async def handle_shop_order(
    request: Request,
    background_tasks: BackgroundTasks,
    x_shop_signature: str | None = Header(default=None),
):
    raw_body = await request.body()

    if not verify_signature(raw_body, x_shop_signature):
        raise HTTPException(status_code=401, detail="Ungültige Webhook-Signatur")

    payload = ShopOrderPayload.model_validate_json(raw_body)
    order = payload.to_domain()

    background_tasks.add_task(process_order_pipeline, order)

    return {
        "status": "accepted",
        "order_id": order.order_id,
        "message": "Pipeline und Bundle-Erstellung wurden gestartet.",
    }

def main() -> None:
  import uvicorn
  host = os.getenv("BOOKFLOW_HOST", "0.0.0.0")
  port = int(os.getenv("BOOKFLOW_PORT", "8000"))
  uvicorn.run("source.interfaces.webhook_server:app", host=host, port=port)
