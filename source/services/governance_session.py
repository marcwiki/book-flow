"""Framework-agnostic presenter for `.book` team permissions & subscriber queues."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import shutil
import tempfile
from pathlib import Path

from source.core.book.book_config import BookConfig
from source.core.container.policy import RevocationRecord
from source.core.container.storage import ContainerStorage
from source.core.container.transports import HttpPeerTransport, SharedFolderPeerTransport, PeerSubscription
from source.core.container.models import Actor
from source.core.book.living_book import LivingBook

VALID_ROLES = (
    "originator",
    "author",
    "source_editor",
    "translator",
    "translation_editor",
    "publisher",
)

@dataclass
class GovernanceState:
    book_id: str
    actor_id: str
    node_id: str
    can_manage_team: bool = False
    members: list[Actor] = field(default_factory=list)
    peers: list[PeerSubscription] = field(default_factory=list)
    revoked: list[RevocationRecord] = field(default_factory=list)
    invited_by: str = ""
    needs_sync_setup: bool = False
    selected_index: int = 0
    status_message: str = "Ready"

class GovernanceSession:
    """
    Framework-agnostic presenter for `.book` team permissions & symmetric peer sync.
    """

    def __init__(self, book: LivingBook) -> None:
        self.book = book
        self.state = GovernanceState(
            book_id=self.book.book_id,
            actor_id=self.book.actor_id,
            node_id=self.book.node_id,
        )

    def open_book(self, *, online: bool = True) -> GovernanceState:
        if not self.book.manifest:
            self.book.startup(online=online)
        self.attach_saved_peers(auto_register=online)
        self.refresh()
        self.state.status_message = (
            f"Governance '{self.book.book_id}' ({len(self.state.members)} Members, {len(self.state.peers)} Peers)"
        )
        return self.state

    def attach_saved_peers(self, *, auto_register: bool = False) -> None:
        """Connects all peers stored in `manifest.json['subscribers']` to the endpoint."""
        for sub in self.book.manifest.get("subscribers", []):
            sub_id = sub.get("subscriber_id", "")
            endpoint = sub.get("endpoint", "").strip()
            if not sub_id or sub_id == self.book.node_id or not endpoint:
                continue

            if endpoint.startswith(("http://", "https://")):
                transport = HttpPeerTransport(endpoint)
            else:
                ep_path = Path(endpoint)
                if not ep_path.exists():
                    continue
                transport = SharedFolderPeerTransport(ep_path)

            self.book.attach_peer(self.book.book_id, transport, auto_register=auto_register)

    def refresh(self) -> GovernanceState:
        self.state.members = self.book.get_actors()
        self.state.can_manage_team = self.book.can_actor_modify(
            self.book.actor_id, "governance/team.json"
        )
        self.state.revoked = self.book.get_revoked_records()
        self.state.peers = [
            PeerSubscription(
                subscriber_id=s.get("subscriber_id", ""),
                endpoint=s.get("endpoint", ""),
                registered_at=s.get("registered_at", ""),
            )
            for s in self.book.manifest.get("subscribers", [])
            if s.get("subscriber_id")
        ]
        self.state.invited_by = str(self.book.manifest.get("invited_by", "")).strip()

        # First-Run Check: If this copy was received via invitation (`invited_by`), but the
        # the invitee does not yet have a sync endpoint, the recipient must configure one.
        if self.state.invited_by:
            inviter_peer = next(
                (p for p in self.state.peers if p.subscriber_id == self.state.invited_by),
                None,
            )
            self.state.needs_sync_setup = not bool(inviter_peer and inviter_peer.endpoint.strip())
        else:
            self.state.needs_sync_setup = False

        if self.state.members:
            self.state.selected_index = max(
                0, min(self.state.selected_index, len(self.state.members) - 1)
            )
        else:
            self.state.selected_index = 0
        return self.state

    def complete_first_run_sync(
        self,
        inviter_endpoint: str,
        *,
        sync_immediately: bool = True,
    ) -> GovernanceState:
        """
        Completes the First-Run Wizard on the recipient's side:
        - Stores the inviter's sync endpoint (folder path or HTTP URL).
        - Connects to the peer, registers the recipient there as a subscriber, and immediately fetches deltas.
        """
        inviter_id = self.state.invited_by
        if not inviter_id:
            raise ValueError("No inviter (invited_by) recorded in manifest.")
        clean_ep = inviter_endpoint.strip()
        if not clean_ep:
            raise ValueError("Please enter a sync folder path or HTTP URL.")

        self.upsert_peer(
            peer_node_id=inviter_id,
            endpoint=clean_ep,
            auto_register=sync_immediately,
        )
        if sync_immediately:
            applied = self.book.sync_now()
            self.refresh()
            self.state.status_message = (
                f"Sync configured with '{inviter_id}' ({len(applied)} delta(s) applied)."
            )
        return self.state


    @property
    def selected_member(self) -> Actor | None:
        if not self.state.members:
            return None
        return self.state.members[self.state.selected_index]

    def select_member(self, index: int) -> GovernanceState:
        if self.state.members:
            self.state.selected_index = max(0, min(index, len(self.state.members) - 1))
        return self.state

    def upsert_member(
            self,
            *,
            actor_id: str,
            display_name: str,
            roles: list[str],
            allowed_langs: list[str],
            can_delegate: bool = False,
            auto_commit: bool = True,
    ) -> GovernanceState:
        """Add a team member or update their roles and language permissions."""
        clean_actor = actor_id.strip()
        if not clean_actor:
            raise ValueError("The Actor ID cannot be empty.")
        clean_roles = [r.strip() for r in roles if r.strip() in VALID_ROLES]
        if not clean_roles:
            raise ValueError(f"At least one valid role is required: {VALID_ROLES}")
        clean_langs = [l.strip() for l in allowed_langs if l.strip()] or ["*"]

        member = Actor(
            actor_id=clean_actor,
            display_name=display_name.strip() or clean_actor.split("@")[0],
            roles=clean_roles,
            allowed_langs=clean_langs,
            can_delegate=can_delegate,
        )
        self.book.grant_role(member)
        self.book.save_local()
        if auto_commit:
            self.book.commit(f"Update permissions for {clean_actor}")
        self.refresh()
        for idx, m in enumerate(self.state.members):
            if m.actor_id == clean_actor:
                self.state.selected_index = idx
                break
        self.state.status_message = f"Roles saved for '{clean_actor}'"
        return self.state

    def remove_member(self, target_actor_id: str, *, auto_commit: bool = True) -> GovernanceState:
        """Removes a member from `governance/team.json` (protects the last originator)."""
        if not self.state.can_manage_team:
            raise PermissionError(
                f"Actor '{self.book.actor_id}' cannot change team permissions."
            )
        current = self.book.get_actors()
        remaining = [m for m in current if m.actor_id != target_actor_id]
        if not any("originator" in m.roles for m in remaining):
            raise ValueError("The last 'originator' cannot be removed.")

        payload = json.dumps({"members": [asdict(m) for m in remaining]}, indent=2)
        self.book.write_text("governance/team.json", payload)
        if auto_commit:
            self.book.commit(f"Remove member {target_actor_id}")
        self.refresh()
        self.state.status_message = f"Member Removed: '{target_actor_id}'"
        return self.state

    # --- Symmetric `.book` peers (outbox recipient and upstream delta source in one) ---
    def upsert_peer(
            self,
            peer_node_id: str,
            endpoint: str = "",
            *,
            auto_register: bool = True,
    ) -> GovernanceState:
        """
        If you register a different `.book` copy as a symmetric peer:
        1. You get your own outbox track (`outbox/<peer_node_id>/`) with every commit.
        2. If `endpoint` (folder path or HTTP URL) is set, the sync will also retrieve deltas from that peer, and we will register ourselves there as a subscriber.
        """
        clean_id = peer_node_id.strip()
        clean_ep = endpoint.strip()
        if not clean_id:
            raise ValueError("The peer node ID cannot be empty.")
        if clean_id == self.book.node_id:
            raise ValueError("You cannot add your own node as a peer.")

        now = datetime.now(timezone.utc).isoformat()
        subs: list[dict] = self.book.manifest.setdefault("subscribers", [])
        subs = [s for s in subs if s.get("subscriber_id") != clean_id]
        subs.append(
            asdict(
                PeerSubscription(
                    subscriber_id=clean_id,
                    endpoint=clean_ep,
                    registered_at=now,
                )
            )
        )
        self.book.manifest["subscribers"] = subs
        (self.book.outbox_dir / clean_id).mkdir(parents=True, exist_ok=True)
        self.book._persist_workspace_to_book_zip(now)

        if clean_ep:
            transport = (
                HttpPeerTransport(clean_ep)
                if clean_ep.startswith(("http://", "https://"))
                else SharedFolderPeerTransport(Path(clean_ep).resolve())
            )
            self.book.attach_peer(self.book.book_id, transport, auto_register=auto_register)
            self.book.save_local()

        self.refresh()
        self.state.status_message = f"Peer '{clean_id}' saved."
        return self.state

    def remove_peer(self, peer_node_id: str) -> GovernanceState:
        subs = [
            s for s in self.book.manifest.get("subscribers", [])
            if s.get("subscriber_id") != peer_node_id
        ]
        self.book.manifest["subscribers"] = subs
        self.book._persist_workspace_to_book_zip(datetime.now(timezone.utc).isoformat())
        self.book.save_local()
        self.refresh()
        self.state.status_message = f"Peer '{peer_node_id}' removed."
        return self.state

    def commit_and_sync(self, message: str = "Update governance permissions") -> GovernanceState:
        delta = self.book.commit(message=message)
        applied = self.book.sync_now()
        self.refresh()
        self.state.status_message = (
            f"Committed ({'enqueued' if delta else 'No changes'}), "
            f"synced {len(applied)} Delta(s)."
        )
        return self.state

    def invite_member_and_export(
        self,
        *,
        actor_id: str,
        display_name: str,
        roles: list[str],
        allowed_langs: list[str],
        can_delegate: bool = False,
        inviter_endpoint: str = "",
        export_dir: Path | None = None,
    ) -> Path:
        """
        1:1 Invitation & Delegation Workflow:
        1. Adds the new member to `governance/team.json`.
        2. Register their 1:1 queue (`actor_id` == `node_id`) in `manifest.json['subscribers']`.
        3. Export a ready-to-send copy of `<book_id>_for_<recipient>.book` for email delivery,
           in which the inviter is already listed as a symmetric sync partner.
        """
        clean_actor = actor_id.strip()
        if not clean_actor:
            raise ValueError("Invitee email / actor_id must not be empty.")
        clean_langs = [l.strip() for l in allowed_langs if l.strip()] or ["*"]

        # Delegation Check: The originator can do anything; delegates may only use their authorized languages
        inviter = next(
            (m for m in self.book.get_actors() if m.actor_id == self.book.actor_id),
            None,
        )
        is_originator = bool(inviter and "originator" in inviter.roles)
        if not is_originator:
            if not inviter or not inviter.can_delegate:
                raise PermissionError(
                    f"Actor '{self.book.actor_id}' does not have delegation permission (can_delegate)."
                )
            if "*" not in inviter.allowed_langs:
                forbidden = [l for l in clean_langs if l not in inviter.allowed_langs]
                if forbidden:
                    raise PermissionError(
                        f"Delegation is only permitted for your allowed languages {inviter.allowed_langs} (not {forbidden})."
                    )


        # 1. Rolle speichern & committen
        self.upsert_member(
            actor_id=clean_actor,
            display_name=display_name,
            roles=roles,
            allowed_langs=clean_langs,
            can_delegate=can_delegate,
            auto_commit=False,
        )
        # 2. Create a 1:1 outbox queue for the invitee
        self.upsert_peer(peer_node_id=clean_actor, endpoint="", auto_register=False)
        self.book.commit(f"Invite {clean_actor} ({', '.join(roles)})")

        # 3. Build a `.book` copy ready for shipment for the recipient
        target_folder = export_dir or (self.book.book_path.parent / "invites")
        target_folder.mkdir(parents=True, exist_ok=True)
        safe_recipient = clean_actor.replace("@", "_at_").replace(".", "_")
        invite_book_path = target_folder / f"{self.book.book_id}_for_{safe_recipient}.book"

        src_storage = ContainerStorage(
            self.book.book_path, codec=self.book.codec
        )
        dst_storage = ContainerStorage(invite_book_path, codec=self.book.codec)

        with tempfile.TemporaryDirectory(prefix="bookflow_invite_") as tmp:
          stage = Path(tmp) / "pkg"
          src_storage.extract_to_dir(
              stage,
              context={"book_id": self.book.book_id, "node_id": clean_actor},
          )

          # Leere alte lokale Queues des Senders im Export-Paket
          for q_sub in ("inbox", "outbox"):
            q_dir = stage / ".queue" / q_sub
            if q_dir.exists():
              shutil.rmtree(q_dir)
            q_dir.mkdir(parents=True, exist_ok=True)

          # Preconfigure the manifest for the recipient (1:1 Identity + Inviter as Peer)
          manifest_file = stage / "manifest.json"
          manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
          manifest["node_id"] = clean_actor
          manifest["default_actor_id"] = clean_actor
          manifest["invited_by"] = self.book.actor_id
          manifest["subscribers"] = [
              {
                  "subscriber_id": self.book.actor_id,
                  "endpoint": inviter_endpoint.strip(),
                  "registered_at": datetime.now(timezone.utc).isoformat(),
              }
          ]
          manifest_file.write_text(
              json.dumps(manifest, indent=2), encoding="utf-8"
          )

          dst_storage.save_from_dir(
              stage,
              context={
                  "book_id": self.book.book_id,
                  "recipient_node_id": clean_actor,
              },
          )

        self.refresh()
        self.state.status_message = f"Invitation created: {invite_book_path.name}"
        return invite_book_path

    def revoke_member(
        self,
        actor_id: str,
        *,
        reason: str = "",
        commit_and_sync: bool = True,
    ) -> GovernanceState:
        """
        Offboards `actor_id` from the book, cuts off their outgoing delta queue,
        and optionally commits & syncs the revocation to all remaining team peers.
        """
        rec = self.book.revoke_actor(
            actor_id,
            by_actor_id=self.book.actor_id,
            reason=reason,
        )
        if commit_and_sync:
            self.book.commit(f"Revoke access for {rec.actor_id}")
            self.book.sync_now()
        else:
            self.book.save_local()
        self.refresh()
        self.state.status_message = f"Revoked access for '{rec.actor_id}'."
        return self.state

    def can_edit_config(self) -> bool:
        return self.book.can_actor_modify(self.book.actor_id, "config.yaml")

    def load_config_yaml(self) -> str:
        cfg_path = self.book.workspace_dir / "config.yaml"
        if not cfg_path.is_file():
            return ""
        return self.book.read_text("config.yaml")

    def save_config_yaml(self, content: str) -> GovernanceState:
      if not self.can_edit_config():
        raise PermissionError(
            f"Actor '{self.book.actor_id}' is not permitted to modify"
            " 'config.yaml'."
        )
      # Validiert Syntax UND BookConfig-Pflichtstruktur (project.source_lang etc.)
      BookConfig.from_yaml_text(content)
      self.book.write_text("config.yaml", content, actor_id=self.book.actor_id)
      self.book.save_local()
      self.state.status_message = "Saved config.yaml"
      return self.refresh()
