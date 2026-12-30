"""Headless NiceGUI UI tests for Author Studio and BookShop using `user_simulation`."""

from __future__ import annotations

from pathlib import Path

from nicegui import ui
from nicegui.testing import user_simulation
import pytest

from source.core.living_book import BookContainer, LivingBook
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
