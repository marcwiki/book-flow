"""Domain dataclasses, atomic ZIP utilities, and RBAC permission check for `.book`."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import tempfile
import zipfile
from source.core.fulfillment import WatermarkInfo

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_zip_atomic(source_dir: Path, target_zip: Path) -> None:
    """Atomically writes all contents of `source_dir` into `target_zip`."""
    target_zip.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_book_", suffix=".zip", dir=str(target_zip.parent))
    tmp_zip = Path(tmp_name)
    try:
        os.close(fd)
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for file_path in sorted(source_dir.rglob("*")):
                if file_path.is_file():
                    rel = file_path.relative_to(source_dir).as_posix()
                    zf.write(file_path, arcname=rel)
        tmp_zip.replace(target_zip)
    finally:
        if tmp_zip.exists():
            tmp_zip.unlink(missing_ok=True)


@dataclass
class WorkspaceFileRecord:
    path: str
    sha256: str
    state: str = "loaded"  # 'loaded' | 'updated' | 'remote_updated'
    loaded_at: str = ""
    updated_at: str = ""
    updated_by: str = ""


@dataclass
class TeamMember:
    actor_id: str
    display_name: str
    roles: list[str]  # 'originator', 'author', 'translator', 'editor', 'publisher'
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
    book_id: str
    series_id: str
    author: str
    source_node_id: str
    timestamp: str
    message: str
    base_hashes: dict[str, str]
    changes: list[DeltaChange]

@dataclass
class RevocationRecord:
    actor_id: str
    revoked_at: str
    revoked_by: str
    previous_roles: list[str] = field(default_factory=list)
    reason: str = ""

def can_actor_revoke(members: list[TeamMember], revoker_id: str, target_id: str) -> None:
    """
    Validates whether `revoker_id` is authorized to offboard `target_id`.
    Raises `PermissionError` or `ValueError` if disallowed:
    - An `originator` cannot be revoked (root owner protection).
    - An `originator` can revoke any other team member (`author`, `publisher`, `translator`, `editor`, `reviewer`).
    - A delegating `publisher` (`can_delegate=True`) can only revoke non-root contributors
      (`translator`, `editor`, `reviewer`) within their own `allowed_langs`.
    """
    by_id = {m.actor_id: m for m in members}
    revoker = by_id.get(revoker_id)
    if not revoker:
        raise PermissionError(f"Actor '{revoker_id}' is not a team member.")

    target = by_id.get(target_id)
    if not target:
        raise ValueError(f"Member '{target_id}' is not in the team.")

    if "originator" in target.roles:
        raise PermissionError("An 'originator' cannot be revoked from their own book.")

    if "originator" in revoker.roles:
        return

    if not revoker.can_delegate:
        raise PermissionError(f"Actor '{revoker_id}' lacks delegation/revocation rights (`can_delegate`).")

    protected_roles = {"originator", "author", "publisher"}
    if any(r in protected_roles for r in target.roles):
        raise PermissionError(
            f"Only an 'originator' can revoke members with roles {sorted(protected_roles)}."
        )

    if "*" not in revoker.allowed_langs:
        forbidden = [lang for lang in target.allowed_langs if lang not in revoker.allowed_langs]
        if forbidden:
            raise PermissionError(
                f"You can only revoke contributors within your allowed languages {revoker.allowed_langs}."
            )

def check_actor_permission(members: list[TeamMember], actor_id: str, rel_path: str) -> bool:
    """Evaluates whether `actor_id` has governance rights to modify `rel_path`."""
    member = next((m for m in members if m.actor_id == actor_id), None)
    if not member:
        return False
    if rel_path == "review/comments.json":
        return True
    if "originator" in member.roles:
        return True
    if any(r in member.roles for r in ("translator", "translation_editor")):
        for lang in member.allowed_langs:
            if lang == "*" or rel_path.startswith(f"i18n/target_{lang}/"):
                return True
    if rel_path.startswith("governance/"):
        return member.can_delegate
    if rel_path.startswith("typst/"):
        return "author" in member.roles
    if rel_path.startswith("i18n/"):
        if not any(r in member.roles for r in ("translator", "translation_editor")):
            return False
        if "*" in member.allowed_langs:
            return True
        parts = rel_path.split("/")
        if len(parts) >= 2 and parts[1].removeprefix("target_") in member.allowed_langs:
            return True
        return False
    if rel_path == "config.yaml":
        return any(r in member.roles for r in ("originator", "publisher"))
    return False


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
