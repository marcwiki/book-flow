"""Framework-agnostic BookShop storefront & customer library backed by LivingBook."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import hmac
import secrets
from pathlib import Path
import sqlite3
import uuid
import zipfile
import json
import yaml

from source.core.fulfillment import WatermarkInfo
from source.core.living_book import LivingBook
from source.services.db import sqlite_connection, sqlite_transaction


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class BookCatalogItem:
    book_id: str
    book_path: Path
    title: str
    subtitle: str
    author: str
    description: str
    price_display: str
    currency: str
    price_cents: int
    available_langs: list[str]


@dataclass(frozen=True)
class LibraryPurchase:
    order_id: str
    customer_email: str
    customer_name: str
    book_id: str
    book_title: str
    lang: str
    fmt: str
    purchased_at: str


@dataclass
class ShopState:
    customer_email: str = ""
    customer_name: str = ""
    catalog: list[BookCatalogItem] = field(default_factory=list)
    library: list[LibraryPurchase] = field(default_factory=list)
    status_message: str = "Willkommen im Book-Flow Shop"


def init_shop_schema(db_path: Path) -> None:
    """Initializes the table for purchased books (customer library)."""
    with sqlite_transaction(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS shop_purchases (
                order_id TEXT PRIMARY KEY,
                customer_email TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                book_id TEXT NOT NULL,
                book_title TEXT NOT NULL,
                lang TEXT NOT NULL,
                fmt TEXT NOT NULL DEFAULT 'pdf',
                purchased_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                email TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_shop_purchases_email
            ON shop_purchases (customer_email, purchased_at DESC);
            """
        )


