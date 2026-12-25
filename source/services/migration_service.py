"""Migration service for importing existing .properties files into the SQLite TM."""

from __future__ import annotations

from pathlib import Path

from source.core.i18n_props import read_properties
from source.core.segmentation import SegmentationRule, segment_text
from source.services.db import sqlite_transaction
from source.services.tm_repository import init_tm_schema, upsert_tm_entry


def migrate_properties_book(
    db_path: Path,
    book_id: str,
    i18n_dir: Path,
    source_lang: str,
    target_dirs: dict[str, Path],  # z. B. {"en": Path(".../target_en"), "ru": Path(".../target_ru")}
    rules: list[SegmentationRule] | None = None,
) -> dict[str, int]:
    """
    Migrates existing source and target .properties files to SQLite TM.
    If the source text and target text contain exactly the same number of sentences, the text is split sentence by sentence
    (for better TM matches); otherwise, the block is retained in its entirety.
    """
    init_tm_schema(db_path)
    source_dir = i18n_dir / "source"
    stats = {"files": 0, "tm_pairs": 0, "book_segments": 0}

    with sqlite_transaction(db_path) as conn:
        for src_prop_file in sorted(source_dir.glob("*.properties")):
            stem = src_prop_file.stem
            src_map = read_properties(src_prop_file)
            if not src_map:
                continue

            stats["files"] += 1

            # Load target languages for this chapter
            target_maps: dict[str, dict[str, str]] = {}
            for lang, t_dir in target_dirs.items():
                matches = sorted(t_dir.glob(f"{stem}_{lang}*.properties"))
                t_file = matches[0] if matches else (t_dir / f"{stem}.properties")
                target_maps[lang] = read_properties(t_file)

            for key, src_text in src_map.items():
                src_sents = segment_text(src_text, rules) if rules else [" ".join(src_text.split())]

                # 1. Register source segments for the book
                for idx, s_sent in enumerate(src_sents):
                    seg_key = key if len(src_sents) == 1 else f"{key}:{idx}"
                    conn.execute(
                        """
                        INSERT INTO book_segments (book_id, file_stem, segment_key, source_lang, source_text, updated_at)
                        VALUES (?, ?, ?, ?, ?, datetime('now'))
                        ON CONFLICT(book_id, file_stem, segment_key) DO UPDATE SET
                            source_text = excluded.source_text
                        """,
                        (book_id, stem, seg_key, source_lang, s_sent),
                    )
                    stats["book_segments"] += 1

                # 2. Provide translations for global TM and book translations
                for lang, t_map in target_maps.items():
                    tgt_text = t_map.get(key)
                    if not tgt_text:
                        continue

                    tgt_sents = segment_text(tgt_text, rules) if rules else [" ".join(tgt_text.split())]

                    if len(src_sents) == len(tgt_sents):
                        # 1:1 sentence alignment achieved -> maximum TM quality
                        for idx, (s_sent, t_sent) in enumerate(zip(src_sents, tgt_sents)):
                            seg_key = key if len(src_sents) == 1 else f"{key}:{idx}"
                            upsert_tm_entry(conn, source_lang, lang, s_sent, t_sent, origin="migrated_properties")
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO book_translations
                                    (book_id, file_stem, segment_key, target_lang, target_text, status, updated_at)
                                VALUES (?, ?, ?, ?, ?, 'approved', datetime('now'))
                                """,
                                (book_id, stem, seg_key, lang, t_sent),
                            )
                            stats["tm_pairs"] += 1
                    else:
                        # Different number of sentences (e.g., 1 long sentence -> 2 English sentences):
                        # Received as a single shipment so that nothing gets lost
                        upsert_tm_entry(conn, source_lang, lang, src_text, tgt_text, origin="migrated_properties")
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO book_translations
                                (book_id, file_stem, segment_key, target_lang, target_text, status, updated_at)
                            VALUES (?, ?, ?, ?, ?, 'approved', datetime('now'))
                            """,
                            (book_id, stem, key, lang, tgt_text),
                        )
                        stats["tm_pairs"] += 1

    return stats
