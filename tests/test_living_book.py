"""Tests for the `.book` container, LivingBook workspace states, queues, and deliverable rendering."""

from __future__ import annotations

from pathlib import Path
import shutil

import pytest

from source.core.book.container import BookContainer
from source.core.container.transports import SharedFolderPeerTransport
from source.core.fulfillment import WatermarkInfo
from source.core.container.models import Actor
from source.core.book.living_book import LivingBook

def _create_sample_book_dir(root: Path, book_id: str = "demo_book") -> Path:
    bdir = root / book_id
    (bdir / "src_de").mkdir(parents=True)
    (bdir / "i18n" / "en").mkdir(parents=True)

    (bdir / "config.yaml").write_text(
        f'project:\n  book_id: "{book_id}"\n  source_dir: "src_de"\ntargets:\n  - lang: "en"\n',
        encoding="utf-8",
    )
    (bdir / "src_de" / "main.typ").write_text(
        '= Demo Buch\n\n#include "01_chap.typ"\n',
        encoding="utf-8",
    )
    (bdir / "src_de" / "01_chap.typ").write_text(
        "== Erstes Kapitel\n\nEin erster Absatz im Buch.\n",
        encoding="utf-8",
    )
    (bdir / "i18n" / "en" / "01_chap.xlf").write_text(
        "<xliff><file><body><trans-unit id='1'><source>Hallo</source><target>Hello</target></trans-unit></body></file></xliff>",
        encoding="utf-8",
    )
    return bdir


def test_pack_and_workspace_state_tracking(tmp_path: Path) -> None:
    book_dir = _create_sample_book_dir(tmp_path)
    book_zip = tmp_path / "demo_book.book"

    team = [
        Actor(actor_id="marc@local", display_name="Marc", roles=["originator", "author"], can_delegate=True),
        Actor(actor_id="elena@local", display_name="Elena", roles=["translator"], allowed_langs=["en"]),
    ]
    BookContainer.pack_from_directory(book_dir, book_zip, series_id="demo_series", team=team)
    assert book_zip.is_file()

    with LivingBook(book_zip, node_id="node_marc", actor_id="marc@local") as lb:
        lb.startup(online=False)
        assert lb.book_id == "demo_book"
        assert lb.series_id == "demo_series"
        assert lb.records["typst/src_de/01_chap.typ"].state == "loaded"

        # Modify chapter -> state transitions to `updated`
        lb.write_text("typst/src_de/01_chap.typ", "== Erstes Kapitel\n\nNeuer Text.\n")
        assert lb.records["typst/src_de/01_chap.typ"].state == "updated"
        assert lb.records["typst/src_de/01_chap.typ"].updated_by == "marc@local"

        # Commit -> writes outbox delta and resets state to `loaded`
        delta_zip = lb.commit("Kapitel 1 erweitert")
        assert delta_zip is not None and delta_zip.is_file()
        assert lb.records["typst/src_de/01_chap.typ"].state == "loaded"


def test_peer_registration_and_bidirectional_queue_sync(tmp_path: Path) -> None:
    author_dir = tmp_path / "author_node"
    translator_dir = tmp_path / "translator_node"
    author_dir.mkdir()
    translator_dir.mkdir()

    src_dir = _create_sample_book_dir(tmp_path, "shared_book")
    team = [
        Actor(actor_id="marc@local", display_name="Marc", roles=["originator", "author"], can_delegate=True),
        Actor(actor_id="elena@local", display_name="Elena", roles=["translator"], allowed_langs=["en"]),
    ]
    author_book = author_dir / "shared_book.book"
    BookContainer.pack_from_directory(src_dir, author_book, team=team)

    # Translator receives initial copy of the `.book` file
    translator_book = translator_dir / "shared_book.book"
    shutil.copy2(author_book, translator_book)

    author_transport = SharedFolderPeerTransport(author_dir)
    translator_transport = SharedFolderPeerTransport(translator_dir)

    with (
        LivingBook(author_book, node_id="node_marc", actor_id="marc@local") as lb_marc,
        LivingBook(translator_book, node_id="node_elena", actor_id="elena@local") as lb_elena,
    ):
        # Consumers register themselves for each other's outboxes
        lb_marc.attach_peer("shared_book", translator_transport, auto_register=True)
        lb_elena.attach_peer("shared_book", author_transport, auto_register=True)

        lb_marc.startup(online=True)
        lb_elena.startup(online=True)

        # Offline work: Marc edits Typst source, Elena translates English XLIFF
        lb_marc.write_text("typst/src_de/01_chap.typ", "== Erstes Kapitel\n\nÜberarbeiteter Satz.\n")
        lb_marc.commit("Autor-Update")

        lb_elena.write_text(
            "i18n/en/01_chap.xlf",
            "<xliff><file><body><trans-unit id='1'><source>Hallo</source><target>Hi there!</target></trans-unit></body></file></xliff>",
        )
        lb_elena.commit("Englische Übersetzung")

        # Sync both nodes: outbox packets are dequeued & consumed into each `.book`
        elena_applied = lb_elena.sync_now()
        marc_applied = lb_marc.sync_now()

        assert len(elena_applied) == 1
        assert len(marc_applied) == 1

        # Verify outbox lanes were emptied (dequeued) after consumption
        assert len(list((author_dir / "shared_book.queue" / "outbox" / "node_elena").glob("*.zip"))) == 0
        assert len(list((translator_dir / "shared_book.queue" / "outbox" / "node_marc").glob("*.zip"))) == 0

        # Verify both `.book` archives now contain both updates
        assert "Überarbeiteter Satz." in lb_elena.read_text("typst/src_de/01_chap.typ")
        assert lb_elena.records["typst/src_de/01_chap.typ"].state == "remote_updated"
        assert "Hi there!" in lb_marc.read_text("i18n/en/01_chap.xlf")


