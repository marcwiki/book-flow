"""Domain-agnostic governance & RBAC policy interfaces for container runtimes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from source.core.container.models import Actor


@dataclass
class RevocationRecord:
    """Audit record proving that an actor was offboarded from a container."""

    actor_id: str
    revoked_at: str
    revoked_by: str
    previous_roles: list[str] = field(default_factory=list)
    reason: str = ""

class PermissionPolicy(Protocol):
    """Pluggable authorization policy injected into a generic ContainerRuntime."""
    @property
    def valid_roles(self) -> tuple[str, ...]:
        """Allowed role names (empty tuple means any non-empty role string is accepted)."""
        ...

    def can_modify(self, actors: list[Actor], actor_id: str, rel_path: str) -> bool:
        """Returns True if `actor_id` is allowed to write or delete `rel_path`."""
        ...

    def validate_revocation(self, actors: list[Actor], revoker_id: str, target_id: str) -> None:
        """Raises PermissionError or ValueError if `revoker_id` may not revoke `target_id`."""
        ...


class OpenPermissionPolicy:
    """Default permissive policy for non-book containers without custom path ACLs."""

    valid_roles: tuple[str, ...] = ()

    def can_modify(self, actors: list[Actor], actor_id: str, rel_path: str) -> bool:
        return any(a.actor_id == actor_id for a in actors)

    def validate_revocation(self, actors: list[Actor], revoker_id: str, target_id: str) -> None:
        by_id = {a.actor_id: a for a in actors}
        if revoker_id not in by_id:
            raise PermissionError(f"Actor '{revoker_id}' is not a member.")
        if target_id not in by_id:
            raise ValueError(f"Member '{target_id}' not found.")
