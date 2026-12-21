"""Headless Textual Pilot tests for GovernanceSession + BookFlowGovernanceTuiApp."""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import Checkbox, DataTable, Input

from source.core.living_book import BookContainer, LivingBook
from source.interfaces.tui.governance_app import BookFlowGovernanceTuiApp
from source.services.governance_session import GovernanceSession


def _create_gov_book(tmp_path: Path) -> Path:
    book_src = tmp_path / "gov_demo"
    (book_src / "src_de").mkdir(parents=True)
    (book_src / "src_de" / "main.typ").write_text("= Titel <sec_title>\n", encoding="utf-8")
    out_book = tmp_path / "gov_demo.book"
    return BookContainer.pack_from_directory(book_src, out_book)


def test_governance_tui_manages_members_and_symmetric_peers(tmp_path: Path) -> None:
    book_path = _create_gov_book(tmp_path)
    peer_folder = tmp_path / "peer_node_dir"
    peer_folder.mkdir()

    async def _run_pilot() -> None:
        with LivingBook(book_path, node_id="node-origin", actor_id="originator@local") as book:
            session = GovernanceSession(book)
            app = BookFlowGovernanceTuiApp(session)

            async with app.run_test() as pilot:
                await pilot.pause()

                m_table = app.query_one("#members-table", DataTable)
                p_table = app.query_one("#peers-table", DataTable)

                # 1. Initial originator loaded
                assert m_table.row_count == 1
                assert p_table.row_count == 0

                # 2. Add a new translator member via `n` + `Ctrl+S`
                await pilot.press("n")
                await pilot.pause()
                app.query_one("#inp-actor", Input).value = "anna@verlag.ch"
                app.query_one("#inp-name", Input).value = "Anna"
                app.query_one("#inp-roles", Input).value = "translator,editor"
                app.query_one("#inp-langs", Input).value = "en,fr"
                app.query_one("#chk-delegate", Checkbox).value = False

                await pilot.press("ctrl+s")
                await pilot.pause()
                assert m_table.row_count == 2
                assert any(m.actor_id == "anna@verlag.ch" for m in book.get_team_members())

                # 3. Add a symmetric `.book` peer via `p` + `Ctrl+P`
                await pilot.press("p")
                await pilot.pause()
                app.query_one("#inp-peer-id", Input).value = "node-anna"
                app.query_one("#inp-peer-endpoint", Input).value = str(peer_folder)

                await pilot.press("ctrl+p")
                await pilot.pause()
                assert p_table.row_count == 1
                assert len(session.state.peers) == 1
                assert session.state.peers[0].subscriber_id == "node-anna"
                assert (book.outbox_dir / "node-anna").is_dir()

                # 4. Remove the peer via `x`
                await pilot.press("x")
                await pilot.pause()
                assert p_table.row_count == 0
                assert session.state.peers == []

                # 5. Remove the added member via `d` (last originator remains protected)
                m_table.move_cursor(row=1)
                session.select_member(1)
                await pilot.press("d")
                await pilot.pause()
                assert m_table.row_count == 1

    asyncio.run(_run_pilot())
