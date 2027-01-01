"""Book-domain models, RBAC permission checks, and watermarks for `.book`."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from source.core.book.policy import BookPermissionPolicy,can_actor_revoke,check_actor_permission

from source.core.container.models import (
    Actor,
    DeltaChange,
    DeltaManifest,
    PeerSubscription,
    WorkspaceFileRecord,
    sha256_bytes,
    utc_now,
)
from source.core.container.storage import ArchiveCodec
from source.core.fulfillment import WatermarkInfo

from source.core.container.policy import RevocationRecord

TeamMember = Actor


def write_zip_atomic(source_dir: Path, target_zip: Path) -> None:
    """Atomically writes all contents of `source_dir` into `target_zip`."""
    ArchiveCodec().pack_directory(source_dir, target_zip)

def can_actor_produce_pod(members: list[TeamMember], actor_id: str) -> bool:
    """Only `originator` or `publisher` roles may generate Print-on-Demand (`pod`) deliverables."""
    member = next((m for m in members if m.actor_id == actor_id), None)
    if not member:
        return False
    return any(r in member.roles for r in ("originator", "publisher"))

def build_actor_watermark(members: list[TeamMember], actor_id: str, book_id: str) -> WatermarkInfo:
    """Builds a mandatory internal provenance watermark identifying the team member rendering a build."""
    member = next((m for m in members if m.actor_id == actor_id), None)
    label = f"{member.display_name} <{actor_id}>" if member else actor_id
    wm = WatermarkInfo.from_raw(f"INTERNAL COPY — {label}|ACTOR-{book_id}-{actor_id}")
    assert wm is not None
    return wm

@dataclass
class ReviewComment:
    id: str
    scope: str          # "source" | "translation"
    lang: str           # e.g. "de", "en", "ru"
    anchor: str         # block label or segment_key (e.g. "blk_a6527392ff91")
    actor_id: str       # foreign key into governance/team.json
    body: str
    status: str = "open"  # "open" | "resolved"
    created_at: str = ""

def can_actor_comment(
    members: list[TeamMember],
    actor_id: str,
    *,
    scope: str,
    lang: str,
) -> None:
    """
    Validates whether `actor_id` may post review comments for `scope` ('source' | 'translation')
    and `lang`. Raises `PermissionError` if disallowed.
    """
    member = next((m for m in members if m.actor_id == actor_id), None)
    if not member:
        raise PermissionError(f"Actor '{actor_id}' is not a team member.")

    if "originator" in member.roles:
        return

    if scope == "source":
        if not ({"author", "source_editor"} & set(member.roles)):
            raise PermissionError(
                f"Actor '{actor_id}' needs 'source_editor' or 'author' role to comment on source text."
            )
        return

    if scope == "translation":
        if not ({"translator", "translation_editor"} & set(member.roles)):
            raise PermissionError(
                f"Actor '{actor_id}' needs 'translation_editor' or 'translator' role to comment on translations."
            )
        if "*" not in member.allowed_langs and lang not in member.allowed_langs:
            raise PermissionError(
                f"Actor '{actor_id}' is not permitted for language '{lang}' (allowed: {member.allowed_langs})."
            )
        return

    raise ValueError(f"Unsupported review scope: {scope}")
