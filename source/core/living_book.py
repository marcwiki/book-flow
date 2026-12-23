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

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import shutil
import tempfile
import uuid
import zipfile

from source.core.fulfillment import WatermarkInfo

from source.core.builders.typst_builder import (
    BuildJob,
    build_pdf_format,
    build_pod_format,
    build_typst_sources_format,
)



def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(data: bytes) -> str:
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


class PeerTransport:
    """Abstract transport interface for pulling/dequeuing from a fellow peer's outbox."""

    def register_consumer(self, book_id: str, subscriber_id: str, endpoint: str = "") -> None:
        raise NotImplementedError

    def pull_and_dequeue(self, book_id: str, subscriber_id: str, dest_inbox_dir: Path) -> list[Path]:
        raise NotImplementedError


class SharedFolderPeerTransport(PeerTransport):
    """
    Zero-config transport over a shared folder, LAN share, or local test directory.
    Expects peer root containing `<book_id>.book` and `<book_id>.queue/outbox/<subscriber_id>/`.
    """

    def __init__(self, peer_root: Path) -> None:
        self.peer_root = Path(peer_root)

    def register_consumer(self, book_id: str, subscriber_id: str, endpoint: str = "") -> None:
        peer_book_path = self.peer_root / f"{book_id}.book"
        if not peer_book_path.is_file():
            raise FileNotFoundError(f"Fellow book not found at {peer_book_path}")

        # Update peer's manifest subscribers list and ensure outbox lane exists
        with tempfile.TemporaryDirectory(prefix="bf_reg_") as tmp_dir:
            tmp_path = Path(tmp_dir)
            with zipfile.ZipFile(peer_book_path, "r") as zf:
                zf.extractall(tmp_path)

            manifest_path = tmp_path / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            subs: list[dict] = manifest.setdefault("subscribers", [])
            if not any(s.get("subscriber_id") == subscriber_id for s in subs):
                subs.append(
                    asdict(
                        PeerSubscription(
                            subscriber_id=subscriber_id,
                            endpoint=endpoint,
                            registered_at=_utc_now(),
                        )
                    )
                )
                manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                _write_zip_atomic(tmp_path, peer_book_path)

        outbox_lane = self.peer_root / f"{book_id}.queue" / "outbox" / subscriber_id
        outbox_lane.mkdir(parents=True, exist_ok=True)

    def pull_and_dequeue(self, book_id: str, subscriber_id: str, dest_inbox_dir: Path) -> list[Path]:
        outbox_lane = self.peer_root / f"{book_id}.queue" / "outbox" / subscriber_id
        if not outbox_lane.is_dir():
            return []

        dest_inbox_dir.mkdir(parents=True, exist_ok=True)
        pulled: list[Path] = []
        for pkt in sorted(outbox_lane.glob("*.zip")):
            target = dest_inbox_dir / pkt.name
            shutil.copy2(pkt, target)
            pkt.unlink()  # Explicit dequeue from fellow peer's outbox
            pulled.append(target)
        return pulled


def _write_zip_atomic(source_dir: Path, target_zip: Path) -> None:
    """Atomically writes all contents of `source_dir` into `target_zip`."""
    target_zip.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_book_", suffix=".zip", dir=str(target_zip.parent))
    tmp_zip = Path(tmp_name)
    try:
        import os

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


