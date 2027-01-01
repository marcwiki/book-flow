"""Domain-agnostic data models for containers, file tracking, deltas, and actors."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class WorkspaceFileRecord:
    path: str
    sha256: str
    state: str = "loaded"  # 'loaded' | 'updated' | 'remote_updated'
    loaded_at: str = ""
    updated_at: str = ""
    updated_by: str = ""


@dataclass
class Actor:
    """Generic container participant with roles and scoped permissions."""

    actor_id: str
    display_name: str
    roles: list[str]
    allowed_langs: list[str] = field(default_factory=lambda: ["*"])
    can_delegate: bool = False


@dataclass
class PeerSubscription:
    subscriber_id: str
    endpoint: str = ""  # Optional HTTP URL or shared directory path
    registered_at: str = ""


@dataclass
class DeltaChange:
    op: str  # 'upsert' | 'delete'
    path: str
    sha256: str = ""
    updated_at: str = ""
    updated_by: str = ""


@dataclass
class DeltaManifest:
    delta_id: str
    container_id: str
    series_id: str
    author: str
    source_node_id: str
    timestamp: str
    message: str
    base_hashes: dict[str, str]
    changes: list[DeltaChange]

    @property
    def book_id(self) -> str:
        """Backwards-compatible alias for domain code expecting `book_id`."""
        return self.container_id
