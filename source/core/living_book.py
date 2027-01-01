"""
Self-contained `.book` archive format and LivingBook sync/runtime engine.

Architecture:
- A `.book` file is a portable ZIP archive containing `manifest.json`, `governance/team.json`,
  `typst/` sources + bundled `lib/` + `images/`, and `i18n/` XLIFF/TM files.
- Active workspace files track exact state (`loaded`, `updated`, `remote_updated`), SHA-256
  hashes, timestamps, and actor provenance.
- Sync uses durable file-level queues (`outbox/<subscriber_id>/` and `inbox/`):
  - Producers enqueue delta ZIPs into each registered subscriber's outbox lane and forget them.
  - Consumers register themselves with fellow peers, pull & dequeue deltas into `inbox/`,
    verify role permissions, merge fast-forward changes (or preserve `.conflict.<actor>` files),
    and atomically rewrite the `.book` archive.
"""

from __future__ import annotations
from pathlib import Path

from source.core.container import ArchiveCodec, ContainerRuntime
from source.core.fulfillment import WatermarkInfo

from source.core.book.container import BookContainer
from source.core.book.models import (
    DeltaChange,
    DeltaManifest,
    PeerSubscription,
    RevocationRecord,
    TeamMember,
    WorkspaceFileRecord,
)
from source.core.book.policy import BookPermissionPolicy
from source.core.container.policy import PermissionPolicy

from source.core.book.transports import (
    HttpPeerTransport,
    PeerTransport,
    SharedFolderPeerTransport,
)

__all__ = [
    "BookContainer",
    "DeltaChange",
    "DeltaManifest",
    "HttpPeerTransport",
    "LivingBook",
    "PeerSubscription",
    "PeerTransport",
    "RevocationRecord",
    "SharedFolderPeerTransport",
    "TeamMember",
    "WorkspaceFileRecord",
]

class LivingBook(ContainerRuntime):
    """Book-domain runtime specializing `ContainerRuntime` with `BookPermissionPolicy` and deliverables."""

    def __init__(
        self,
        book_path: Path,
        *,
        node_id: str,
        actor_id: str,
        queue_dir: Path | None = None,
        workspace_dir: Path | None = None,
        codec: ArchiveCodec | None = None,
        policy: PermissionPolicy | None = None,
    ) -> None:
        super().__init__(
            book_path,
            node_id=node_id,
            actor_id=actor_id,
            queue_dir=queue_dir,
            workspace_dir=workspace_dir,
            codec=codec,
            policy=policy or BookPermissionPolicy(),
        )

    @property
    def book_path(self) -> Path:
        return self.archive_path

    @property
    def book_id(self) -> str:
        return self.container_id

    def get_team_members(self) -> list[TeamMember]:
        return self.get_actors()

    def grant_role(self, member: TeamMember, by_actor_id: str | None = None) -> None:
        self.grant_actor(member, by_actor_id=by_actor_id)

    def produce_deliverable(self, out_dir: Path, *, target_lang: str = "de", fmt: str = "pdf", watermark: WatermarkInfo | None = None, actor_id: str | None = None) -> Path:
        from source.core.deliverables import render_book_deliverable
        return render_book_deliverable(self, out_dir, target_lang=target_lang, fmt=fmt, watermark=watermark, actor_id=actor_id)

    def produce_all_deliverables(self, out_dir: Path, *, watermark: WatermarkInfo | None = None, actor_id: str | None = None) -> list[Path]:
        from source.core.deliverables import render_book_bundle
        return render_book_bundle(self, out_dir, watermark=watermark, actor_id=actor_id)

    def _load_zip_into_workspace(self) -> None:
        """Backwards-compatible alias for `_load_archive_into_workspace`."""
        self._load_archive_into_workspace()

    def _persist_workspace_to_book_zip(
        self,
        timestamp: str,
        *,
        update_manifest_hashes: bool = True,
    ) -> None:
        """Backwards-compatible alias for `_persist_workspace_to_archive`."""
        self._persist_workspace_to_archive(
            timestamp, update_manifest_hashes=update_manifest_hashes
        )
