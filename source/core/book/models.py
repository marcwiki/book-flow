"""Domain dataclasses, atomic ZIP utilities, and RBAC permission check for `.book`."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import tempfile
import zipfile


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


def check_actor_permission(members: list[TeamMember], actor_id: str, rel_path: str) -> bool:
    """Evaluates whether `actor_id` has governance rights to modify `rel_path`."""
    member = next((m for m in members if m.actor_id == actor_id), None)
    if not member:
        return False
    if "originator" in member.roles:
        return True
    if "translator" in member.roles:
        for lang in member.allowed_langs:
            if lang == "*" or rel_path.startswith(f"i18n/target_{lang}/"):
                return True
    if rel_path.startswith("governance/"):
        return member.can_delegate
    if rel_path.startswith("typst/"):
        return any(r in member.roles for r in ("author", "editor"))
    if rel_path.startswith("i18n/"):
        if not any(r in member.roles for r in ("translator", "editor")):
            return False
        if "*" in member.allowed_langs:
            return True
        parts = rel_path.split("/")
        if len(parts) >= 2 and parts[1] in member.allowed_langs:
            return True
        return False
    if rel_path == "config.yaml":
        return any(r in member.roles for r in ("publisher", "author"))
    return False
