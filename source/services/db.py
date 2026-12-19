"""Centralized SQLite connection and transaction helpers."""

from __future__ import annotations

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

DEFAULT_BUSY_TIMEOUT_MS = 10_000


def open_sqlite(db_path: Path) -> sqlite3.Connection:
    """Opens a WAL-configured SQLite connection in explicit transaction mode."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(
        str(db_path),
        timeout=DEFAULT_BUSY_TIMEOUT_MS / 1000.0,
        isolation_level=None,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute(f"PRAGMA busy_timeout={DEFAULT_BUSY_TIMEOUT_MS};")
    return conn


@contextmanager
def sqlite_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Context manager for read queries or auto-committed single statements (closes connection)."""
    with closing(open_sqlite(db_path)) as conn:
        yield conn


@contextmanager
def sqlite_transaction(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Context manager for atomic IMMEDIATE write transactions (closes connection)."""
    with closing(open_sqlite(db_path)) as conn:
        conn.execute("BEGIN IMMEDIATE;")
        try:
            yield conn
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
