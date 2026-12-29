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

from source.core.book.models import (
    DeltaChange,
    DeltaManifest,
    PeerSubscription,
    RevocationRecord,
    TeamMember,
    WorkspaceFileRecord,
    build_actor_watermark,
    can_actor_produce_pod,
    can_actor_revoke,
    check_actor_permission,
    sha256_bytes as _sha256_bytes,
    utc_now as _utc_now,
    write_zip_atomic as _write_zip_atomic,
)

from source.core.book.transports import (
    HttpPeerTransport,
    PeerTransport,
    SharedFolderPeerTransport,
)

from source.core.book.container import BookContainer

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
        return check_actor_permission(self.get_team_members(), actor_id, rel_path)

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

    def write_bytes(self, rel_path: str, content: bytes, actor_id: str | None = None) -> WorkspaceFileRecord:
        """Writes or updates a binary file in the active workspace and marks it `updated`."""
        who = actor_id or self.actor_id
        if not self.can_actor_modify(who, rel_path):
            raise PermissionError(f"Actor '{who}' is not permitted to modify '{rel_path}'.")
        dst = self.workspace_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(content)
        rec = WorkspaceFileRecord(
            path=rel_path,
            sha256=_sha256_bytes(content),
            state="updated",
            updated_at=_utc_now(),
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
                revoked_ids = {r.actor_id for r in self.get_revoked_records()}
                merged_subs = {
                    s["subscriber_id"]: s
                    for s in self.manifest.get("subscribers", [])
                    if s.get("subscriber_id") and s["subscriber_id"] not in revoked_ids
                }
                with zipfile.ZipFile(self.book_path, "r") as zf:
                    if "manifest.json" in zf.namelist():
                        disk_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                        for s in disk_manifest.get("subscribers", []):
                            sub_id = s.get("subscriber_id")
                            if sub_id and sub_id not in revoked_ids and sub_id not in merged_subs:
                                merged_subs[sub_id] = s
                self.manifest["subscribers"] = list(merged_subs.values())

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

    def save_local(self) -> None:
        """
        Persists local workspace edits into the `.book` archive on disk WITHOUT
        emitting peer deltas or advancing committed `manifest.json` file hashes.
        """
        self._persist_workspace_to_book_zip(_utc_now(), update_manifest_hashes=False)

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

    def save_local(self) -> None:
        """
        Persists local workspace edits into the `.book` archive on disk WITHOUT
        emitting peer deltas or advancing committed `manifest.json` file hashes.
        """
        self._persist_workspace_to_book_zip(_utc_now(), update_manifest_hashes=False)

    def _persist_workspace_to_book_zip(
        self,
        timestamp: str,
        *,
        update_manifest_hashes: bool = True,
    ) -> None:
        if update_manifest_hashes:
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
        actor_id: str | None = None,
    ) -> Path:
        """
        Self-contained deliverable producer:
        - Enforces that only `publisher` or `originator` roles can generate `pod` deliverables.
        - Materializes translated Typst sources from bundled `i18n/target_<lang>/*.xlf` when needed.
        - Automatically watermarks every team member build with their `actor_id` unless an
          explicit buyer `WatermarkInfo` (e.g. from BookShop) is passed.
        """
        from source.core.gen_typst import render_typst_file
        from source.core.i18n_xliff import read_xliff_file
        from source.core.parser import parse_folder, resolve_block_translations
        from source.core.segmentation import SegmentationRule

        who = actor_id or self.actor_id
        members = self.get_team_members()

        if fmt == "pod" and not can_actor_produce_pod(members, who):
            raise PermissionError(
                f"Actor '{who}' is not permitted to generate Print-on-Demand ('pod') deliverables (publisher role required)."
            )

        effective_watermark = watermark or build_actor_watermark(members, who, self.book_id)

        out_dir = Path(out_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)

        cfg_data: dict = {}
        cfg_file = self.workspace_dir / "config.yaml"
        if cfg_file.is_file():
            import yaml
            cfg_data = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}

        # 1. Locate source language directory
        source_lang = str(
            cfg_data.get("source_lang")
            or (cfg_data.get("project") or {}).get("source_lang")
            or ""
        ).strip()
        if not source_lang:
            proj_src = str((cfg_data.get("project") or {}).get("source_dir", ""))
            if proj_src.startswith("src_"):
                source_lang = proj_src.removeprefix("src_")

        src_dir = self.workspace_dir / "typst" / f"src_{source_lang}" if source_lang else None
        if src_dir is None or not src_dir.is_dir():
            candidates = [
                d for d in sorted((self.workspace_dir / "typst").glob("src_*"))
                if (d / "main.typ").is_file()
            ]
            if not candidates:
                raise FileNotFoundError("No `typst/src_*` source directory with `main.typ` found in .book archive.")
            src_dir = candidates[0]
            source_lang = src_dir.name.removeprefix("src_")

        parsed_files = parse_folder(src_dir)
        seg_rules_raw = (cfg_data.get("segmentation") or {}).get(source_lang) or []
        rules = [
            SegmentationRule.from_dict(r)
            for r in seg_rules_raw
            if isinstance(r, dict) and "before" in r and "after" in r
        ] or None

        # 2. Load bundled XLIFF translations for `target_lang`
        raw_trans_by_stem: dict[str, dict[str, str]] = {}
        if target_lang != source_lang:
            xlf_dir = self.workspace_dir / "i18n" / f"target_{target_lang}"
            if xlf_dir.is_dir():
                suffix = f"_{target_lang}"
                for xlf_path in sorted(xlf_dir.glob("*.xlf")):
                    stem = xlf_path.stem
                    file_stem = stem[: -len(suffix)] if stem.endswith(suffix) else stem
                    units = read_xliff_file(xlf_path)
                    raw_trans_by_stem[file_stem] = {
                        u.segment_key: u.target_text
                        for u in units
                        if u.target_text
                    }

        def get_trans(stem: str) -> dict[str, str]:
            if target_lang == source_lang:
                return {}
            blocks = parsed_files.get(f"{stem}.typ", [])
            raw_map = raw_trans_by_stem.get(stem, {})
            if not raw_map:
                return {}
            return resolve_block_translations(blocks, raw_map, rules)

        # 3. Materialize `typst/src_<target_lang>/` when building a translated edition
        render_src_dir = src_dir
        if target_lang != source_lang:
            render_src_dir = self.workspace_dir / "typst" / f"src_{target_lang}"
            render_src_dir.mkdir(parents=True, exist_ok=True)
            for typ_file in sorted(src_dir.glob("*.typ")):
                blocks = parsed_files.get(typ_file.name, [])
                rendered = render_typst_file(
                    filename=typ_file.name,
                    blocks=blocks,
                    translations=get_trans(typ_file.stem),
                    source_lang=source_lang,
                    target_lang=target_lang,
                )
                (render_src_dir / typ_file.name).write_text(rendered, encoding="utf-8")

        included_files = sorted(p.name for p in render_src_dir.glob("*.typ"))
        job = BuildJob(
            base_dir=self.workspace_dir / "typst",
            book_id=self.book_id,
            book_prefix=self.book_id,
            book_title=str(cfg_data.get("title") or self.manifest.get("title", self.book_id)),
            source_lang=source_lang,
            target_lang=target_lang,
            included_typ_files=included_files,
            parsed_files=parsed_files,
            get_trans=get_trans,
            meta={},
            toc_entries=[],
            label_to_stem={},
            master_css=self.workspace_dir / "typst" / "master.css",
            watermark=effective_watermark,
            typst_source_dir=render_src_dir,
        )

        if fmt == "pdf":
            pdf_out = out_dir / f"{self.book_id}_{target_lang}.pdf"
            build_pdf_format(pdf_out, job)
            return pdf_out
        if fmt == "pod":
            pod_out = out_dir / f"{self.book_id}_{target_lang}_pod.pdf"
            build_pod_format(pod_out, job)
            return pod_out
        if fmt == "typst":
            typst_out = out_dir / f"{self.book_id}_{target_lang}_typst"
            build_typst_sources_format(typst_out, job)
            return typst_out
        raise ValueError(f"Unsupported deliverable format: {fmt}")

    def get_revoked_records(self) -> list[RevocationRecord]:
        rev_file = self.workspace_dir / "governance" / "revoked.json"
        if not rev_file.is_file():
            return []
        raw = json.loads(rev_file.read_text(encoding="utf-8"))
        return [RevocationRecord(**r) for r in raw.get("revoked", [])]

    def revoke_actor(
        self,
        target_actor_id: str,
        *,
        by_actor_id: str | None = None,
        reason: str = "",
    ) -> RevocationRecord:
        """
        Complete 1:1 offboarding of `target_actor_id`:
        1. Enforces revocation authority (`can_actor_revoke`).
        2. Removes the member from `governance/team.json` (blocking all future incoming deltas).
        3. Appends an audit entry to `governance/revoked.json`.
        4. Removes their 1:1 subscription from `manifest.json['subscribers']` and wipes
           their pending `outbox/<target_actor_id>/` lane so no further updates are sent.
        """
        who = by_actor_id or self.actor_id
        clean_target = target_actor_id.strip()
        members = self.get_team_members()
        can_actor_revoke(members, who, clean_target)

        target_member = next(m for m in members if m.actor_id == clean_target)
        remaining = [m for m in members if m.actor_id != clean_target]

        # 1. Update team.json (marked `updated` so remaining peers sync the revocation)
        self.write_text(
            "governance/team.json",
            json.dumps({"members": [asdict(m) for m in remaining]}, indent=2),
            actor_id=who,
        )

        # 2. Record audit trail in governance/revoked.json
        revoked_list = [r for r in self.get_revoked_records() if r.actor_id != clean_target]
        record = RevocationRecord(
            actor_id=clean_target,
            revoked_at=_utc_now(),
            revoked_by=who,
            previous_roles=list(target_member.roles),
            reason=reason.strip(),
        )
        revoked_list.append(record)
        self.write_text(
            "governance/revoked.json",
            json.dumps({"revoked": [asdict(r) for r in revoked_list]}, indent=2),
            actor_id=who,
        )

        # 3. Cut off outgoing sync lane (`subscribers` + `outbox/<target_actor_id>/`)
        self.manifest["subscribers"] = [
            s
            for s in self.manifest.get("subscribers", [])
            if s.get("subscriber_id") != clean_target
        ]
        lane = self.outbox_dir / clean_target
        if lane.is_dir():
            shutil.rmtree(lane, ignore_errors=True)

        return record
