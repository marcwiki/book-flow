"""Headless Textual Pilot tests for AuthorSession + BookFlowAuthorTuiApp."""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import DataTable, Static

from source.core.book.container import BookContainer
from source.core.book.living_book import LivingBook
from source.interfaces.tui.author_app import AuthorEditor, BookFlowAuthorTuiApp
from source.services.author_session import AuthorSession


def _create_author_book(tmp_path: Path) -> Path:
    book_src = tmp_path / "author_demo"
    (book_src / "src_de").mkdir(parents=True)
    (book_src / "images").mkdir(parents=True)

    (book_src / "config.yaml").write_text(
        "project:\n  source_lang: de\n", encoding="utf-8"
    )
    (book_src / "images" / "diagram.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    (book_src / "src_de" / "main.typ").write_text(
        '#include "01_einleitung.typ"\n#include "02_kapitel.typ"\n',
        encoding="utf-8",
    )
    (book_src / "src_de" / "01_einleitung.typ").write_text(
        "= Einleitung <sec_intro>\n\n== Hintergrund <sec_bg>\n\nErster Absatz im Manuskript. <p_1>\n",
        encoding="utf-8",
    )
    (book_src / "src_de" / "02_kapitel.typ").write_text(
        "= Zweites Kapitel <sec_two>\n\nInhalt des zweiten Kapitels. <p_2>\n",
        encoding="utf-8",
    )

    out_book = tmp_path / "author_demo.book"
    return BookContainer.pack_from_directory(book_src, out_book)


def test_author_tui_loads_outline_navigates_and_commits(tmp_path: Path) -> None:
    book_path = _create_author_book(tmp_path)

    async def _run_pilot() -> None:
        with LivingBook(book_path, node_id="author-node", actor_id="originator@local") as book:
            session = AuthorSession(book)  # Auto-detects `de` from config.yaml / src_de
            app = BookFlowAuthorTuiApp(session)

            async with app.run_test() as pilot:
                await pilot.pause()

                table = app.query_one("#files-table", DataTable)
                editor = app.query_one("#author-editor", AuthorEditor)

                # 1. Verify auto-detected language, chapter selection (skips main.typ first), outline & images
                assert session.lang == "de"
                assert session.state.active_file == "typst/src_de/01_einleitung.typ"
                assert table.row_count == 3
                assert "Einleitung" in session.state.outline
                assert "  Hintergrund" in session.state.outline
                assert "images/diagram.png" in session.state.images

                # 2. Switch to next file (`02_kapitel.typ`) via Command Mode (`Esc` -> `]`)
                await pilot.press("escape", "]")
                await pilot.pause()
                assert session.state.active_file == "typst/src_de/02_kapitel.typ"
                assert "Zweites Kapitel" in editor.text

                # 3. Edit content and save via `Ctrl+S`
                editor.text = "= Zweites Kapitel <sec_two>\n\nÜberarbeiteter Text. <p_2>\n"
                await pilot.press("ctrl+s")
                await pilot.pause()
                assert session.state.lint_error is None
                assert book.records["typst/src_de/02_kapitel.typ"].state == "updated"

                # 4. Commit & sync via Command Mode (`Esc` -> `y`)
                await pilot.press("escape", "y")
                await pilot.pause()
                assert book.records["typst/src_de/02_kapitel.typ"].state == "loaded"
                assert "Überarbeiteter Text." in book.read_text("typst/src_de/02_kapitel.typ")

    asyncio.run(_run_pilot())


def test_author_tui_shows_ast_lint_error_banner_on_forbidden_loop(tmp_path: Path) -> None:
    book_path = _create_author_book(tmp_path)

    async def _run_pilot() -> None:
        with LivingBook(book_path, node_id="author-node", actor_id="originator@local") as book:
            session = AuthorSession(book)
            app = BookFlowAuthorTuiApp(session)

            async with app.run_test() as pilot:
                await pilot.pause()

                editor = app.query_one("#author-editor", AuthorEditor)
                banner = app.query_one("#lint-banner", Static)
                assert not banner.has_class("visible")

                # Insert forbidden `#for` scripting loop and save (`Ctrl+S`)
                editor.text = "= Einleitung <sec_intro>\n\n#for x in (1, 2) [Test]\n"
                await pilot.press("ctrl+s")
                await pilot.pause()

                assert session.state.lint_error is not None
                assert "for" in session.state.lint_error
                assert banner.has_class("visible")

                # Fix syntax and save again -> banner hides
                editor.text = "= Einleitung <sec_intro>\n\nSauberer Absatz. <p_clean>\n"
                await pilot.press("ctrl+s")
                await pilot.pause()

                assert session.state.lint_error is None
                assert not banner.has_class("visible")

    asyncio.run(_run_pilot())
