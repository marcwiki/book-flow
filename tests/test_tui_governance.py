"""Headless Textual Pilot tests for GovernanceSession + BookFlowGovernanceTuiApp."""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import Checkbox, DataTable, Input, Static, TextArea

from source.core.living_book import LivingBook
from source.interfaces.tui.governance_app import BookFlowGovernanceTuiApp
from source.services.governance_session import GovernanceSession
from source.core.book.container import BookContainer
from source.core.book.models import TeamMember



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

def test_governance_tui_edits_and_validates_config_yaml_for_publisher_only(tmp_path: Path) -> None:
    book_path = tmp_path / "gov_cfg.book"
    BookContainer.create_new_book(
        "Config TUI Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as lb:
        lb.startup(online=False)
        lb.grant_role(
            TeamMember(
                actor_id="trans@uk.co",
                display_name="Clara Translator",
                roles=["translator"],
                allowed_langs=["en"],
            )
        )
        lb.commit("Add translator")

    async def _run_pilots() -> None:
        # 1. Translator cannot see or edit config.yaml
        with LivingBook(book_path, node_id="trans@uk.co", actor_id="trans@uk.co") as t_lb:
            t_sess = GovernanceSession(t_lb)
            t_app = BookFlowGovernanceTuiApp(t_sess)
            async with t_app.run_test() as pilot:
                await pilot.pause()
                assert t_sess.can_edit_config() is False
                assert t_app.query_one("#cfg-editor", TextArea).display is False

        # 2. Originator/Publisher edits config.yaml and saves via Ctrl+G
        with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as m_lb:
            m_sess = GovernanceSession(m_lb)
            m_app = BookFlowGovernanceTuiApp(m_sess)
            async with m_app.run_test() as pilot:
                await pilot.pause()
                assert m_sess.can_edit_config() is True
                cfg_area = m_app.query_one("#cfg-editor", TextArea)
                assert cfg_area.display is True

                # Invalid YAML is rejected cleanly without overwriting
                cfg_area.load_text(":::invalid_yaml: [")
                await pilot.press("ctrl+w")
                await pilot.pause()
                assert "YAML Error:" in str(m_app.query_one("#status-bar", Static).render())

                # Valid YAML updates config.yaml inside `.book`
                cfg_area.load_text(
                    "project:\n"
                    '  source_lang: "de"\n'
                    'title: "Config TUI Book"\n'
                    "price_cents: 4500\n"
                    'currency: "CHF"\n'
                )
                await pilot.press("ctrl+w")
                await pilot.pause()
                assert "price_cents: 4500" in m_lb.read_text("config.yaml")


    asyncio.run(_run_pilots())
