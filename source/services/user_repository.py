"""SQLite repository for users, granular book permissions, and buyer library items."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid

from source.services.db import sqlite_connection, sqlite_transaction


@dataclass(frozen=True)
class UserRecord:
    id: str
    email: str
    display_name: str
    system_role: str          # 'reader', 'publisher', 'admin'
    is_active: bool
    password_hash: str | None


@dataclass(frozen=True)
class LibraryItem:
    id: str
    user_id: str
    book_id: str
    edition_key: str          # z. B. 'de_digital_bundle', 'en_pdf', 'de-en_bilingual'
    target_lang: str
    order_ref: str            # Stripe Checkout Session ID / Payment Intent ID
    purchased_at: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _norm_email(email: str) -> str:
    return email.strip().lower()


def init_user_schema(db_path: Path) -> None:
    """Initialisiert Benutzer-, Rechte- und Bibliotheks-Tabellen in bookflow.db."""
    statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL DEFAULT '',
            password_hash TEXT,                          -- NULL bei Gast-Käufern (via Stripe Webhook)
            system_role TEXT NOT NULL DEFAULT 'reader',  -- 'reader', 'publisher', 'admin'
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
        """,
        """
        CREATE TABLE IF NOT EXISTS book_permissions (
            user_id TEXT NOT NULL,
            book_id TEXT NOT NULL,
            role TEXT NOT NULL,                          -- 'author', 'translator', 'editor'
            allowed_langs TEXT NOT NULL DEFAULT '*',     -- '*' oder kommagetrennt z. B. 'en,ru'
            granted_at TEXT NOT NULL,
            PRIMARY KEY (user_id, book_id, role),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS library_items (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            book_id TEXT NOT NULL,
            edition_key TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            order_ref TEXT NOT NULL,
            buyer_name TEXT NOT NULL DEFAULT '',         -- Für dein 1-Sekunden-Typst-Watermarking!
            purchased_at TEXT NOT NULL,
            UNIQUE(user_id, book_id, edition_key, order_ref),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_library_user ON library_items(user_id);
        """,
    ]

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        for stmt in statements:
            conn.execute(stmt)

        # Idempotente Migration für `can_delegate` an book_permissions
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(book_permissions)").fetchall()]
        if "can_delegate" not in cols:
            conn.execute(
                "ALTER TABLE book_permissions ADD COLUMN can_delegate INTEGER NOT NULL DEFAULT 0"
            )

# --- User Management ---