class ShopSession:
    """
    Powerful BookShop Presenter:
    - Reads catalogs directly from `.book` ZIP archives.
    - Manages customer purchases in SQLite.
    - Renders personalized watermarked PDFs using `LivingBook.produce_deliverable()`.
    """

    def __init__(
        self,
        books_dir: Path,
        shop_db_path: Path,
        deliverables_dir: Path,
        *,
        default_currency: str = "CHF",
    ) -> None:
        self.books_dir = Path(books_dir).resolve()
        self.shop_db_path = Path(shop_db_path).resolve()
        self.deliverables_dir = Path(deliverables_dir).resolve()
        self.default_currency = default_currency

        self.books_dir.mkdir(parents=True, exist_ok=True)
        self.deliverables_dir.mkdir(parents=True, exist_ok=True)
        init_shop_schema(self.shop_db_path)

        self.state = ShopState()

    @staticmethod
    def _hash_password(password: str, salt: str) -> str:
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 120_000)
        return dk.hex()

    def register_customer(self, *, email: str, name: str, password: str) -> ShopState:
        clean_email = email.strip().lower()
        clean_name = name.strip() or clean_email.split("@")[0]
        if not clean_email or "@" not in clean_email:
            raise ValueError("Please enter a valid email address.")
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters.")

        salt = secrets.token_hex(16)
        pw_hash = self._hash_password(password, salt)
        now = datetime.now(timezone.utc).isoformat()

        with sqlite_transaction(self.shop_db_path) as conn:
            existing = conn.execute(
                "SELECT email FROM customers WHERE email = ?", (clean_email,)
            ).fetchone()
            if existing:
                raise ValueError("An account with this email already exists. Please sign in.")
            conn.execute(
                "INSERT INTO customers (email, name, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
                (clean_email, clean_name, pw_hash, salt, now),
            )

        return self.set_customer(clean_email, clean_name)

    def authenticate_customer(self, *, email: str, password: str) -> ShopState:
        clean_email = email.strip().lower()
        with sqlite_connection(self.shop_db_path) as conn:
            row = conn.execute(
                "SELECT email, name, password_hash, salt FROM customers WHERE email = ?",
                (clean_email,),
            ).fetchone()
        if not row:
            raise ValueError("Invalid email or password.")
        expected = self._hash_password(password, str(row["salt"]))
        if not hmac.compare_digest(expected, str(row["password_hash"])):
            raise ValueError("Invalid email or password.")

        return self.set_customer(str(row["email"]), str(row["name"]))

    def logout_customer(self) -> ShopState:
        self.state.customer_email = ""
        self.state.customer_name = ""
        self.state.library = []
        return self.state

    def set_customer(self, email: str, name: str = "") -> ShopState:
        clean_email = email.strip().lower()
        if clean_email:
            self.state.customer_email = clean_email
        if name.strip():
            self.state.customer_name = name.strip()
        self.refresh_library()
        return self.state

    def refresh_catalog(self) -> list[BookCatalogItem]:
        """Scannt alle `.book`-Archive in `books_dir` und liest deren Metadaten."""
        items: list[BookCatalogItem] = []
        for book_file in sorted(self.books_dir.glob("*.book")):
            item = self._inspect_book_archive(book_file)
            if item is not None:
                items.append(item)
        self.state.catalog = items
        return items

    def _inspect_book_archive(self, book_path: Path) -> BookCatalogItem | None:
        try:
            with zipfile.ZipFile(book_path, "r") as zf:
                names = set(zf.namelist())
                manifest = (
                    json.loads(zf.read("manifest.json").decode("utf-8"))
                    if "manifest.json" in names
                    else {}
                )
                cfg = (
                    yaml.safe_load(zf.read("config.yaml").decode("utf-8")) or {}
                    if "config.yaml" in names
                    else {}
                )

                langs: set[str] = set()
                for n in names:
                    if n.startswith("typst/src_") and "/" in n[10:]:
                        lang_code = n.split("/")[1].removeprefix("src_")
                        if lang_code:
                            langs.add(lang_code)
                    elif n.startswith("i18n/target_") and "/" in n[12:]:
                        lang_code = n.split("/")[1].removeprefix("target_")
                        if lang_code:
                            langs.add(lang_code)

                book_id = str(manifest.get("book_id", book_path.stem))
                title = str(cfg.get("title") or manifest.get("title") or book_id.replace("_", " ").title())
                subtitle = str(cfg.get("subtitle", ""))
                author = str(cfg.get("author", "Book-Flow Autor"))
                description = str(cfg.get("description", "Premium Edition in `.book` format."))
                price_cents = int(cfg.get("price_cents", 2900))
                currency = str(cfg.get("currency", self.default_currency))
                price_display = f"{currency} {price_cents / 100:.2f}"

                return BookCatalogItem(
                    book_id=book_id,
                    book_path=book_path,
                    title=title,
                    subtitle=subtitle,
                    author=author,
                    description=description,
                    price_display=price_display,
                    currency=currency,
                    price_cents=price_cents,
                    available_langs=sorted(langs) or ["de"],
                )
        except Exception:
            return None

    def refresh_library(self) -> list[LibraryPurchase]:
        with sqlite_connection(self.shop_db_path) as conn:
            rows = conn.execute(
                """
                SELECT order_id, customer_email, customer_name, book_id, book_title, lang, fmt, purchased_at
                FROM shop_purchases
                WHERE customer_email = ?
                ORDER BY purchased_at DESC
                """,
                (self.state.customer_email,),
            ).fetchall()

        self.state.library = [
            LibraryPurchase(
                order_id=r["order_id"],
                customer_email=r["customer_email"],
                customer_name=r["customer_name"],
                book_id=r["book_id"],
                book_title=r["book_title"],
                lang=r["lang"],
                fmt=r["fmt"],
                purchased_at=r["purchased_at"],
            )
            for r in rows
        ]
        return self.state.library

    def record_purchase(
        self,
        book_id: str,
        *,
        lang: str = "de",
        fmt: str = "pdf",
        order_id: str | None = None,
    ) -> LibraryPurchase:
        """Records a purchase (either directly or via a Stripe webhook) in the customer library."""
        if not self.state.catalog:
            self.refresh_catalog()

        item = next((b for b in self.state.catalog if b.book_id == book_id), None)
        if item is None:
            raise FileNotFoundError(f"Book '{book_id}' not found in the store catalog.")

        oid = order_id or f"ORD-{uuid.uuid4().hex[:8].upper()}"
        now = _utc_now()
        with sqlite_transaction(self.shop_db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO shop_purchases
                    (order_id, customer_email, customer_name, book_id, book_title, lang, fmt, purchased_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    oid,
                    self.state.customer_email,
                    self.state.customer_name,
                    item.book_id,
                    item.title,
                    lang,
                    fmt,
                    now,
                ),
            )

        self.refresh_library()
        self.state.status_message = f"Purchase Complete: '{item.title}' ({lang.upper()}) – Order {oid}"
        return self.state.library[0]

    def fulfill_download(self, order_id: str) -> Path:
        """
        Generates the personalized, watermarked deliverable directly from the `.book` archive.
        """
        with sqlite_connection(self.shop_db_path) as conn:
            row = conn.execute(
                "SELECT * FROM shop_purchases WHERE order_id = ?",
                (order_id,),
            ).fetchone()

        if row is None:
            raise KeyError(f"Order '{order_id}' not found.")

        book_id = str(row["book_id"])
        book_path = self.books_dir / f"{book_id}.book"
        if not book_path.is_file():
            raise FileNotFoundError(f"`.book`-Archive not found: {book_path}")

        buyer_name = str(row["customer_name"] or row["customer_email"])
        fp = hashlib.sha256(f"{order_id}:{row['customer_email']}:{book_id}".encode("utf-8")).hexdigest()[:16]
        wm = WatermarkInfo(
            buyer_name=buyer_name,
            order_id=order_id,
            fingerprint=fp,
        )

        order_out_dir = self.deliverables_dir / order_id
        with LivingBook(book_path, node_id="bookshop-fulfillment", actor_id="publisher@shop") as lb:
            lb.startup(online=False)
            artifact = lb.produce_deliverable(
                order_out_dir,
                target_lang=str(row["lang"]),
                fmt=str(row["fmt"]),
                watermark=wm,
            )

        self.state.status_message = f"PDF with watermark created: {artifact.name}"
        return artifact


