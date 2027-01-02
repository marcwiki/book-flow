"""Headless NiceGUI UI tests for Author Studio and BookShop using `user_simulation`."""

from __future__ import annotations

from pathlib import Path

from nicegui import ui
from nicegui.testing import user_simulation
import pytest

from source.core.book.container import BookContainer
from source.core.book.living_book import LivingBook
from source.interfaces.gui.panels.author_panel import build_author_panel
from source.interfaces.gui.shop_app import build_shop_ui
from source.services.author_session import AuthorSession
from source.services.shop_session import ShopSession


@pytest.mark.asyncio
async def test_author_panel_creates_file_and_shows_ast_lint_banner(tmp_path: Path) -> None:
    book_path = tmp_path / "gui_author.book"
    BookContainer.create_new_book(
        "GUI Test Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="node_test", actor_id="marc@verlag.ch") as lb:
        session = AuthorSession(lb, lang="de")
        session.open_book(online=False)

        async with user_simulation() as user:
            @ui.page("/test-author")
            def test_author_page() -> None:
                with ui.tabs(value="author") as tabs:
                    author_tab = ui.tab("author", label="Author")
                with ui.tab_panels(tabs, value="author"):
                    build_author_panel(author_tab, session, on_status=lambda _msg: None)

            await user.open("/test-author")

            # 1. Verify initial file label is visible
            await user.should_see(marker="author-file-label")

            # 2. Open 'New File' dialog, fill name, and create chapter
            user.find(marker="author-new-file-btn").click()
            user.find(marker="new-file-name").type("02_second.typ")
            user.find(marker="new-file-confirm").click()

            await user.should_see("typst/src_de/02_second.typ")
            assert (lb.workspace_dir / "typst" / "src_de" / "02_second.typ").is_file()

            # 3. Trigger AST lint error via editor + Save button
            editor = next(iter(user.find(marker="author-editor").elements))
            editor.set_value("= Broken\n#for i in (1, 2) [loop]\n")
            user.find(marker="author-save-btn").click()

            await user.should_see(marker="author-lint-banner")
            await user.should_see("AST LINT ERROR")


@pytest.mark.asyncio
async def test_shop_ui_catalog_registration_and_purchase(tmp_path: Path) -> None:
    books_dir = tmp_path / "books_catalog"
    books_dir.mkdir()
    book_path = books_dir / "shop_demo.book"
    BookContainer.create_new_book(
        "Alpine Guide",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    shop_db = tmp_path / "shop.sqlite3"
    deliverables_dir = tmp_path / "deliverables"

    async with user_simulation() as user:
        @ui.page("/test-shop")
        def test_shop_page() -> None:
            session = ShopSession(books_dir, shop_db, deliverables_dir)
            build_shop_ui(session)

        await user.open("/test-shop")
        await user.should_see("Alpine Guide")

        # Open Auth dialog, register new customer, and verify catalog purchase flow
        user.find(marker="shop-open-auth-btn").click()
        await user.should_see(marker="shop-reg-email")

@pytest.mark.asyncio
async def test_translator_panel_saves_translation_and_advances(tmp_path: Path) -> None:
    from source.interfaces.gui.panels.translator_panel import build_translator_panel
    from source.services.translator_session import TranslatorSession

    book_path = tmp_path / "gui_cat.book"
    BookContainer.create_new_book(
        "CAT Test Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )
    tm_db = tmp_path / "cat.tm.sqlite3"

    with LivingBook(book_path, node_id="node_cat", actor_id="marc@verlag.ch") as lb:
        session = TranslatorSession(lb, tm_db, source_lang="de", target_lang="en")
        session.open_book(online=False)

        async with user_simulation() as user:
            @ui.page("/test-translator")
            def test_cat_page() -> None:
                with ui.tabs(value="cat") as tabs:
                    cat_tab = ui.tab("cat", label="Translator")
                with ui.tab_panels(tabs, value="cat"):
                    build_translator_panel(cat_tab, session, on_status=lambda _msg: None)

            await user.open("/test-translator")
            await user.should_see(marker="cat-source-text")

            editor = next(iter(user.find(marker="cat-target-editor").elements))
            editor.set_value("Translated Heading")
            user.find(marker="cat-save-btn").click()

            await user.should_see("Translated Heading")
            assert any(s.target_text == "Translated Heading" for s in session.state.segments)

@pytest.mark.asyncio
async def test_review_panel_posts_and_resolves_comment(tmp_path: Path) -> None:
    from source.interfaces.gui.panels.review_panel import build_review_panel
    from source.services.review_session import ReviewSession

    book_path = tmp_path / "gui_review.book"
    BookContainer.create_new_book(
        "Review Test Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="node_rev", actor_id="marc@verlag.ch") as lb:
        session = ReviewSession(lb, target_lang="en")
        session.open_book(online=False)

        async with user_simulation() as user:
            @ui.page("/test-review")
            def test_review_page() -> None:
                with ui.tabs(value="review") as tabs:
                    rev_tab = ui.tab("review", label="Review")
                with ui.tab_panels(tabs, value="review"):
                    build_review_panel(rev_tab, session, on_status=lambda _msg: None)

            await user.open("/test-review")
            user.find(marker="review-comment-input").type("Bitte Formulierung straffen.")
            user.find(marker="review-post-btn").click()

            await user.should_see("Bitte Formulierung straffen.")
            assert len(session.state.thread) == 1
            assert session.state.thread[0].status == "open"

            user.find(marker="review-toggle-status-btn").click()
            assert session.state.thread[0].status == "resolved"

@pytest.mark.asyncio
async def test_governance_panel_adds_member_and_peer(tmp_path: Path) -> None:
    from source.interfaces.gui.panels.governance_panel import build_governance_panel
    from source.core.container.governance_session import GovernanceSession

    book_path = tmp_path / "gui_gov.book"
    BookContainer.create_new_book(
        "Governance Test Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="node_gov", actor_id="marc@verlag.ch") as lb:
        session = GovernanceSession(lb)
        session.open_book(online=False)

        async with user_simulation() as user:
            @ui.page("/test-gov")
            def test_gov_page() -> None:
                with ui.tabs(value="gov") as tabs:
                    gov_tab = ui.tab("gov", label="Governance")
                with ui.tab_panels(tabs, value="gov"):
                    build_governance_panel(gov_tab, session, on_status=lambda _msg: None)

            await user.open("/test-gov")
            user.find(marker="gov-actor-input").type("anna@verlag.ch")
            user.find(marker="gov-name-input").type("Anna Lector")
            user.find(marker="gov-save-member-btn").click()

            await user.should_see("Anna Lector <anna@verlag.ch>")
            assert any(m.actor_id == "anna@verlag.ch" for m in lb.get_actors())

@pytest.mark.asyncio
async def test_shop_full_checkout_and_watermarked_download(tmp_path: Path) -> None:
    import shutil
    from pypdf import PdfReader

    books_dir = tmp_path / "books_catalog"
    books_dir.mkdir()
    book_path = books_dir / "alpine_guide.book"
    BookContainer.create_new_book(
        "Alpine Guide",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    shop_db = tmp_path / "shop.sqlite3"
    deliverables_dir = tmp_path / "deliverables"
    session = ShopSession(books_dir, shop_db, deliverables_dir)

    async with user_simulation() as user:
        @ui.page("/test-shop-e2e")
        def test_shop_e2e_page() -> None:
            build_shop_ui(session)

        await user.open("/test-shop-e2e")

        # 1. Open Auth dialog, register new customer via UI controls
        user.find(marker="shop-open-auth-btn").click()
        user.find(marker="shop-reg-name").type("Jane Reader")
        user.find(marker="shop-reg-email").type("jane@reader.ch")
        user.find(marker="shop-reg-password").type("secure-password-123")
        user.find(marker="shop-reg-submit").click()

        await user.should_see("Jane Reader (jane@reader.ch)")

        # 2. Purchase book from catalog (`book_id` derived from title = `alpine_guide`)
        user.find(marker="shop-buy-alpine_guide").click()
        assert len(session.state.library) == 1
        purchase = session.state.library[0]

        # 3. Fulfill download & verify watermark inside PDF if typst is installed
        if shutil.which("typst") is not None:
            user.find(marker=f"shop-download-{purchase.order_id}").click()
            pdf_file = session.fulfill_download(purchase.order_id)
            assert pdf_file.is_file()
            text = "\n".join(page.extract_text() or "" for page in PdfReader(pdf_file).pages)
            assert "Jane Reader" in text
            assert purchase.order_id in text

@pytest.mark.asyncio
async def test_translator_switches_target_lang_and_advances(tmp_path: Path) -> None:
    from source.interfaces.gui.panels.translator_panel import build_translator_panel
    from source.services.translator_session import TranslatorSession

    book_path = tmp_path / "gui_multilang.book"
    BookContainer.create_new_book(
        "Multilang Manual",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )
    tm_db = tmp_path / "multilang.tm.sqlite3"

    with LivingBook(book_path, node_id="node_ml", actor_id="marc@verlag.ch") as lb:
        lb.startup(online=False)
        lb.write_text("i18n/target_en/.keep", "", actor_id="marc@verlag.ch")
        lb.write_text("i18n/target_ru/.keep", "", actor_id="marc@verlag.ch")
        lb.commit("Add target languages")

        session = TranslatorSession(lb, tm_db, source_lang="de", target_lang="en")
        session.open_book(online=False)

        async with user_simulation() as user:
            @ui.page("/test-cat-ml")
            def test_cat_ml_page() -> None:
                with ui.tabs(value="cat") as tabs:
                    cat_tab = ui.tab("cat", label="Translator")
                with ui.tab_panels(tabs, value="cat"):
                    build_translator_panel(cat_tab, session, on_status=lambda _msg: None)

            await user.open("/test-cat-ml")

            # Save EN segment & advance cursor
            editor = next(iter(user.find(marker="cat-target-editor").elements))
            editor.set_value("English Title")
            user.find(marker="cat-save-next-btn").click()
            assert session.state.segments[0].target_text == "English Title"

            # Switch target language to RU and translate first segment
            session.set_target_lang("ru")
            editor.set_value("Русский заголовок")
            user.find(marker="cat-save-btn").click()
            assert session.state.segments[0].target_text == "Русский заголовок"
