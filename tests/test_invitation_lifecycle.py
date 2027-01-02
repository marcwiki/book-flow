"""End-to-end tests for book creation, 1:1 member/peer invitation, delegation, and First-Run sync."""

from __future__ import annotations

from pathlib import Path
import pytest

from source.core.book.container import BookContainer
from source.core.container.storage import resolve_default_actor_id
from source.core.container.transports import SharedFolderPeerTransport
from source.core.book.living_book import LivingBook
from source.core.container.governance_session import GovernanceSession

def test_full_creation_invitation_delegation_and_sync_lifecycle(tmp_path: Path) -> None:
    # Shared network drive / sync directory for delta exchange
    sync_hub = tmp_path / "shared_sync_hub"
    sync_hub.mkdir()

    # 1. Originator Marc creates a brand-new book titled `alpen_guide.book`
    marc_book_path = sync_hub / "alpen_guide.book"
    BookContainer.create_new_book(
        "Alpen Guide",
        out_path=marc_book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    assert resolve_default_actor_id(marc_book_path) == "marc@verlag.ch"

    # Marc invites Publisher X for English with delegation rights and exports its `.book`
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
            inviter_endpoint="",  # Intentionally left blank to test the First-Run Wizard on the recipient's end
            export_dir=tmp_path / "email_attachments",
        )
        assert exported_for_pub.is_file()

    # 2. Publisher X receives the file via email and saves it to their local folder
    pub_dir = tmp_path / "uk_publisher_workspace"
    pub_dir.mkdir()
    pub_book_path = pub_dir / "alpen_guide.book"
    pub_book_path.write_bytes(exported_for_pub.read_bytes())

    # CLI / Studio automatically recognizes `publisherx@uk.co` as a duplicate identity
    assert resolve_default_actor_id(pub_book_path) == "publisherx@uk.co"

    with LivingBook(pub_book_path, node_id="publisherx@uk.co", actor_id="publisherx@uk.co") as pub_lb:
        pub_gov = GovernanceSession(pub_lb)
        pub_gov.open_book(online=False)

        # The First-Run Wizard triggers because `invited_by == "marc@verlag.ch"` does not yet have an endpoint
        assert pub_gov.state.invited_by == "marc@verlag.ch"
        assert pub_gov.state.needs_sync_setup is True

        # Publisher X enters Marc's sync folder (`sync_hub`) -> The wizard completes and registers the peer
        pub_gov.complete_first_run_sync(str(sync_hub), sync_immediately=True)
        assert pub_gov.state.needs_sync_setup is False

        # Security Check: Publisher X must NOT delegate a foreign language (`fr`)
        with pytest.raises(PermissionError):
            pub_gov.invite_member_and_export(
                actor_id="french@paris.fr",
                display_name="French Translator",
                roles=["translator"],
                allowed_langs=["fr"],
                can_delegate=False,
            )

        # Publisher X assigns English (`en`) to Translator Y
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

    # 3. Translator Y opens its copy -> Publisher X's endpoint is already preconfigured!
    trans_dir = tmp_path / "translator_workspace"
    trans_dir.mkdir()
    trans_book_path = trans_dir / "alpen_guide.book"
    trans_book_path.write_bytes(exported_for_trans.read_bytes())

    assert resolve_default_actor_id(trans_book_path) == "translator@uk.co"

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

        # Translator Y translates into English using TranslatorSession and commits the changes
        t_sess.select_chapter("01_chapter")
        t_sess.save_segment_translation("Alpine Guide")
        t_sess.commit_and_sync("Add English translation")

    # 4. Publisher X synchronizes and receives the English translation from Translator Y
    with LivingBook(pub_book_path, node_id="publisherx@uk.co", actor_id="publisherx@uk.co") as pub_lb:
        pub_lb.attach_peer("alpen_guide", SharedFolderPeerTransport(trans_dir), auto_register=False)
        applied = pub_lb.startup(online=True)
        assert len(applied) >= 1
        assert "Alpine Guide" in pub_lb.read_text("i18n/target_en/01_chapter_en.xlf")

def test_offboarding_revokes_permissions_cuts_outbox_and_blocks_future_deltas(tmp_path: Path) -> None:
    book_path = tmp_path / "contract_book.book"
    BookContainer.create_new_book(
        "Contract Book",
        out_path=book_path,
        originator_name="Marc",
        originator_email="marc@verlag.ch",
        source_lang="de",
    )

    with LivingBook(book_path, node_id="marc@verlag.ch", actor_id="marc@verlag.ch") as marc_lb:
        gov = GovernanceSession(marc_lb)
        gov.open_book(online=False)

        # Invite Publisher X (can_delegate=True for 'en') and Translator Y ('en')
        gov.invite_member_and_export(
            actor_id="publisherx@uk.co",
            display_name="Publisher X",
            roles=["publisher"],
            allowed_langs=["en"],
            can_delegate=True,
            export_dir=tmp_path / "invites",
        )
        exported_trans = gov.invite_member_and_export(
            actor_id="translator@uk.co",
            display_name="Translator Y",
            roles=["translator"],
            allowed_langs=["en"],
            can_delegate=False,
            export_dir=tmp_path / "invites",
        )

    # Fired translator prepares a malicious/late delta on their local copy
    fired_book_path = tmp_path / "fired_translator.book"
    fired_book_path.write_bytes(exported_trans.read_bytes())
    with LivingBook(fired_book_path, node_id="translator@uk.co", actor_id="translator@uk.co") as fired_lb:
        fired_lb.startup(online=False)
        fired_lb.write_text("i18n/target_en/01_chapter_en.xlf", "unauthorized late edit")
        late_delta = fired_lb.commit("Late unauthorized commit")
        assert late_delta is not None
        late_delta_copy = tmp_path / late_delta.name
        late_delta_copy.write_bytes(late_delta.read_bytes())

    # Publisher X attempts to fire the Originator -> blocked!
    with LivingBook(book_path, node_id="publisherx@uk.co", actor_id="publisherx@uk.co") as pub_lb:
        pub_gov = GovernanceSession(pub_lb)
        pub_gov.open_book(online=False)
        with pytest.raises(PermissionError):
            pub_gov.revoke_member("marc@verlag.ch", commit_and_sync=False)

        # Publisher X fires Translator Y -> succeeds, cuts outbox lane, logs audit trail
        pub_gov.revoke_member("translator@uk.co", reason="Contract ended", commit_and_sync=True)
        assert all(m.actor_id != "translator@uk.co" for m in pub_lb.get_actors())
        assert all(s.get("subscriber_id") != "translator@uk.co" for s in pub_lb.manifest.get("subscribers", []))
        assert not (pub_lb.outbox_dir / "translator@uk.co").exists()
        assert any(r.actor_id == "translator@uk.co" and r.reason == "Contract ended" for r in pub_lb.get_revoked_records())

        # Any delta arriving from the fired translator is now rejected with PermissionError
        (pub_lb.inbox_dir / late_delta_copy.name).write_bytes(late_delta_copy.read_bytes())
        with pytest.raises(PermissionError):
            pub_lb.consume_inbox()
