"""End-to-end tests for book creation, 1:1 member/peer invitation, delegation, and First-Run sync."""

from __future__ import annotations

from pathlib import Path
import pytest
import zipfile

from source.core.living_book import BookContainer, LivingBook, SharedFolderPeerTransport
from source.interfaces.cli_book import _resolve_actor_id
from source.services.governance_session import GovernanceSession
from source.services.translator_session import TranslatorSession


def test_full_creation_invitation_delegation_and_sync_lifecycle(tmp_path: Path) -> None:
    # Gemeinsames Netzlaufwerk / Sync-Verzeichnis für den Delta-Austausch
    sync_hub = tmp_path / "shared_sync_hub"
    sync_hub.mkdir()

    # 1. Originator Marc gründet ein brandneues Buch `alpen_guide.book`
    marc_book_path = sync_hub / "alpen_guide.book"
    BookContainer.create_new_book(
        "Alpen Guide",
        out_path=marc_book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    assert _resolve_actor_id(marc_book_path) == "marc@verlag.ch"

    # Marc lädt Publisher X für Englisch mit Delegationsrecht ein & exportiert dessen `.book`
    with LivingBook(marc_book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as marc_lb:
        marc_gov = GovernanceSession(marc_lb)
        marc_gov.open_book(online=False)
        assert marc_gov.state.needs_sync_setup is False

        exported_for_pub = marc_gov.invite_member_and_export(
            actor_id="publisherx@uk.co",
            display_name="Publisher X",
            roles=["publisher"],
            allowed_langs=["en"],
            can_delegate=True,
            inviter_endpoint="",  # Bewusst leer, um First-Run-Wizard beim Empfänger zu testen
            export_dir=tmp_path / "email_attachments",
        )
        assert exported_for_pub.is_file()

    # 2. Publisher X erhält die Datei per E-Mail und legt sie in seinem lokalen Ordner ab
    pub_dir = tmp_path / "uk_publisher_workspace"
    pub_dir.mkdir()
    pub_book_path = pub_dir / "alpen_guide.book"
    pub_book_path.write_bytes(exported_for_pub.read_bytes())

    # CLI / Studio erkennt automatisch `publisherx@uk.co` als Kopie-Identität
    assert _resolve_actor_id(pub_book_path) == "publisherx@uk.co"

    with LivingBook(pub_book_path, node_id="publisherx@uk.co", actor_id="publisherx@uk.co") as pub_lb:
        pub_gov = GovernanceSession(pub_lb)
        pub_gov.open_book(online=False)

        # First-Run-Wizard schlägt an, weil `invited_by == "marc@verlag.ch"` noch keinen Endpoint hat
        assert pub_gov.state.invited_by == "marc@verlag.ch"
        assert pub_gov.state.needs_sync_setup is True

        # Publisher X gibt Marcs Sync-Ordner (`sync_hub`) ein -> Wizard schliesst ab & registriert Peer
        pub_gov.complete_first_run_sync(str(sync_hub), sync_immediately=True)
        assert pub_gov.state.needs_sync_setup is False

        # Sicherheits-Check: Publisher X darf KEINE fremde Sprache (`fr`) delegieren
        with pytest.raises(PermissionError):
            pub_gov.invite_member_and_export(
                actor_id="french@paris.fr",
                display_name="French Translator",
                roles=["translator"],
                allowed_langs=["fr"],
                can_delegate=False,
            )

        # Publisher X delegiert Englisch (`en`) an Translator Y
        exported_for_trans = pub_gov.invite_member_and_export(
            actor_id="translator@uk.co",
            display_name="Translator Y",
            roles=["translator"],
            allowed_langs=["en"],
            can_delegate=False,
            inviter_endpoint=str(pub_dir),
            export_dir=tmp_path / "pub_out_emails",
        )
        assert exported_for_trans.is_file()

    # 3. Translator Y öffnet seine Kopie -> Endpoint von Publisher X ist bereits vorkonfiguriert!
    trans_dir = tmp_path / "translator_workspace"
    trans_dir.mkdir()
    trans_book_path = trans_dir / "alpen_guide.book"
    trans_book_path.write_bytes(exported_for_trans.read_bytes())

    assert _resolve_actor_id(trans_book_path) == "translator@uk.co"

    from source.services.translator_session import TranslatorSession

    with LivingBook(trans_book_path, node_id="translator@uk.co", actor_id="translator@uk.co") as trans_lb:
        t_sess = TranslatorSession(
            trans_lb,
            tmp_path / "translator.tm.sqlite3",
            source_lang="de",
            target_lang="en",
        )
        t_sess.open_book(online=False)

        trans_gov = GovernanceSession(trans_lb)
        trans_gov.open_book(online=True)
        assert trans_gov.state.needs_sync_setup is False

        # Translator Y übersetzt ins Englische über TranslatorSession und committet
        t_sess.select_chapter("01_chapter")
        t_sess.save_segment_translation("Alpine Guide")
        t_sess.commit_and_sync("Add English translation")

    # 4. Publisher X synchronisiert und erhält die englische Übersetzung von Translator Y
    with LivingBook(pub_book_path, node_id="publisherx@uk.co", actor_id="publisherx@uk.co") as pub_lb:
        pub_lb.attach_peer("alpen_guide", SharedFolderPeerTransport(trans_dir), auto_register=False)
        applied = pub_lb.startup(online=True)
        assert len(applied) >= 1
        assert "Alpine Guide" in pub_lb.read_text("i18n/target_en/01_chapter_en.xlf")

