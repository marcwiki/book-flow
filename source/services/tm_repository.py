"""SQLite-backed Translation Memory and book segment repository."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from rapidfuzz import fuzz, process

from source.services.db import sqlite_connection, sqlite_transaction
from source.core.i18n_xliff import XliffUnit, read_xliff_file, write_xliff_file


@dataclass(frozen=True)
class TmMatch:
    source_text: str
    target_text: str
    score: float          # 0.0 bis 100.0 (wie in OmegaT)
    origin: str           # 'migrated_properties', 'human', 'llm_draft', 'tmx'


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_tm_schema(db_path: Path) -> None:
    """Initialisiert das TM- und Buchsegment-Schema inklusive FTS5-Index."""
    statements = [
        """
        CREATE TABLE IF NOT EXISTS tm_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_lang TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            source_text TEXT NOT NULL,
            target_text TEXT NOT NULL,
            origin TEXT NOT NULL DEFAULT 'human',
            updated_at TEXT NOT NULL,
            UNIQUE(source_lang, target_lang, source_text)
        );
        """,
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS tm_fts USING fts5(
            source_text,
            content='tm_entries',
            content_rowid='id',
            tokenize='unicode61'
        );
        """,
        """
        CREATE TRIGGER IF NOT EXISTS tm_entries_ai AFTER INSERT ON tm_entries BEGIN
            INSERT INTO tm_fts(rowid, source_text) VALUES (new.id, new.source_text);
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS tm_entries_ad AFTER DELETE ON tm_entries BEGIN
            INSERT INTO tm_fts(tm_fts, rowid, source_text) VALUES('delete', old.id, old.source_text);
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS tm_entries_au AFTER UPDATE ON tm_entries BEGIN
            INSERT INTO tm_fts(tm_fts, rowid, source_text) VALUES('delete', old.id, old.source_text);
            INSERT INTO tm_fts(rowid, source_text) VALUES (new.id, new.source_text);
        END;
        """,
        """
        CREATE TABLE IF NOT EXISTS book_segments (
            book_id TEXT NOT NULL,
            file_stem TEXT NOT NULL,
            segment_key TEXT NOT NULL,
            source_lang TEXT NOT NULL,
            source_text TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (book_id, file_stem, segment_key)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS book_translations (
            book_id TEXT NOT NULL,
            file_stem TEXT NOT NULL,
            segment_key TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            target_text TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (book_id, file_stem, segment_key, target_lang),
            FOREIGN KEY (book_id, file_stem, segment_key)
                REFERENCES book_segments(book_id, file_stem, segment_key)
                ON DELETE CASCADE
        );
        """,
    ]

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        for stmt in statements:
            conn.execute(stmt)

def upsert_tm_entry(
    conn: sqlite3.Connection,
    source_lang: str,
    target_lang: str,
    source_text: str,
    target_text: str,
    origin: str = "human",
) -> None:
    """Speichert oder aktualisiert einen Eintrag im globalen Translation Memory."""
    src = " ".join(source_text.split())
    tgt = target_text.strip()
    if not src or not tgt:
        return

    conn.execute(
        """
        INSERT INTO tm_entries (source_lang, target_lang, source_text, target_text, origin, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_lang, target_lang, source_text) DO UPDATE SET
            target_text = excluded.target_text,
            origin = excluded.origin,
            updated_at = excluded.updated_at
        """,
        (source_lang, target_lang, src, tgt, origin, _utc_now()),
    )


def sync_book_segments(
    db_path: Path,
    book_id: str,
    file_stem: str,
    source_lang: str,
    segments: list[tuple[str, str]],  # Liste aus (segment_key, source_text)
) -> None:
    """
    Synchronisiert extrahierte Typst-Segmente atomar in SQLite.
    Kein Positions-Update nötig: Neue Sätze werden eingefügt, gelöschte bereinigt.
    """
    now = _utc_now()
    active_keys = [key for key, _ in segments]

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")

        for seg_key, src_text in segments:
            conn.execute(
                """
                INSERT INTO book_segments (book_id, file_stem, segment_key, source_lang, source_text, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(book_id, file_stem, segment_key) DO UPDATE SET
                    source_lang = excluded.source_lang,
                    source_text = excluded.source_text,
                    updated_at = excluded.updated_at
                """,
                (book_id, file_stem, seg_key, source_lang, src_text, now),
            )

        if active_keys:
            placeholders = ",".join("?" for _ in active_keys)
            conn.execute(
                f"DELETE FROM book_segments WHERE book_id = ? AND file_stem = ? "
                f"AND segment_key NOT IN ({placeholders})",
                [book_id, file_stem, *active_keys],
            )
        else:
            conn.execute(
                "DELETE FROM book_segments WHERE book_id = ? AND file_stem = ?",
                (book_id, file_stem),
            )

        # Verwaiste book_translations bereinigen (falls vorhanden)
        conn.execute(
            """
            DELETE FROM book_translations
            WHERE book_id = ? AND file_stem = ?
              AND segment_key NOT IN (
                  SELECT segment_key FROM book_segments
                  WHERE book_id = ? AND file_stem = ?
              )
            """,
            (book_id, file_stem, book_id, file_stem),
        )



