import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from .models import DeliveryOrder

# Standard-Limit vieler Mail-Provider (20 MB)
MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024


def send_bundle_email(order: DeliveryOrder, bundle_path: Path) -> None:
  """Sendet das personalisierte ZIP-Bundle per SMTP an den Käufer."""
  smtp_host = os.getenv("SMTP_HOST")
  if not smtp_host:
    print(
        f"[DELIVERY-SKIP] SMTP_HOST nicht gesetzt. Bundle liegt lokal bereit:"
        f" {bundle_path}"
    )
    return

  file_size = bundle_path.stat().st_size
  if file_size > MAX_ATTACHMENT_BYTES:
    raise ValueError(
        f"Bundle '{bundle_path.name}' ist {file_size / (1024 * 1024):.1f} MB "
        "gross und überschreitet das E-Mail-Anhanglimit von 20 MB."
    )

  smtp_port = int(os.getenv("SMTP_PORT", "587"))
  smtp_user = os.getenv("SMTP_USER", "")
  smtp_pass = os.getenv("SMTP_PASS", "")
  sender = os.getenv("SMTP_FROM", smtp_user or "verlag@beispiel.ch")
  use_tls = os.getenv("SMTP_STARTTLS", "true").lower() in ("1", "true", "yes")

  msg = EmailMessage()
  msg["Subject"] = (
      f"Ihre persönliche Buch-Ausgabe (Bestellung {order.order_id})"
  )
  msg["From"] = sender
  msg["To"] = order.customer_email
  msg.set_content(
      f"Guten Tag {order.customer_name},\n\n"
      f"vielen Dank für Ihre Bestellung ({order.order_id}).\n"
      "Im Anhang finden Sie Ihr persönliches Auslieferungspaket "
      f"(PDF, EPUB 3, HTML und Obsidian-Vault) in der Sprache '{order.target_language}'.\n\n"
      "Freundliche Grüsse\nIhr Verlag"
  )

  msg.add_attachment(
      bundle_path.read_bytes(),
      maintype="application",
      subtype="zip",
      filename=bundle_path.name,
  )

  with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
    if use_tls:
      server.starttls()
    if smtp_user and smtp_pass:
      server.login(smtp_user, smtp_pass)
    server.send_message(msg)

  print(
      f"[DELIVERY-OK] Bundle '{bundle_path.name}' ({file_size // 1024} KB)"
      f" per E-Mail an {order.customer_email} gesendet."
  )