def test_governance_enforcement_and_conflict_preservation(tmp_path: Path) -> None:
    node_a = tmp_path / "node_a"
    node_b = tmp_path / "node_b"
    node_a.mkdir()
    node_b.mkdir()

    src_dir = _create_sample_book_dir(tmp_path, "gov_book")
    team = [
        Actor(actor_id="marc@local", display_name="Marc", roles=["originator", "author"], can_delegate=True),
        Actor(actor_id="coauthor@local", display_name="Co", roles=["author"]),
        Actor(actor_id="elena@local", display_name="Elena", roles=["translator"], allowed_langs=["en"]),
    ]
    book_a = node_a / "gov_book.book"
    BookContainer.pack_from_directory(src_dir, book_a, team=team)
    book_b = node_b / "gov_book.book"
    shutil.copy2(book_a, book_b)

    with (
        LivingBook(book_a, node_id="node_a", actor_id="marc@local") as lb_a,
        LivingBook(book_b, node_id="node_b", actor_id="coauthor@local") as lb_b,
    ):
        lb_b.attach_peer("gov_book", SharedFolderPeerTransport(node_a), auto_register=True)
        lb_a.startup(online=False)
        lb_b.startup(online=False)

        # Translator cannot modify Typst source
        with pytest.raises(PermissionError):
            lb_a.write_text("typst/src_de/01_chap.typ", "Illegal edit", actor_id="elena@local")

        # Concurrent edits to the exact same file produce a preserved `.conflict.<actor>` file
        lb_a.write_text("typst/src_de/01_chap.typ", "Version Marc")
        lb_a.commit("Marc edit")

        lb_b.write_text("typst/src_de/01_chap.typ", "Version Co-Author")
        lb_b.sync_now()

        assert "typst/src_de/01_chap.typ.conflict.marc_at_local" in lb_b.conflicts
        assert lb_b.read_text("typst/src_de/01_chap.typ") == "Version Co-Author"
        assert lb_b.read_text("typst/src_de/01_chap.typ.conflict.marc_at_local") == "Version Marc"


def test_book_produces_watermarked_deliverable(tmp_path: Path) -> None:
    src_dir = _create_sample_book_dir(tmp_path, "shop_book")
    book_zip = tmp_path / "shop_book.book"
    BookContainer.pack_from_directory(src_dir, book_zip)

    with LivingBook(book_zip, node_id="shop_node", actor_id="originator@local") as lb:
        lb.startup(online=False)
        wm = WatermarkInfo.from_raw("Anna Muster|ORD-2026-99")
        pdf_out = lb.produce_deliverable(tmp_path / "deliverables", target_lang="de", fmt="pdf", watermark=wm)
        assert pdf_out.is_file()
        assert pdf_out.stat().st_size > 1000

def test_pod_restricted_to_publisher_and_member_builds_carry_actor_watermark(tmp_path: Path) -> None:
    from pypdf import PdfReader
    from source.core.book.container import BookContainer
    from source.core.book.living_book import LivingBook

    book_path = tmp_path / "watermarked_roles.book"
    BookContainer.create_new_book(
        "Protected Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as lb:
        lb.startup(online=False)
        lb.grant_role(
            Actor(
                actor_id="translator@uk.co",
                display_name="Translator Y",
                roles=["translator"],
                allowed_langs=["de", "en"],
            )
        )
        lb.commit("Add translator")

    # Translator cannot generate PoD, and any PDF they build carries their actor_id watermark
    with LivingBook(book_path, node_id="translator@uk.co", actor_id="translator@uk.co") as trans_lb:
        trans_lb.startup(online=False)
        with pytest.raises(PermissionError):
            trans_lb.produce_deliverable(tmp_path / "out_trans", target_lang="de", fmt="pod")

        pdf_path = trans_lb.produce_deliverable(tmp_path / "out_trans", target_lang="de", fmt="pdf")
        reader = PdfReader(str(pdf_path))
        full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "translator@uk.co" in full_text

def test_author_session_uploads_binary_image_and_syncs_delta(tmp_path: Path) -> None:
    from source.core.book.container import BookContainer
    from source.core.book.living_book import LivingBook
    from source.services.author_session import AuthorSession

    book_path = tmp_path / "img_book.book"
    BookContainer.create_new_book(
        "Image Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as lb:
        sess = AuthorSession(lb, lang="de")
        sess.open_book(online=False)
        sess.add_image("diagram.png", png_bytes)
        assert "images/diagram.png" in sess.state.images
        assert (lb.workspace_dir / "typst" / "images" / "diagram.png").read_bytes() == png_bytes
