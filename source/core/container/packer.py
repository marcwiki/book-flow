"""Domain-agnostic container packaging (manifest generation, SHA-256 hashing, and sealing)."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import shutil
import tempfile

from source.core.container.models import Actor, sha256_bytes, utc_now
from source.core.container.storage import ArchiveCodec, ContainerStorage


class ContainerPacker:
    """Packs a prepared staging directory into a sealed container archive with `manifest.json`."""

    def __init__(self, codec: ArchiveCodec | None = None) -> None:
        self.codec = codec or ArchiveCodec()

    def pack_staged_directory(
        self,
        staged_dir: Path,
        out_archive_path: Path,
        *,
        container_id: str,
        series_id: str = "",
        actors: list[Actor] | None = None,
        extra_manifest_fields: dict[str, object] | None = None,
        updated_by: str = "pack",
    ) -> Path:
        """
        Ensures `governance/team.json` exists, computes SHA-256 hashes for all files,
        writes `manifest.json`, and atomically seals `staged_dir` via `ContainerStorage`.
        """
        staged_dir = Path(staged_dir).resolve()
        out_archive_path = Path(out_archive_path).resolve()
        now = utc_now()

        with tempfile.TemporaryDirectory(prefix="bf_cpack_") as tmp_dir:
            stage = Path(tmp_dir)
            shutil.copytree(staged_dir, stage, dirs_exist_ok=True)
            (stage / "governance").mkdir(parents=True, exist_ok=True)

            team_file = stage / "governance" / "team.json"
            if actors is not None or not team_file.is_file():
                members = actors or [
                    Actor(
                        actor_id="originator@local",
                        display_name="Originator",
                        roles=["originator"],
                        allowed_langs=["*"],
                        can_delegate=True,
                    )
                ]
                team_file.write_text(
                    json.dumps({"members": [asdict(m) for m in members]}, indent=2),
                    encoding="utf-8",
                )

            file_hashes: dict[str, dict[str, str]] = {}
            for fp in sorted(stage.rglob("*")):
                if fp.is_file():
                    rel = fp.relative_to(stage).as_posix()
                    file_hashes[rel] = {
                        "sha256": sha256_bytes(fp.read_bytes()),
                        "updated_at": now,
                        "updated_by": updated_by,
                    }

            manifest: dict[str, object] = {
                "format_version": 1,
                "container_id": container_id,
                "book_id": container_id,
                "series_id": series_id or container_id,
                "updated_at": now,
                "subscribers": [],
                "files": file_hashes,
            }
            if extra_manifest_fields:
                manifest.update(extra_manifest_fields)

            (stage / "manifest.json").write_text(
                json.dumps(manifest, indent=2), encoding="utf-8"
            )

            storage = ContainerStorage(out_archive_path, codec=self.codec)
            storage.save_from_dir(
                stage, context={"container_id": container_id}
            )

        return out_archive_path
