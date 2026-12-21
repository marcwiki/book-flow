"""FastAPI shop order webhook server with HMAC verification, persistent SQLite queue, signed PoD file serving, and Studio API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import hashlib
import hmac
import os
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from source.core.config import Settings, get_settings
from source.core.fulfillment import DeliveryOrder
from source.interfaces.api import peer_routes
from source.interfaces.api.auth import router as auth_router
from source.interfaces.api.library_routes import router as library_router
from source.interfaces.api.studio_routes import router as studio_router
from source.interfaces.pod_ports import verify_pod_file_token
from source.interfaces.shops.stripe_adapter import StripeShopAdapter
from source.interfaces.api.shop_routes import router as shop_router
from source.interfaces.api.admin_routes import router as admin_router
from source.services.fulfillment_service import FulfillmentService
from source.services.job_queue import OutboxWorkerThread, SqliteJobQueue
from source.services.tm_repository import init_tm_schema
from source.services.user_repository import init_user_schema

from source.interfaces.gui.shop_app import mount_shop_on_fastapi
from source.services.shop_session import ShopSession


def get_fulfillment_service(
    settings: Settings = Depends(get_settings),
) -> FulfillmentService:
    return FulfillmentService(settings=settings)


def get_job_queue(
    settings: Settings = Depends(get_settings),
) -> SqliteJobQueue:
    return SqliteJobQueue(settings.workspace_root / "workspace" / "orders.db")

def get_shop_session(
    settings: Settings = Depends(get_settings),
) -> ShopSession:
    return ShopSession(
        books_dir=settings.workspace_root / "out",
        shop_db_path=settings.workspace_root / "data" / "bookshop.sqlite3",
        deliverables_dir=settings.workspace_root / "out" / "deliverables",
    )

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()

    # Studio-, User- und TM-Datenbank beim Serverstart sicherstellen
    bookflow_db = settings.workspace_root / "data" / "bookflow.db"
    init_user_schema(bookflow_db)
    init_tm_schema(bookflow_db)

    queue = SqliteJobQueue(settings.workspace_root / "workspace" / "orders.db")
    service = FulfillmentService(settings=settings)
    service.register_queue_handlers(queue)
    worker = OutboxWorkerThread(queue=queue)
    worker.start()
    try:
        yield
    finally:
        worker.stop()


app = FastAPI(
    title="Book-Flow Publishing, Studio & Hybrid PoD Server",
    lifespan=lifespan,
)

# Neue Studio-, Auth- und Bücherregal-APIs registrieren
app.include_router(auth_router)
app.include_router(library_router)
app.include_router(studio_router)
app.include_router(shop_router)
app.include_router(admin_router)
app.include_router(peer_routes.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://tauri.localhost",
        "tauri://localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Jump-Map"],
)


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


@app.post("/webhooks/shop-order", status_code=202)
async def handle_shop_order(
    request: Request,
    x_shop_signature: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    service: FulfillmentService = Depends(get_fulfillment_service),
    queue: SqliteJobQueue = Depends(get_job_queue),
    shop: ShopSession = Depends(get_shop_session),
) -> dict[str, str]:
    raw_body = await request.body()
    if not verify_signature(raw_body, x_shop_signature, settings=settings):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    payload = ShopOrderPayload.model_validate_json(raw_body)
    order = payload.to_domain()
    job_id = service.enqueue_digital(queue, order)

    # Kauf zusätzlich direkt in der NiceGUI Kundenbibliothek freischalten (falls .book vorhanden)
    try:
        shop.set_customer(email=order.customer_email, name=order.customer_name)
        shop.record_purchase(
            book_id=order.book_id,
            lang=order.target_language,
            order_id=order.order_id,
        )
    except FileNotFoundError:
        pass

    return {
        "status": "accepted",
        "order_id": order.order_id,
        "job_id": str(job_id),
        "message": "Digital build job persisted to outbox queue.",
    }



@app.post("/webhooks/stripe", status_code=202)
async def handle_stripe_webhook(
    request: Request,
    settings: Settings = Depends(get_settings),
    service: FulfillmentService = Depends(get_fulfillment_service),
    queue: SqliteJobQueue = Depends(get_job_queue),
    shop: ShopSession = Depends(get_shop_session),
) -> dict[str, str]:
    """Receives Stripe Checkout events, verifies signature, and enqueues fulfillment."""
    raw_body = await request.body()
    headers = dict(request.headers)

    adapter = StripeShopAdapter(settings=settings)
    if not adapter.verify_signature(raw_body, headers):
        raise HTTPException(status_code=401, detail="Invalid Stripe webhook signature")

    catalog, _ = service.load_catalog_and_router()
    order = adapter.parse_order(raw_body, catalog)
    if order is None:
        return {"status": "ignored", "message": "Event type or product not configured."}

    job_id = service.enqueue_fulfillment(queue, order)

    # Gekaufte Positionen zusätzlich in der NiceGUI Kundenbibliothek freischalten
    shop.set_customer(email=order.customer_email, name=order.customer_name)
    for idx, item in enumerate(order.items):
        item_order_id = order.order_id if len(order.items) == 1 else f"{order.order_id}-{idx + 1}"
        try:
            shop.record_purchase(
                book_id=item.book_id,
                lang=item.target_language,
                order_id=item_order_id,
            )
        except FileNotFoundError:
            # Falls das Buch nur über den klassischen Katalog und nicht als .book vorliegt
            pass

    return {
        "status": "accepted",
        "order_id": order.order_id,
        "job_id": str(job_id),
        "message": f"Queued {len(order.items)} item(s) for persistent fulfillment.",
    }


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


# Falls 'studio-ui/build' existiert, liefert FastAPI das gebaute Frontend direkt aus
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STUDIO_BUILD_DIR = Path(__file__).resolve().parents[2] / "studio-ui" / "build"

if STUDIO_BUILD_DIR.is_dir():
    app.mount("/_app", StaticFiles(directory=STUDIO_BUILD_DIR / "_app"), name="studio_assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = (STUDIO_BUILD_DIR / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(STUDIO_BUILD_DIR):
            return FileResponse(candidate)
        return FileResponse(STUDIO_BUILD_DIR / "index.html")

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