def create_or_get_user(
    db_path: Path,
    email: str,
    display_name: str = "",
    password_hash: str | None = None,
    system_role: str = "reader",
) -> UserRecord:
    """
    Legt einen Nutzer an oder gibt den bestehenden zurück.
    Ideal für Stripe-Webhooks (legt Gast-Konto an, falls E-Mail noch unbekannt).
    """
    norm = _norm_email(email)
    now = _utc_now()

    with sqlite_transaction(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (norm,)).fetchone()
        if row:
            # Falls ein Gast-Käufer sich nachträglich mit Passwort registriert
            if password_hash and not row["password_hash"]:
                conn.execute(
                    """
                    UPDATE users
                    SET password_hash = ?, display_name = COALESCE(NULLIF(?, ''), display_name), updated_at = ?
                    WHERE id = ?
                    """,
                    (password_hash, display_name.strip(), now, row["id"]),
                )
                row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
            return _row_to_user(row)

        user_id = f"usr_{uuid.uuid4().hex[:16]}"
        conn.execute(
            """
            INSERT INTO users (id, email, display_name, password_hash, system_role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (user_id, norm, display_name.strip() or norm.split("@")[0], password_hash, system_role, now, now),
        )
        created = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_user(created)


def get_user_by_email(db_path: Path, email: str) -> UserRecord | None:
    with sqlite_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (_norm_email(email),)).fetchone()
        return _row_to_user(row) if row else None


def get_user_by_id(db_path: Path, user_id: str) -> UserRecord | None:
    with sqlite_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_user(row) if row else None


def _row_to_user(row: sqlite3.Row) -> UserRecord:
    return UserRecord(
        id=row["id"],
        email=row["email"],
        display_name=row["display_name"],
        system_role=row["system_role"],
        is_active=bool(row["is_active"]),
        password_hash=row["password_hash"],
    )


# --- Rollen & Berechtigungen (Studio) ---

def grant_book_permission(
    db_path: Path,
    user_id: str,
    book_id: str,
    role: str,
    allowed_langs: str = "*",
    can_delegate: bool = False,
) -> None:
    """Weist einem Nutzer eine Rolle ('originator', 'author', 'editor', 'translator', 'publisher') zu."""
    if role not in ("originator", "author", "editor", "translator", "publisher"):
        raise ValueError(f"Ungültige Buchrolle: {role}")

    init_user_schema(db_path)
    delegate_flag = 1 if (can_delegate or role == "originator") else 0
    now = _utc_now()
    with sqlite_transaction(db_path) as conn:
        conn.execute(
            """
            INSERT INTO book_permissions (user_id, book_id, role, allowed_langs, granted_at, can_delegate)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, book_id, role) DO UPDATE SET
                allowed_langs = excluded.allowed_langs,
                can_delegate = excluded.can_delegate,
                granted_at = excluded.granted_at
            """,
            (user_id, book_id, role, allowed_langs, now, delegate_flag),
        )



def check_book_access(
    db_path: Path,
    user: UserRecord,
    book_id: str,
    required_roles: tuple[str, ...],
    target_lang: str | None = None,
) -> bool:
    """
    Prüft, ob ein Nutzer Zugriff auf ein Buch (und optional eine Zielsprache) hat.
    'publisher' und 'admin' haben automatisch Vollzugriff.
    """
    if not user.is_active:
        return False
    if user.system_role in ("publisher", "admin"):
        return True

    placeholders = ",".join("?" for _ in required_roles)
    with sqlite_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT allowed_langs FROM book_permissions
            WHERE user_id = ? AND book_id = ? AND role IN ({placeholders})
            """,
            [user.id, book_id, *required_roles],
        ).fetchall()

    if not rows:
        return False
    if target_lang is None:
        return True

    for row in rows:
        langs = {l.strip() for l in row["allowed_langs"].split(",")}
        if "*" in langs or target_lang in langs:
            return True
    return False


# --- Kunden-Bücherregal (Reader Library) ---

def add_library_item(
    db_path: Path,
    buyer_email: str,
    buyer_name: str,
    book_id: str,
    edition_key: str,
    target_lang: str,
    order_ref: str,
) -> LibraryItem:
    """
    Verbucht einen Kauf im persönlichen Bücherregal des Käufers.
    Wird direkt aus dem Stripe-Webhook heraus aufgerufen.
    """
    user = create_or_get_user(db_path, email=buyer_email, display_name=buyer_name)
    item_id = f"lib_{uuid.uuid4().hex[:16]}"
    now = _utc_now()

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            """
            INSERT INTO library_items (id, user_id, book_id, edition_key, target_lang, order_ref, buyer_name, purchased_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, book_id, edition_key, order_ref) DO NOTHING
            """,
            (item_id, user.id, book_id, edition_key, target_lang, order_ref, buyer_name.strip(), now),
        )
        row = conn.execute(
            """
            SELECT * FROM library_items
            WHERE user_id = ? AND book_id = ? AND edition_key = ? AND order_ref = ?
            """,
            (user.id, book_id, edition_key, order_ref),
        ).fetchone()

    return LibraryItem(
        id=row["id"],
        user_id=row["user_id"],
        book_id=row["book_id"],
        edition_key=row["edition_key"],
        target_lang=row["target_lang"],
        order_ref=row["order_ref"],
        purchased_at=row["purchased_at"],
    )


def get_user_library(db_path: Path, user_id: str) -> list[LibraryItem]:
    """Liefert alle gekauften Editionen eines Lesers für sein Bücherregal."""
    with sqlite_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM library_items
            WHERE user_id = ?
            ORDER BY purchased_at DESC
            """,
            (user_id,),
        ).fetchall()

    return [
        LibraryItem(
            id=r["id"],
            user_id=r["user_id"],
            book_id=r["book_id"],
            edition_key=r["edition_key"],
            target_lang=r["target_lang"],
            order_ref=r["order_ref"],
            purchased_at=r["purchased_at"],
        )
        for r in rows
    ]
