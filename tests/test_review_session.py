"""Tests for normalized Lector & Review comments (`source_editor` & `translation_editor`)."""

from __future__ import annotations

from pathlib import Path
import pytest

from source.core.book.container import BookContainer
from source.core.book.models import TeamMember
from source.core.living_book import LivingBook
from source.services.review_session import ReviewSession
from source.services.translator_session import TranslatorSession


def test_source_and_translation_lectors_comment_approve_and_resolve(tmp_path: Path) -> None:
    book_path = tmp_path / "lector_demo.book"
    BookContainer.create_new_book(
        "Lector Demo",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    # Originator appoints a source_editor and a translation_editor (for 'en') + translator (for 'en')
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
                actor_id="trans_lector@uk.co",
                display_name="Ben EN-Lektor",
                roles=["translation_editor"],
                allowed_langs=["en"],
            )
        )
        lb.grant_role(
            TeamMember(
                actor_id="translator@uk.co",
                display_name="Clara Translator",
                roles=["translator"],
                allowed_langs=["en"],
            )
        )
        lb.commit("Assign lectors and translator")

    # 1. Translator adds an English translation
    with LivingBook(book_path, node_id="translator@uk.co", actor_id="translator@uk.co") as trans_lb:
        ts = TranslatorSession(trans_lb, tmp_path / "tm.sqlite3", source_lang="de", target_lang="en")
        ts.open_book(online=False)
        ts.select_chapter("01_chapter")
        ts.save_segment_translation("Your new book starts here.")
        ts.commit_and_sync("Translate intro")

    # 2. source_editor can comment on source manuscript, cannot edit Typst, cannot comment on translation
    with LivingBook(book_path, node_id="src_lector@verlag.ch", actor_id="src_lector@verlag.ch") as src_lb:
        rev = ReviewSession(src_lb, source_lang="de", target_lang="en")
        rev.open_book(online=False)
        assert rev.state.scope == "source"
        assert len(rev.state.items) >= 1
        anchor = rev.state.items[0].anchor

        rev.add_comment("Please expand this opening paragraph.", anchor=anchor)
        assert len(rev.state.thread) == 1
        assert rev.state.thread[0].actor_name == "Anna Quell-Lektorin"

        with pytest.raises(PermissionError):
            src_lb.write_text("typst/src_de/01_chapter.typ", "Unauthorized rewrite")

        rev.set_scope("translation", target_lang="en")
        with pytest.raises(PermissionError):
            rev.add_comment("Not allowed on translation")
        src_lb.commit("Source lector comment")

    # 3. translation_editor can comment on 'en' translation and mark segment approved, blocked on 'ru'
    with LivingBook(book_path, node_id="trans_lector@uk.co", actor_id="trans_lector@uk.co") as en_lb:
        rev_en = ReviewSession(en_lb, source_lang="de", target_lang="en")
        rev_en.open_book(online=False)
        assert rev_en.state.scope == "translation"
        assert rev_en.state.can_approve is True
        seg_anchor = rev_en.state.items[0].anchor

        rev_en.add_comment("Idiomatic and crisp.", anchor=seg_anchor)
        rev_en.set_segment_approval(seg_anchor, approved=True)
        assert rev_en.state.items[0].segment_status == "approved"

        rev_en.set_scope("translation", target_lang="ru")
        with pytest.raises(PermissionError):
            rev_en.add_comment("Blocked language")
        en_lb.commit("EN lector review & approval")

    # 4. Author/Originator sees resolved display name and marks the source comment resolved
    with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as author_lb:
        rev_auth = ReviewSession(author_lb, source_lang="de", target_lang="en")
        rev_auth.open_book(online=False)
        assert len(rev_auth.state.thread) == 1
        cmt = rev_auth.state.thread[0]
        assert cmt.actor_name == "Anna Quell-Lektorin"
        rev_auth.set_comment_status(cmt.id, "resolved")
        assert rev_auth.state.thread[0].status == "resolved"
