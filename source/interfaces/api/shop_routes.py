"""Public storefront catalog and Stripe Checkout session endpoints."""

from __future__ import annotations

import os
from pathlib import Path
import uuid
import yaml
import stripe

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from source.core.config import Settings, get_settings
from source.interfaces.api.auth import get_db_path
from source.services.user_repository import add_library_item, init_user_schema

router = APIRouter(prefix="/api/shop", tags=["shop"])

class CatalogProductOut(BaseModel):
    product_id: str
    book_id: str
    title: str
    subtitle: str = ""
    description: str = ""
    lang: str
    fulfillment_type: str  # 'digital', 'pod', 'both'
    price_cents: int
    currency: str
    formats: list[str]

class CheckoutRequest(BaseModel):
    product_id: str
    buyer_email: str = Field(..., min_length=5, max_length=255)
    buyer_name: str = Field(default="", max_length=120)

def _detect_formats(product_id: str, fulfillment_type: str) -> list[str]:
    if fulfillment_type == "pod":
        return ["print (hardcover/paperback)"]
    key = product_id.lower()
    if "bundle" in key or "complete" in key:
        return ["pdf", "epub", "html", "obsidian"]
    for fmt in ("pdf", "epub", "html", "obsidian"):
        if fmt in key:
            return [fmt]
    return ["pdf", "epub", "html", "obsidian"]

@router.get("/catalog", response_model=list[CatalogProductOut])
def get_public_catalog(settings: Settings = Depends(get_settings)) -> list[CatalogProductOut]:
    """Returns all purchasable book editions from shop_catalog.yaml."""
    catalog_path = settings.workspace_root / "shop_catalog.yaml"
    if not catalog_path.is_file():
        # Fallback: check inside config/ or books/
        alt = settings.workspace_root / "config" / "shop_catalog.yaml"
        if alt.is_file():
            catalog_path = alt
        else:
            return []

    raw = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
    products = raw.get("products", {})
    if isinstance(products, list):
        items_iter = [(p.get("product_id", ""), p) for p in products]
    else:
        items_iter = list(products.items())

    results: list[CatalogProductOut] = []
    for prod_id, spec in items_iter:
        if not isinstance(spec, dict):
            continue
        book_id = str(spec.get("book_id", ""))
        lang = str(spec.get("lang", "de"))
        ftype = str(spec.get("fulfillment_type", "digital"))
        price_cents = int(spec.get("price_cents", 2900))
        currency = str(spec.get("currency", "CHF")).upper()

        # Enrich title/description from books/<book_id>/config.yaml if available
        title = str(spec.get("title") or book_id.replace("_", " ").title())
        subtitle = str(spec.get("subtitle", ""))
        description = str(spec.get("description", ""))

        book_cfg_path = settings.workspace_root / "books" / book_id / "config.yaml"
        if book_cfg_path.is_file():
            bcfg = yaml.safe_load(book_cfg_path.read_text(encoding="utf-8")) or {}
            meta = bcfg.get("metadata", {})
            title = str(spec.get("title") or meta.get("title") or title)
            subtitle = str(spec.get("subtitle") or meta.get("subtitle") or subtitle)
            description = str(spec.get("description") or meta.get("description") or description)

        results.append(
            CatalogProductOut(
                product_id=str(prod_id),
                book_id=book_id,
                title=title,
                subtitle=subtitle,
                description=description,
                lang=lang,
                fulfillment_type=ftype,
                price_cents=price_cents,
                currency=currency,
                formats=_detect_formats(str(prod_id), ftype),
            )
        )

    return results

@router.post("/checkout")
def create_checkout(
    body: CheckoutRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    db_path: Path = Depends(get_db_path),
) -> dict[str, str]:
    """
    Creates a Stripe Checkout Session (or grants an instant dev purchase when
    BOOKFLOW_DEV_CHECKOUT=true is enabled locally).
    """
    catalog = {p.product_id: p for p in get_public_catalog(settings)}
    product = catalog.get(body.product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produkt nicht gefunden.")

    origin = str(request.base_url).rstrip("/")
    browser_origin = request.headers.get("origin") or origin
    frontend_origin = os.environ.get("BOOKFLOW_PUBLIC_URL", browser_origin)


    # Local dev shortcut when testing without live Stripe keys
    if os.environ.get("BOOKFLOW_DEV_CHECKOUT", "false").lower() == "true":
        init_user_schema(db_path)
        order_ref = f"dev_{uuid.uuid4().hex[:12]}"
        add_library_item(
            db_path=db_path,
            buyer_email=body.buyer_email,
            buyer_name=body.buyer_name or body.buyer_email.split("@")[0],
            book_id=product.book_id,
            edition_key=product.product_id,
            target_lang=product.lang,
            order_ref=order_ref,
        )
        return {
            "mode": "dev_instant",
            "checkout_url": f"{frontend_origin}/library?purchased={order_ref}",
        }

    stripe_key = os.environ.get("STRIPE_SECRET_KEY", "")
    if not stripe_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe ist nicht konfiguriert (STRIPE_SECRET_KEY fehlt).",
        )

    # Keep import stripe inside create_checkout() in shop_routes.py
    # that way BOOKFLOW_DEV_CHECKOUT=true works without even initializing Stripe,
    # and live Stripe Checkout sessions work as soon as STRIPE_SECRET_KEY is configured
    import stripe

    stripe.api_key = stripe_key
    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=body.buyer_email,
        line_items=[
            {
                "price_data": {
                    "currency": product.currency.lower(),
                    "unit_amount": product.price_cents,
                    "product_data": {
                        "name": f"{product.title} ({product.lang.upper()})",
                        "description": product.subtitle or f"Edition: {product.product_id}",
                    },
                },
                "quantity": 1,
            }
        ],
        metadata={
            "product_id": product.product_id,
            "book_id": product.book_id,
            "lang": product.lang,
            "buyer_name": body.buyer_name,
        },
        success_url=f"{frontend_origin}/library?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{frontend_origin}/shop?cancelled=1",
    )
    return {"mode": "stripe", "checkout_url": session.url}