def load_target_translations_from_db(
    db_path: Path,
    book_id: str,
    file_stem: str,
    source_lang: str,
    target_lang: str,
) -> dict[str, str]:
    """
    Drop-in-Ersatz für `load_target_translations` aus `i18n_props.py`.
    Priorität: 1. Buch-spezifische Übersetzung -> 2. Exakter 100%-Match aus globalem TM.
    """
    with sqlite_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                bs.segment_key,
                COALESCE(bt.target_text, tm.target_text) AS resolved_target
            FROM book_segments bs
            LEFT JOIN book_translations bt
                ON bt.book_id = bs.book_id
                AND bt.file_stem = bs.file_stem
                AND bt.segment_key = bs.segment_key
                AND bt.target_lang = ?
            LEFT JOIN tm_entries tm
                ON tm.source_lang = ?
                AND tm.target_lang = ?
                AND tm.source_text = bs.source_text
            WHERE bs.book_id = ? AND bs.file_stem = ?
            """,
            (target_lang, source_lang, target_lang, book_id, file_stem),
        ).fetchall()

    return {
        row["segment_key"]: row["resolved_target"]
        for row in rows
        if row["resolved_target"]
    }


def find_fuzzy_matches(
    db_path: Path,
    query_text: str,
    source_lang: str,
    target_lang: str,
    min_score: float = 65.0,
    limit: int = 5,
) -> list[TmMatch]:
    """
    Sucht ähnliche Segmente im TM (wie die Fuzzy-Matches in OmegaT).
    Nutzt SQLite FTS5 zur Vorfilterung und RapidFuzz für exakte Prozent-Scores.
    """
    norm_query = " ".join(query_text.split())
    if not norm_query:
        return []

    # Tokens für FTS5-Vorfilter extrahieren (nur alphanumerische Wörter >= 3 Zeichen)
    tokens = [w for w in "".join(c if c.isalnum() else " " for c in norm_query).split() if len(w) >= 3]

    with sqlite_connection(db_path) as conn:
        if tokens:
            fts_query = " OR ".join(f'"{t}"' for t in tokens[:10])
            candidates = conn.execute(
                """
                SELECT tm.source_text, tm.target_text, tm.origin
                FROM tm_fts
                JOIN tm_entries tm ON tm.id = tm_fts.rowid
                WHERE tm_fts MATCH ? AND tm.source_lang = ? AND tm.target_lang = ?
                LIMIT 250
                """,
                (fts_query, source_lang, target_lang),
            ).fetchall()
        else:
            candidates = conn.execute(
                """
                SELECT source_text, target_text, origin
                FROM tm_entries
                WHERE source_lang = ? AND target_lang = ?
                LIMIT 250
                """,
                (source_lang, target_lang),
            ).fetchall()

    if not candidates:
        return []

    choices = {idx: row["source_text"] for idx, row in enumerate(candidates)}
    ranked = process.extract(
        norm_query,
        choices,
        scorer=fuzz.WRatio,
        score_cutoff=min_score,
        limit=limit,
    )

    return [
        TmMatch(
            source_text=candidates[idx]["source_text"],
            target_text=candidates[idx]["target_text"],
            score=round(score, 1),
            origin=candidates[idx]["origin"],
        )
        for _, score, idx in ranked
    ]

def export_chapter_to_xliff(
    db_path: Path,
    book_id: str,
    file_stem: str,
    source_lang: str,
    target_lang: str,
    ordered_segments: list[tuple[str, str]],  # Direkt aus extract_translatable_segments()
    out_xliff_path: Path,
) -> int:
    """Exportiert alle Segmente eines Kapitels in Dokumentreihenfolge als XLIFF 1.2."""
    existing = load_target_translations_from_db(db_path, book_id, file_stem, source_lang, target_lang)

    units: list[XliffUnit] = []
    for seg_key, src_text in ordered_segments:
        pre_translated = existing.get(seg_key)
        units.append(
            XliffUnit(
                segment_key=seg_key,
                source_text=src_text,
                target_text=pre_translated,
                state="translated" if pre_translated else "new",
            )
        )

    write_xliff_file(
        units=units,
        xliff_path=out_xliff_path,
        source_lang=source_lang,
        target_lang=target_lang,
        original_filename=f"{file_stem}.typ",
    )
    return len(units)


def import_xliff_to_db(
    db_path: Path,
    book_id: str,
    file_stem: str,
    source_lang: str,
    target_lang: str,
    xliff_path: Path,
) -> int:
    """Importiert eine in OmegaT übersetzte XLIFF-Datei zurück in das SQLite-TM."""
    units = read_xliff_file(xliff_path)
    imported = 0

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        for unit in units:
            if not unit.target_text:
                continue

            # 1. Immer ins globale TM übernehmen
            upsert_tm_entry(
                conn,
                source_lang=source_lang,
                target_lang=target_lang,
                source_text=unit.source_text,
                target_text=unit.target_text,
                origin="omegat_xliff",
            )

            # 2. Nur in book_translations verknüpfen, wenn segment_key in book_segments existiert
            exists = conn.execute(
                """
                SELECT 1 FROM book_segments
                WHERE book_id = ? AND file_stem = ? AND segment_key = ?
                """,
                (book_id, file_stem, unit.segment_key),
            ).fetchone()

            if exists:
                conn.execute(
                    """
                    INSERT INTO book_translations
                        (book_id, file_stem, segment_key, target_lang, target_text, status, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'approved', ?)
                    ON CONFLICT(book_id, file_stem, segment_key, target_lang) DO UPDATE SET
                        target_text = excluded.target_text,
                        status = 'approved',
                        updated_at = excluded.updated_at
                    """,
                    (book_id, file_stem, unit.segment_key, target_lang, unit.target_text, _utc_now()),
                )
            imported += 1

    return imported
