"""Headless Textual Pilot tests for BookFlowTranslatorTuiApp + TranslatorSession."""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import DataTable, TextArea

from source.core.book.container import BookContainer
from source.core.book.living_book import LivingBook
from source.interfaces.tui.translator_app import BookFlowTranslatorTuiApp
from source.services.db import sqlite_transaction
from source.services.translator_session import TranslatorSession
from source.services.tm_repository import init_tm_schema, upsert_tm_entry


def _create_sample_book(tmp_path: Path) -> Path:
    book_src = tmp_path / "demo_book"
    (book_src / "src_en").mkdir(parents=True)
    (book_src / "src_en" / "main.typ").write_text('#include "ch01.typ"\n', encoding="utf-8")
    (book_src / "src_en" / "ch01.typ").write_text(
        "= Introduction <h_intro>\n\n"
        "Welcome to the sovereign book workflow. <p_welcome>\n\n"
        "Second paragraph for navigation testing. <p_second>\n",
        encoding="utf-8",
    )
    out_book = tmp_path / "demo_book.book"
    return BookContainer.pack_from_directory(book_src, out_book)


def test_tui_pilot_loads_segments_applies_tm_and_commits(tmp_path: Path) -> None:
    book_path = _create_sample_book(tmp_path)
    tm_db = tmp_path / "tm.sqlite3"
    init_tm_schema(tm_db)

    with sqlite_transaction(tm_db) as conn:
        upsert_tm_entry(
            conn,
            source_lang="en",
            target_lang="de",
            source_text="Welcome to the sovereign book workflow.",
            target_text="Willkommen im souveränen Buch-Workflow.",
            origin="human",
        )

    async def _run_pilot() -> None:
        with LivingBook(book_path, node_id="test-node", actor_id="originator@local") as book:
            session = TranslatorSession(book, tm_db, source_lang="en", target_lang="de")
            app = BookFlowTranslatorTuiApp(session)

            async with app.run_test() as pilot:
                await pilot.pause()

                table = app.query_one("#segment-table", DataTable)
                editor = app.query_one("#editor-box", TextArea)

                # 1. Verify segments loaded from ch01.typ
                assert table.row_count >= 2

                # 2. Move to second segment ("Welcome to the sovereign book workflow.")
                await pilot.press("ctrl+right")
                await pilot.pause()
                assert session.state.selected_index == 1
                assert len(session.state.fuzzy_matches) == 1

                # 3. Enter Command Mode (Escape), insert TM #1 ("1"), and save ("ctrl+s")
                await pilot.press("escape", "1")
                await pilot.pause()
                assert editor.text == "Willkommen im souveränen Buch-Workflow."

                await pilot.press("ctrl+s")
                await pilot.pause()
                assert "typst/src_de/ch01.typ" in book.records
                assert book.records["typst/src_de/ch01.typ"].state == "updated"

                # 4. Commit & sync via Command Mode ("escape", "y")
                await pilot.press("escape", "y")
                await pilot.pause()
                assert book.records["typst/src_de/ch01.typ"].state == "loaded"


    asyncio.run(_run_pilot())
