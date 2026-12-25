"""Framework-agnostic presenter for `.book` team permissions & subscriber queues."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from source.core.living_book import (
    HttpPeerTransport,
    LivingBook,
    PeerSubscription,
    SharedFolderPeerTransport,
    TeamMember,
)

from source.core.book.models import RevocationRecord

VALID_ROLES = ("originator", "author", "translator", "editor", "publisher")

@dataclass
class GovernanceState:
    book_id: str
    actor_id: str
    node_id: str
    can_manage_team: bool = False
    members: list[TeamMember] = field(default_factory=list)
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
            f"Governance '{self.book.book_id}' ({len(self.state.members)} Mitglieder, {len(self.state.peers)} Peers)"
        )
        return self.state

    def attach_saved_peers(self, *, auto_register: bool = False) -> None:
        """Verbindet alle in `manifest.json['subscribers']` gespeicherten Peers mit Endpoint."""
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
        self.state.members = self.book.get_team_members()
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

        # First-Run-Check: Wenn diese Kopie per Einladung kam (`invited_by`), aber der
        # Einladende noch keinen Sync-Endpoint besitzt, muss der Empfänger ihn konfigurieren.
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
        Schliesst den First-Run-Wizard beim Empfänger ab:
        - Hinterlegt den Sync-Endpoint (Ordnerpfad oder HTTP-URL) des Einladenden.
        - Verbindet den Peer, registriert den Empfänger dort als Subscriber und zieht sofort Deltas.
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
    def selected_member(self) -> TeamMember | None:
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
        """Fügt ein Teammitglied hinzu oder aktualisiert dessen Rollen & Sprachrechte."""
        clean_actor = actor_id.strip()
        if not clean_actor:
            raise ValueError("Actor-ID darf nicht leer sein.")
        clean_roles = [r.strip() for r in roles if r.strip() in VALID_ROLES]
        if not clean_roles:
            raise ValueError(f"Mindestens eine gültige Rolle erforderlich: {VALID_ROLES}")
        clean_langs = [l.strip() for l in allowed_langs if l.strip()] or ["*"]

        member = TeamMember(
            actor_id=clean_actor,
            display_name=display_name.strip() or clean_actor.split("@")[0],
            roles=clean_roles,
            allowed_langs=clean_langs,
            can_delegate=can_delegate,
        )
        self.book.grant_role(member)
        if auto_commit:
            self.book.commit(f"Update permissions for {clean_actor}")
        self.refresh()
        for idx, m in enumerate(self.state.members):
            if m.actor_id == clean_actor:
                self.state.selected_index = idx
                break
        self.state.status_message = f"Rollen gespeichert für '{clean_actor}'"
        return self.state

    def remove_member(self, target_actor_id: str, *, auto_commit: bool = True) -> GovernanceState:
        """Entfernt ein Mitglied aus `governance/team.json` (schützt letzten Originator)."""
        if not self.state.can_manage_team:
            raise PermissionError(
                f"Actor '{self.book.actor_id}' darf Team-Berechtigungen nicht ändern."
            )
        current = self.book.get_team_members()
        remaining = [m for m in current if m.actor_id != target_actor_id]
        if not any("originator" in m.roles for m in remaining):
            raise ValueError("Der letzte 'originator' kann nicht entfernt werden.")

        payload = json.dumps({"members": [asdict(m) for m in remaining]}, indent=2)
        self.book.write_text("governance/team.json", payload)
        if auto_commit:
            self.book.commit(f"Remove member {target_actor_id}")
        self.refresh()
        self.state.status_message = f"Mitglied entfernt: '{target_actor_id}'"
        return self.state

    # --- Symmetrische `.book`-Peers (Outbox-Empfänger + Upstream-Delta-Quelle in einem) ---
    def upsert_peer(
            self,
            peer_node_id: str,
            endpoint: str = "",
            *,
            auto_register: bool = True,
    ) -> GovernanceState:
        """
        Registriert eine andere `.book`-Kopie als symmetrischen Peer:
        1. Bekommt bei jedem Commit eine eigene Outbox-Spur (`outbox/<peer_node_id>/`).
        2. Wenn `endpoint` (Ordnerpfad oder HTTP-URL) gesetzt ist, werden beim Sync auch
           Deltas von diesem Peer abgeholt und wir registrieren uns dort als Subscriber.
        """
        clean_id = peer_node_id.strip()
        clean_ep = endpoint.strip()
        if not clean_id:
            raise ValueError("Peer Node-ID darf nicht leer sein.")
        if clean_id == self.book.node_id:
            raise ValueError("Der eigene Knoten kann nicht als Peer hinzugefügt werden.")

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

        self.refresh()
        self.state.status_message = f"Peer '{clean_id}' gespeichert."
        return self.state

    def remove_peer(self, peer_node_id: str) -> GovernanceState:
        subs = [
            s for s in self.book.manifest.get("subscribers", [])
            if s.get("subscriber_id") != peer_node_id
        ]
        self.book.manifest["subscribers"] = subs
        self.book._persist_workspace_to_book_zip(datetime.now(timezone.utc).isoformat())
        self.refresh()
        self.state.status_message = f"Peer '{peer_node_id}' entfernt."
        return self.state

    def commit_and_sync(self, message: str = "Update governance permissions") -> GovernanceState:
        delta = self.book.commit(message=message)
        applied = self.book.sync_now()
        self.refresh()
        self.state.status_message = (
            f"Committed ({'enqueued' if delta else 'keine Änderungen'}), "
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
        1:1 Einladungs- & Delegations-Workflow:
        1. Trägt das neue Mitglied in `governance/team.json` ein.
        2. Registriert dessen 1:1-Queue (`actor_id` == `node_id`) in `manifest.json['subscribers']`.
        3. Exportiert eine versandfertige `<book_id>_for_<recipient>.book`-Kopie für den E-Mail-Versand,
           in der der Einladende bereits als symmetrischer Sync-Partner eingetragen ist.
        """
        clean_actor = actor_id.strip()
        if not clean_actor:
            raise ValueError("Invitee email / actor_id must not be empty.")
        clean_langs = [l.strip() for l in allowed_langs if l.strip()] or ["*"]

        # Delegations-Check: Originator darf alles; Delegierte nur ihre erlaubten Sprachen
        inviter = next(
            (m for m in self.book.get_team_members() if m.actor_id == self.book.actor_id),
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
        # 2. 1:1-Outbox-Queue für den Eingeladenen anlegen
        self.upsert_peer(peer_node_id=clean_actor, endpoint="", auto_register=False)
        self.book.commit(f"Invite {clean_actor} ({', '.join(roles)})")

        # 3. Versandfertige `.book`-Kopie für den Empfänger bauen
        target_folder = export_dir or (self.book.book_path.parent / "invites")
        target_folder.mkdir(parents=True, exist_ok=True)
        safe_recipient = clean_actor.replace("@", "_at_").replace(".", "_")
        invite_book_path = target_folder / f"{self.book.book_id}_for_{safe_recipient}.book"

        with tempfile.TemporaryDirectory(prefix="bookflow_invite_") as tmp:
            stage = Path(tmp) / "pkg"
            with zipfile.ZipFile(self.book.book_path, "r") as zf:
                zf.extractall(stage)

            # Leere alte lokale Queues des Senders im Export-Paket
            for q_sub in ("inbox", "outbox"):
                q_dir = stage / ".queue" / q_sub
                if q_dir.exists():
                    shutil.rmtree(q_dir)
                q_dir.mkdir(parents=True, exist_ok=True)

            # Manifest für den Empfänger vorkonfigurieren (1:1 Identity + Einladender als Peer)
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
            manifest_file.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            with zipfile.ZipFile(invite_book_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
                for fpath in sorted(stage.rglob("*")):
                    if fpath.is_file():
                        zout.write(fpath, fpath.relative_to(stage).as_posix())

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
        self.refresh()
        self.state.status_message = f"Revoked access for '{rec.actor_id}'."
        return self.state
