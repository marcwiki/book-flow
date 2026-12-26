"""Textual Pilot tests for BookFlowReviewTuiApp (`source_editor` & `translation_editor`)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from textual.widgets import DataTable, Static, TextArea

from source.core.book.container import BookContainer
from source.core.book.models import TeamMember
from source.core.living_book import LivingBook
from source.interfaces.tui.review_app import BookFlowReviewTuiApp
from source.services.review_session import ReviewSession
from source.services.translator_session import TranslatorSession


def test_review_tui_enforces_role_scopes_and_posts_comments_and_approvals(tmp_path: Path) -> None:
    book_path = tmp_path / "tui_review.book"
    BookContainer.create_new_book(
        "Review TUI Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as lb:
        lb.startup(online=False)
        lb.grant_role(
            TeamMember(
                actor_id="src_lector@verlag.ch",
                display_name="Anna Quell-Lektorin",
                roles=["source_editor"],
                allowed_langs=["de"],
            )
        )
        lb.grant_role(
            TeamMember(
                actor_id="en_lector@uk.co",
                display_name="Ben EN-Lektor",
                roles=["translation_editor"],
                allowed_langs=["en"],
            )
        )
        lb.grant_role(
            TeamMember(
                actor_id="trans@uk.co",
                display_name="Clara Translator",
                roles=["translator"],
                allowed_langs=["en"],
            )
        )
        lb.commit("Setup team")

    # Seed an English translation so translation_editor has a segment to approve
    with LivingBook(book_path, node_id="trans@uk.co", actor_id="trans@uk.co") as trans_lb:
        ts = TranslatorSession(trans_lb, tmp_path / "tm.sqlite3", source_lang="de", target_lang="en")
        ts.open_book(online=False)
        ts.select_chapter("01_chapter")
        ts.save_segment_translation("Your new book starts here.")
        ts.commit_and_sync("Add EN translation")

    async def _run_pilots() -> None:
        # 1. source_editor opens TUI -> locked to 'source' ('de'), posts comment via Ctrl+S
        with LivingBook(book_path, node_id="src_lector@verlag.ch", actor_id="src_lector@verlag.ch") as src_lb:
            src_sess = ReviewSession(src_lb, target_lang="en")
            src_app = BookFlowReviewTuiApp(src_sess)
            async with src_app.run_test() as pilot:
                await pilot.pause()
                assert src_sess.state.scope == "source"
                assert src_sess.state.source_lang == "de"
                assert src_sess.state.permitted_scopes == ["source"]

                # Attempting Ctrl+T does not switch scope
                await pilot.press("ctrl+t")
                await pilot.pause()
                assert src_sess.state.scope == "source"

                # Post a comment via Ctrl+S
                src_app.query_one("#comment-input", TextArea).load_text("Great opening sentence.")
                await pilot.press("ctrl+s")
                await pilot.pause()
                assert len(src_sess.state.thread) == 1
                assert "Anna Quell-Lektorin" in str(src_app.query_one("#thread-box", Static).render())
                src_lb.commit("Save source review")

        # 2. translation_editor opens TUI -> locked to 'translation' ('en'), approves via Ctrl+A
        with LivingBook(book_path, node_id="en_lector@uk.co", actor_id="en_lector@uk.co") as en_lb:
            en_sess = ReviewSession(en_lb, target_lang="ru")  # requested 'ru' should clamp to allowed 'en'
            en_app = BookFlowReviewTuiApp(en_sess)
            async with en_app.run_test() as pilot:
                await pilot.pause()
                assert en_sess.state.scope == "translation"
                assert en_sess.state.target_lang == "en"
                assert en_sess.state.permitted_scopes == ["translation"]

                table = en_app.query_one("#items-table", DataTable)
                assert table.row_count >= 1

                await pilot.press("ctrl+a")
                await pilot.pause()
                assert en_sess.state.items[0].segment_status == "approved"

    asyncio.run(_run_pilots())