class BookContainer:
    """Packs traditional directory-based books into a self-contained `.book` archive."""

    @staticmethod
    def pack_from_directory(
        book_dir: Path,
        out_book_path: Path,
        *,
        typst_lib_dir: Path | None = None,
        series_id: str = "",
        team: list[TeamMember] | None = None,
    ) -> Path:
        book_dir = Path(book_dir).resolve()
        out_book_path = Path(out_book_path).resolve()
        book_id = book_dir.name
        now = _utc_now()

        with tempfile.TemporaryDirectory(prefix="bf_pack_") as tmp_dir:
            stage = Path(tmp_dir)
            (stage / "governance").mkdir(parents=True)
            (stage / "typst" / "lib").mkdir(parents=True)
            (stage / "i18n").mkdir(parents=True)

            # Copy config.yaml
            cfg_file = book_dir / "config.yaml"
            if cfg_file.is_file():
                shutil.copy2(cfg_file, stage / "config.yaml")

            # Copy source Typst directories (src_*) and images/
            for child in book_dir.iterdir():
                if child.is_dir() and child.name.startswith("src_"):
                    shutil.copytree(child, stage / "typst" / child.name, dirs_exist_ok=True)
                elif child.is_dir() and child.name == "images":
                    shutil.copytree(child, stage / "typst" / "images", dirs_exist_ok=True)
                elif child.is_dir() and child.name == "i18n":
                    shutil.copytree(child, stage / "i18n", dirs_exist_ok=True)

            # Bundle self-contained Typst library macros
            if typst_lib_dir and Path(typst_lib_dir).is_dir():
                for typ in Path(typst_lib_dir).glob("*.typ"):
                    shutil.copy2(typ, stage / "typst" / "lib" / typ.name)

            # Write governance/team.json
            team_members = team or [
                TeamMember(
                    actor_id="originator@local",
                    display_name="Originator",
                    roles=["originator", "author", "translator", "editor", "publisher"],
                    allowed_langs=["*"],
                    can_delegate=True,
                )
            ]
            (stage / "governance" / "team.json").write_text(
                json.dumps({"members": [asdict(m) for m in team_members]}, indent=2),
                encoding="utf-8",
            )

            # Compute initial file hashes for manifest.json
            file_hashes: dict[str, dict[str, str]] = {}
            for fp in sorted(stage.rglob("*")):
                if fp.is_file():
                    rel = fp.relative_to(stage).as_posix()
                    file_hashes[rel] = {
                        "sha256": _sha256_bytes(fp.read_bytes()),
                        "updated_at": now,
                        "updated_by": "pack",
                    }

            manifest = {
                "format_version": 1,
                "book_id": book_id,
                "series_id": series_id or book_id,
                "updated_at": now,
                "subscribers": [],
                "files": file_hashes,
            }
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            _write_zip_atomic(stage, out_book_path)

        return out_book_path

    @classmethod
    def create_new_book(
        cls,
        title: str,
        *,
        out_path: Path,
        originator_name: str,
        originator_email: str,
        source_lang: str = "de",
        roles: list[str] | None = None,
        book_id: str | None = None,
        series_id: str = "",
        typst_lib_dir: Path | None = None,
    ) -> Path:
        """
        Gründet ein brandneues, sofort kompilierbares `.book`-Archiv aus einem Titel
        und den Angaben des Originators (1:1-Kopplung von `actor_id` und `node_id`).
        """
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Buchtitel darf nicht leer sein.")
        clean_email = originator_email.strip()
        if not clean_email:
            raise ValueError("E-Mail des Originators darf nicht leer sein.")

        slug = re.sub(r"[^a-z0-9]+", "_", clean_title.lower()).strip("_") or "neues_buch"
        resolved_book_id = book_id or slug
        resolved_roles = roles or ["originator", "author", "publisher"]
        if "originator" not in resolved_roles:
            resolved_roles = ["originator", *resolved_roles]

        out_path = Path(out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(prefix="bookflow_new_") as tmp:
            stage = Path(tmp) / resolved_book_id
            src_dir = stage / f"src_{source_lang}"
            src_dir.mkdir(parents=True, exist_ok=True)

            # Standard-Typst-Bibliothek mitpacken (falls vorhanden)
            default_lib = typst_lib_dir or (
                Path(__file__).resolve().parents[1] / "assets" / "typst"
            )
            if default_lib.is_dir():
                shutil.copytree(default_lib, stage / "lib", dirs_exist_ok=True)

            # config.yaml mit Metadaten & Originator
            safe_title = clean_title.replace('"', '\\"')
            safe_author = (originator_name.strip() or clean_email.split("@")[0]).replace('"', '\\"')
            (stage / "config.yaml").write_text(
                f'book_id: "{resolved_book_id}"\n'
                f'title: "{safe_title}"\n'
                f'author: "{safe_author}"\n'
                f'source_lang: "{source_lang}"\n'
                "price_cents: 2900\n"
                'currency: "CHF"\n',
                encoding="utf-8",
            )

            # Einstiegs-Manuskript (`main.typ` + erstes Kapitel)
            (src_dir / "main.typ").write_text(
                '#include "01_kapitel.typ"\n',
                encoding="utf-8",
            )
            (src_dir / "01_kapitel.typ").write_text(
                f"= {clean_title} <sec_title>\n\n"
                "Hier beginnt dein neues Buch. <p_intro>\n",
                encoding="utf-8",
            )

            team = [
                TeamMember(
                    actor_id=clean_email,
                    display_name=originator_name.strip() or clean_email.split("@")[0],
                    roles=resolved_roles,
                    allowed_langs=[source_lang, "*"] if "originator" in resolved_roles else [source_lang],
                    can_delegate=True,
                )
            ]

            return cls.pack_from_directory(
                stage,
                out_path,
                series_id=series_id,
                team=team,
            )



class LivingBook:
    """
    Active runtime representation of a `.book` archive.
    Tracks file states, ingests inbox deltas on startup/demand, produces outbox deltas
    on commit, and renders self-contained deliverables.
    """

    def __init__(
        self,
        book_path: Path,
        *,
        node_id: str,
        actor_id: str,
        queue_dir: Path | None = None,
        workspace_dir: Path | None = None,
    ) -> None:
        self.book_path = Path(book_path).resolve()
        self.node_id = node_id
        self.actor_id = actor_id
        self.queue_dir = (
            Path(queue_dir).resolve()
            if queue_dir
            else self.book_path.parent / f"{self.book_path.stem}.queue"
        )
        self.outbox_dir = self.queue_dir / "outbox"
        self.inbox_dir = self.queue_dir / "inbox"
        self.archive_dir = self.queue_dir / "archive"
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)

        self._owns_temp_ws = workspace_dir is None
        self._temp_ws_obj = (
            tempfile.TemporaryDirectory(prefix=f"living_{self.book_path.stem}_")
            if workspace_dir is None
            else None
        )
        self.workspace_dir = (
            Path(self._temp_ws_obj.name) if self._temp_ws_obj else Path(workspace_dir).resolve()
        )
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

        self.manifest: dict = {}
        self.records: dict[str, WorkspaceFileRecord] = {}
        self.deleted_paths: set[str] = set()
        self.conflicts: list[str] = []
        self._peers: list[tuple[str, PeerTransport]] = []

    def close(self) -> None:
        if self._temp_ws_obj is not None:
            self._temp_ws_obj.cleanup()
            self._temp_ws_obj = None

    def __enter__(self) -> LivingBook:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    @property
    def book_id(self) -> str:
        return str(self.manifest.get("book_id", self.book_path.stem))

    @property
    def series_id(self) -> str:
        return str(self.manifest.get("series_id", self.book_id))

    def attach_peer(self, fellow_book_id: str, transport: PeerTransport, auto_register: bool = True) -> None:
        """Connects a fellow `.book` peer and registers this node as an outbox consumer."""
        self._peers.append((fellow_book_id, transport))
        if auto_register:
            transport.register_consumer(fellow_book_id, subscriber_id=self.node_id)

    def startup(self, online: bool = True) -> list[str]:
        """
        Startup lifecycle:
        1. Read the `.book` ZIP into the active workspace (`state = 'loaded'`).
        2. If online, pull & dequeue deltas from registered fellow outboxes into `inbox/`.
        3. Consume all queued `inbox/` deltas and update the `.book` ZIP if changes arrived.
        """
        self._load_zip_into_workspace()

        if online:
            for fellow_id, transport in self._peers:
                transport.pull_and_dequeue(fellow_id, subscriber_id=self.node_id, dest_inbox_dir=self.inbox_dir)

        return self.consume_inbox()

    def _load_zip_into_workspace(self) -> None:
        if not self.book_path.is_file():
            raise FileNotFoundError(f".book archive not found: {self.book_path}")

        for item in self.workspace_dir.iterdir():
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()

        with zipfile.ZipFile(self.book_path, "r") as zf:
            zf.extractall(self.workspace_dir)

        manifest_path = self.workspace_dir / "manifest.json"
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        now = _utc_now()
        self.records.clear()
        self.deleted_paths.clear()

        files_meta: dict[str, dict] = self.manifest.get("files", {})
        for fp in sorted(self.workspace_dir.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(self.workspace_dir).as_posix()
                if rel == "manifest.json":
                    continue
                meta = files_meta.get(rel, {})
                self.records[rel] = WorkspaceFileRecord(
                    path=rel,
                    sha256=_sha256_bytes(fp.read_bytes()),
                    state="loaded",
                    loaded_at=now,
                    updated_at=meta.get("updated_at", now),
                    updated_by=meta.get("updated_by", ""),
                )

    def get_team_members(self) -> list[TeamMember]:
        team_file = self.workspace_dir / "governance" / "team.json"
        if not team_file.is_file():
            return []
        raw = json.loads(team_file.read_text(encoding="utf-8"))
        return [TeamMember(**m) for m in raw.get("members", [])]

    def can_actor_modify(self, actor_id: str, rel_path: str) -> bool:
        """Verifies whether `actor_id` has governance rights to modify `rel_path`."""
        members = {m.actor_id: m for m in self.get_team_members()}
        member = members.get(actor_id)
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

    def read_text(self, rel_path: str) -> str:
        return (self.workspace_dir / rel_path).read_text(encoding="utf-8")

    def write_text(self, rel_path: str, content: str, actor_id: str | None = None) -> WorkspaceFileRecord:
        """Writes or updates a file in the active workspace and marks it `updated`."""
        who = actor_id or self.actor_id
        if not self.can_actor_modify(who, rel_path):
            raise PermissionError(f"Actor '{who}' is not permitted to modify '{rel_path}'.")

        target = self.workspace_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        raw_bytes = content.encode("utf-8")
        target.write_bytes(raw_bytes)

        now = _utc_now()
        digest = _sha256_bytes(raw_bytes)
        prev = self.records.get(rel_path)
        rec = WorkspaceFileRecord(
            path=rel_path,
            sha256=digest,
            state="updated",
            loaded_at=prev.loaded_at if prev else now,
            updated_at=now,
            updated_by=who,
        )
        self.records[rel_path] = rec
        self.deleted_paths.discard(rel_path)
        return rec

    def delete_file(self, rel_path: str, actor_id: str | None = None) -> None:
        who = actor_id or self.actor_id
        if not self.can_actor_modify(who, rel_path):
            raise PermissionError(f"Actor '{who}' is not permitted to delete '{rel_path}'.")

        target = self.workspace_dir / rel_path
        if target.exists():
            target.unlink()
        self.records.pop(rel_path, None)
        self.deleted_paths.add(rel_path)

    def grant_role(self, member: TeamMember, by_actor_id: str | None = None) -> None:
        """Updates `governance/team.json` and marks it `updated` for the next commit."""
        who = by_actor_id or self.actor_id
        if not self.can_actor_modify(who, "governance/team.json"):
            raise PermissionError(f"Actor '{who}' cannot modify book team permissions.")

        members = [m for m in self.get_team_members() if m.actor_id != member.actor_id]
        members.append(member)
        payload = json.dumps({"members": [asdict(m) for m in members]}, indent=2)
        self.write_text("governance/team.json", payload, actor_id=who)

    def commit(self, message: str = "Update book") -> Path | None:
        """
        Commit flow:
        1. Collect all `updated` and deleted files since last snapshot.
        2. Build a delta ZIP and enqueue copies into every registered subscriber's outbox lane
           ("enqueue and forget").
        3. Write the updated `.book` ZIP atomically and reset file states to `loaded`.
        """
        changed_records = [r for r in self.records.values() if r.state == "updated"]
        if not changed_records and not self.deleted_paths:
            return None

        now = _utc_now()
        base_hashes = {
            path: meta.get("sha256", "")
            for path, meta in self.manifest.get("files", {}).items()
        }

        changes: list[DeltaChange] = []
        for rec in changed_records:
            changes.append(
                DeltaChange(
                    op="upsert",
                    path=rec.path,
                    sha256=rec.sha256,
                    updated_at=rec.updated_at,
                    updated_by=rec.updated_by,
                )
            )
        for del_path in sorted(self.deleted_paths):
            changes.append(
                DeltaChange(
                    op="delete",
                    path=del_path,
                    updated_at=now,
                    updated_by=self.actor_id,
                )
            )

        delta_id = f"{int(datetime.now(timezone.utc).timestamp() * 1000)}_{self.node_id}_{uuid.uuid4().hex[:8]}"
        delta_manifest = DeltaManifest(
            delta_id=delta_id,
            book_id=self.book_id,
            series_id=self.series_id,
            author=self.actor_id,
            source_node_id=self.node_id,
            timestamp=now,
            message=message,
            base_hashes=base_hashes,
            changes=changes,
        )

        with tempfile.TemporaryDirectory(prefix="bf_delta_") as tmp_dir:
            d_stage = Path(tmp_dir)
            (d_stage / "delta_manifest.json").write_text(
                json.dumps(asdict(delta_manifest), indent=2), encoding="utf-8"
            )
            for rec in changed_records:
                dst = d_stage / "files" / rec.path
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.workspace_dir / rec.path, dst)

            if self.book_path.is_file():
                with zipfile.ZipFile(self.book_path, "r") as zf:
                    if "manifest.json" in zf.namelist():
                        disk_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                        self.manifest["subscribers"] = disk_manifest.get("subscribers", [])

                subscribers = [
                    s["subscriber_id"]
                    for s in self.manifest.get("subscribers", [])
                    if s.get("subscriber_id") and s["subscriber_id"] != self.node_id
                ]

                enqueued_sample: Path | None = None
                for sub_id in subscribers:
                    lane = self.outbox_dir / sub_id
                    lane.mkdir(parents=True, exist_ok=True)
                    out_zip = lane / f"delta_{delta_id}.zip"
                    _write_zip_atomic(d_stage, out_zip)
                    enqueued_sample = out_zip

                if not subscribers:
                    lane = self.outbox_dir / "_default"
                    lane.mkdir(parents=True, exist_ok=True)
                    out_zip = lane / f"delta_{delta_id}.zip"
                    _write_zip_atomic(d_stage, out_zip)
                    enqueued_sample = out_zip

            for rec in changed_records:
                rec.state = "loaded"
            self.deleted_paths.clear()
            self._persist_workspace_to_book_zip(now)
            return enqueued_sample

    def consume_inbox(self) -> list[str]:
        """
        Dequeues and applies all `.zip` delta packets currently in `inbox/` in chronological order.
        """
        packets = sorted(self.inbox_dir.glob("*.zip"))
        if not packets:
            return []

        applied_ids: list[str] = []
        now = _utc_now()

        for pkt in packets:
            with tempfile.TemporaryDirectory(prefix="bf_in_") as tmp_dir:
                in_stage = Path(tmp_dir)
                with zipfile.ZipFile(pkt, "r") as zf:
                    zf.extractall(in_stage)

                dm_path = in_stage / "delta_manifest.json"
                if not dm_path.is_file():
                    continue
                dm = json.loads(dm_path.read_text(encoding="utf-8"))
                sender = str(dm.get("author", ""))
                base_hashes: dict[str, str] = dm.get("base_hashes", {})

                for ch in dm.get("changes", []):
                    rel_path = ch["path"]
                    op = ch["op"]
                    if not self.can_actor_modify(sender, rel_path):
                        raise PermissionError(
                            f"Rejected delta '{dm.get('delta_id')}': '{sender}' cannot modify '{rel_path}'."
                        )

                    local_rec = self.records.get(rel_path)
                    local_sha = local_rec.sha256 if local_rec else ""
                    expected_base = base_hashes.get(rel_path, "")

                    if op == "upsert":
                        incoming_file = in_stage / "files" / rel_path
                        if not incoming_file.is_file():
                            continue
                        raw_bytes = incoming_file.read_bytes()

                        if local_rec and local_sha != expected_base and local_sha != ch.get("sha256"):
                            safe_actor = sender.replace("@", "_at_").replace("/", "_")
                            conflict_rel = f"{rel_path}.conflict.{safe_actor}"
                            conflict_dst = self.workspace_dir / conflict_rel
                            conflict_dst.parent.mkdir(parents=True, exist_ok=True)
                            conflict_dst.write_bytes(raw_bytes)
                            self.conflicts.append(conflict_rel)
                            self.records[conflict_rel] = WorkspaceFileRecord(
                                path=conflict_rel,
                                sha256=_sha256_bytes(raw_bytes),
                                state="remote_updated",
                                loaded_at=now,
                                updated_at=ch.get("updated_at", now),
                                updated_by=sender,
                            )
                        else:
                            dst = self.workspace_dir / rel_path
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            dst.write_bytes(raw_bytes)
                            self.records[rel_path] = WorkspaceFileRecord(
                                path=rel_path,
                                sha256=_sha256_bytes(raw_bytes),
                                state="remote_updated",
                                loaded_at=now,
                                updated_at=ch.get("updated_at", now),
                                updated_by=sender,
                            )

                    elif op == "delete":
                        target = self.workspace_dir / rel_path
                        if target.exists():
                            target.unlink()
                        self.records.pop(rel_path, None)

                applied_ids.append(str(dm.get("delta_id", pkt.stem)))

            shutil.move(str(pkt), str(self.archive_dir / pkt.name))

        if applied_ids:
            self._persist_workspace_to_book_zip(now)

        return applied_ids

    def sync_now(self) -> list[str]:
        """Pulls & dequeues deltas from all connected fellow peers and consumes `inbox/`."""
        for fellow_id, transport in self._peers:
            transport.pull_and_dequeue(fellow_id, subscriber_id=self.node_id, dest_inbox_dir=self.inbox_dir)
        return self.consume_inbox()

    def _persist_workspace_to_book_zip(self, timestamp: str) -> None:
        files_meta: dict[str, dict[str, str]] = {}
        for rel, rec in sorted(self.records.items()):
            files_meta[rel] = {
                "sha256": rec.sha256,
                "updated_at": rec.updated_at,
                "updated_by": rec.updated_by,
            }

        self.manifest["updated_at"] = timestamp
        self.manifest["files"] = files_meta
        (self.workspace_dir / "manifest.json").write_text(
            json.dumps(self.manifest, indent=2), encoding="utf-8"
        )
        _write_zip_atomic(self.workspace_dir, self.book_path)

    def produce_deliverable(
        self,
        out_dir: Path,
        *,
        target_lang: str = "de",
        fmt: str = "pdf",
        watermark: WatermarkInfo | None = None,
    ) -> Path:
        """
        Self-contained deliverable producer: renders PDF or Typst sources directly
        from this `.book` archive (usable by a BookShop without any Typst knowledge).
        """
        out_dir = Path(out_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)

        src_dir = self.workspace_dir / "typst" / f"src_{target_lang}"
        if not src_dir.is_dir():
            candidates = sorted((self.workspace_dir / "typst").glob("src_*"))
            if not candidates:
                raise FileNotFoundError("No `typst/src_*` source directory found in .book archive.")
            src_dir = candidates[0]

        source_lang = src_dir.name.split("_")[-1]
        included_files = sorted(p.name for p in src_dir.glob("*.typ"))
        job = BuildJob(
            base_dir=self.workspace_dir / "typst",
            book_id=self.book_id,
            book_prefix=self.book_id,
            book_title=str(self.manifest.get("title", self.book_id)),
            source_lang=source_lang,
            target_lang=target_lang,
            included_typ_files=included_files,
            parsed_files={},
            get_trans=lambda _k, default="": default,
            meta={},
            toc_entries=[],
            label_to_stem={},
            master_css=self.workspace_dir / "typst" / "master.css",
            watermark=watermark,
            typst_source_dir=src_dir,
        )

        if fmt == "pdf":
            pdf_out = out_dir / f"{self.book_id}_{target_lang}.pdf"
            build_pdf_format(pdf_out, job)
            return pdf_out
        if fmt == "typst":
            typst_out = out_dir / f"{self.book_id}_{target_lang}_typst"
            build_typst_sources_format(typst_out, job)
            return typst_out
        raise ValueError(f"Unsupported deliverable format: {fmt}")

