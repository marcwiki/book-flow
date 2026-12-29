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
    """Initializes the TM and book segment schema, including the FTS5 index."""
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
    """Saves or updates an entry in the global translation memory."""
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
    Synchronizes extracted Typst segments atomically in SQLite.
    No position update required: New records are inserted, and deleted records are cleaned up.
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
    Drop-in replacement for `load_target_translations` from `i18n_props.py`.
    Priority: 1. Book-specific translation -> 2. Exact 100% match from the global TM.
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
    source_lang: str,
    target_lang: str,
    query_text: str,
    min_score: float = 70.0,
    limit: int = 5,
) -> list[TmMatch]:
    """
    Searches for fuzzy matches in the global TM.
    Uses FTS5 for fast pre-filtering (with a fallback to all language pair entries)
    and ranks candidates based on length using `fuzz.token_sort_ratio`.
    """
    normalized_query = " ".join(query_text.split())
    if not normalized_query:
        return []

    tokens = [
        tok.strip('",.*()[]{}!?;:')
        for tok in normalized_query.split()
        if len(tok.strip('",.*()[]{}!?;:')) >= 3
    ]

    with sqlite_connection(db_path) as conn:
        rows: list[sqlite3.Row] = []

        # 1. Fast FTS5 pre-filtering using OR-linked search terms
        if tokens:
            fts_query = " OR ".join(f'"{t.replace(chr(34), "")}"' for t in tokens[:8])
            try:
                rows = conn.execute(
                    """
                    SELECT e.source_text, e.target_text, e.origin
                    FROM tm_fts f
                    JOIN tm_entries e ON e.id = f.rowid
                    WHERE tm_fts MATCH ?
                      AND e.source_lang = ?
                      AND e.target_lang = ?
                    LIMIT 250
                    """,
                    (fts_query, source_lang, target_lang),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []

        # 2. Fallback: if FTS5 returns no results (e.g., only short words with fewer than 3 characters)
        if not rows:
            rows = conn.execute(
                """
                SELECT source_text, target_text, origin
                FROM tm_entries
                WHERE source_lang = ? AND target_lang = ?
                """,
                (source_lang, target_lang),
            ).fetchall()

    if not rows:
        return []

    choices = {idx: row["source_text"] for idx, row in enumerate(rows)}
    results = process.extract(
        normalized_query,
        choices,
        scorer=fuzz.ratio,
        score_cutoff=min_score,
        limit=limit,
    )

    matches: list[TmMatch] = []
    for _, score, idx in results:
        cand_src = rows[idx]["source_text"]
        if cand_src == normalized_query:
            clean_score = 100.0
        else:
            clean_score = min(99.9, round(float(score), 1))
        matches.append(
            TmMatch(
                source_text=cand_src,
                target_text=rows[idx]["target_text"],
                score=clean_score,
                origin=rows[idx]["origin"],
            )
        )
    return matches


def export_chapter_to_xliff(
    db_path: Path,
    book_id: str,
    file_stem: str,
    source_lang: str,
    target_lang: str,
    ordered_segments: list[tuple[str, str]],  # Directly from `extract_translatable_segments()`
    out_xliff_path: Path,
) -> int:
    """Exports all segments of a chapter in document order as XLIFF 1.2."""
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
    rules: list | None = None,
) -> int:
    """Imports an XLIFF file translated in OmegaT or Studio back into SQLite-TM."""
    from source.core.segmentation import segment_text

    units = read_xliff_file(xliff_path)
    imported = 0

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        seg_rows = conn.execute(
            """
            SELECT segment_key, source_text FROM book_segments
            WHERE book_id = ? AND file_stem = ?
            """,
            (book_id, file_stem),
        ).fetchall()
        keys_set = {r["segment_key"] for r in seg_rows}
        norm_src_to_key = {" ".join(r["source_text"].split()): r["segment_key"] for r in seg_rows}

        for unit in units:
            if not unit.target_text:
                continue

            upsert_tm_entry(
                conn,
                source_lang=source_lang,
                target_lang=target_lang,
                source_text=unit.source_text,
                target_text=unit.target_text,
                origin="omegat_xliff",
            )

            # 1. Direkter Treffer (segment_key oder normalisierter Quelltext)
            matched_key = (
                unit.segment_key
                if unit.segment_key in keys_set
                else norm_src_to_key.get(" ".join(unit.source_text.split()))
            )
            if matched_key:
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
                    (book_id, file_stem, matched_key, target_lang, unit.target_text, _utc_now()),
                )
                imported += 1
                continue

            # 2. Fallback für bestehende Absatz-Übersetzungen: per SRX-Regeln in Einzelsätze aufteilen
            if rules:
                src_sents = segment_text(unit.source_text, rules)
                tgt_sents = segment_text(unit.target_text, rules)
                if len(src_sents) > 1 and len(src_sents) == len(tgt_sents):
                    for s_src, s_tgt in zip(src_sents, tgt_sents):
                        upsert_tm_entry(
                            conn,
                            source_lang=source_lang,
                            target_lang=target_lang,
                            source_text=s_src,
                            target_text=s_tgt,
                            origin="omegat_xliff",
                        )
                        s_key = norm_src_to_key.get(" ".join(s_src.split()))
                        if s_key:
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
                                (book_id, file_stem, s_key, target_lang, s_tgt, _utc_now()),
                            )
            imported += 1

    return imported
