"""SMTP delivery helper for sending personalized book ZIP bundles to customers."""

from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path
import smtplib

from .config import Settings, get_settings
from .fulfillment import DeliveryOrder

# Standard attachment size limit across most email providers (20 MB)
MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024


def send_bundle_email(
    order: DeliveryOrder,
    bundle_path: Path,
    settings: Settings | None = None,
) -> None:
    """Sends a personalized ZIP delivery bundle to the buyer via SMTP."""
    cfg = settings or get_settings()
    if not cfg.smtp_host:
        print(
            f"[DELIVERY-SKIP] SMTP_HOST is not set. Bundle saved locally at: {bundle_path}"
        )
        return

    file_size = bundle_path.stat().st_size
    if file_size > MAX_ATTACHMENT_BYTES:
        raise ValueError(
            f"Bundle '{bundle_path.name}' is {file_size / (1024 * 1024):.1f} MB "
            "and exceeds the 20 MB email attachment limit."
        )

    smtp_pass = cfg.smtp_pass.get_secret_value()
    sender = cfg.smtp_from or cfg.smtp_user or "noreply@example.com"

    msg = EmailMessage()
    msg["Subject"] = f"Your Personal Book Edition (Order {order.order_id})"
    msg["From"] = sender
    msg["To"] = order.customer_email
    msg.set_content(
        f"Hello {order.customer_name},\n\n"
        f"Thank you for your order ({order.order_id}).\n"
        "Attached is your personalized delivery bundle "
        f"(PDF, EPUB 3, Web HTML, and Obsidian Vault) in '{order.target_language}'.\n\n"
        "Best regards,\nYour Publisher"
    )

    msg.add_attachment(
        bundle_path.read_bytes(),
        maintype="application",
        subtype="zip",
        filename=bundle_path.name,
    )

    with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=30) as server:
        if cfg.smtp_starttls:
            server.starttls()
        if cfg.smtp_user and smtp_pass:
            server.login(cfg.smtp_user, smtp_pass)
        server.send_message(msg)

    print(
        f"[DELIVERY-OK] Sent bundle '{bundle_path.name}' ({file_size // 1024} KB) "
        f"via email to {order.customer_email}."
    )