class HttpPeerTransport(PeerTransport):
    """
    HTTP/LAN transport for registering with a fellow Book-Flow node and pulling/dequeuing
    delta ZIPs over REST (`/api/peers/...`). Accepts an optional `client` (e.g. FastAPI TestClient).
    """

    def __init__(
        self,
        base_url: str,
        *,
        bearer_token: str | None = None,
        client: object | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.bearer_token = bearer_token
        self._injected_client = client
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        if self.bearer_token:
            return {"Authorization": f"Bearer {self.bearer_token}"}
        return {}

    def _get_client(self):
        if self._injected_client is not None:
            return self._injected_client, False
        import httpx

        return httpx.Client(base_url=self.base_url, timeout=self.timeout), True

    def register_consumer(self, book_id: str, subscriber_id: str, endpoint: str = "") -> None:
        client, should_close = self._get_client()
        try:
            res = client.post(
                f"{self.base_url}/api/peers/{book_id}/register",
                json={"subscriber_id": subscriber_id, "endpoint": endpoint},
                headers=self._headers(),
            )
            res.raise_for_status()
        finally:
            if should_close:
                client.close()

    def pull_and_dequeue(self, book_id: str, subscriber_id: str, dest_inbox_dir: Path) -> list[Path]:
        client, should_close = self._get_client()
        dest_inbox_dir.mkdir(parents=True, exist_ok=True)
        pulled: list[Path] = []
        try:
            list_res = client.get(
                f"{self.base_url}/api/peers/{book_id}/outbox/{subscriber_id}",
                headers=self._headers(),
            )
            list_res.raise_for_status()
            deltas: list[str] = list_res.json().get("deltas", [])

            for fname in deltas:
                dl_res = client.get(
                    f"{self.base_url}/api/peers/{book_id}/outbox/{subscriber_id}/{fname}",
                    headers=self._headers(),
                )
                dl_res.raise_for_status()
                target = dest_inbox_dir / fname
                target.write_bytes(dl_res.content)

                # Explicit HTTP dequeue once safely persisted in local inbox
                del_res = client.delete(
                    f"{self.base_url}/api/peers/{book_id}/outbox/{subscriber_id}/{fname}",
                    headers=self._headers(),
                )
                del_res.raise_for_status()
                pulled.append(target)
        finally:
            if should_close:
                client.close()
        return pulled
