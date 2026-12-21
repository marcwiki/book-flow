"""Framework-agnostic presenter for `.book` team permissions & subscriber queues."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path

from source.core.living_book import (
    HttpPeerTransport,
    LivingBook,
    PeerSubscription,
    SharedFolderPeerTransport,
    TeamMember,
)

VALID_ROLES = ("originator", "author", "translator", "editor", "publisher")

@dataclass
class GovernanceState:
    book_id: str
    actor_id: str
    node_id: str
    can_manage_team: bool = False
    members: list[TeamMember] = field(default_factory=list)
    peers: list[PeerSubscription] = field(default_factory=list)  # Symmetrisch: Outbox-Empfänger + Upstream-Quelle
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
        self.state.peers = [
            PeerSubscription(
                subscriber_id=s.get("subscriber_id", ""),
                endpoint=s.get("endpoint", ""),
                registered_at=s.get("registered_at", ""),
            )
            for s in self.book.manifest.get("subscribers", [])
            if s.get("subscriber_id")
        ]
        if self.state.members:
            self.state.selected_index = max(
                0, min(self.state.selected_index, len(self.state.members) - 1)
            )
        else:
            self.state.selected_index = 0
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
