"""Domain-agnostic container storage & archive codec with pluggable Envelope (Layer 3)."""

from __future__ import annotations

from dataclasses import dataclass
import io
import os
import json
from pathlib import Path
import tempfile
from typing import Protocol
import zipfile


class EnvelopeProtocol(Protocol):
    """Interface for Layer 3 payload sealing/opening (e.g., PlainEnvelope or CryptoEnvelope)."""

    def seal(self, payload: bytes, *, context: dict[str, str] | None = None) -> bytes:
        ...

    def open(self, blob: bytes, *, context: dict[str, str] | None = None) -> bytes:
        ...


class PlainEnvelope:
    """Transparent pass-through envelope producing standard readable ZIP archives."""

    def seal(self, payload: bytes, *, context: dict[str, str] | None = None) -> bytes:
        return payload

    def open(self, blob: bytes, *, context: dict[str, str] | None = None) -> bytes:
        return blob


@dataclass(frozen=True)
class ArchiveCodec:
    """Packs and unpacks directories or entry maps via a pluggable EnvelopeProtocol."""

    envelope: EnvelopeProtocol = PlainEnvelope()

    def pack_directory(
        self,
        source_dir: Path,
        target_archive: Path,
        *,
        context: dict[str, str] | None = None,
    ) -> Path:
        target_archive = Path(target_archive)
        target_archive.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp_raw_name = tempfile.mkstemp(prefix=".tmp_raw_", suffix=".zip")
        tmp_raw = Path(tmp_raw_name)
        try:
            os.close(fd)
            with zipfile.ZipFile(tmp_raw, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for file_path in sorted(source_dir.rglob("*")):
                    if file_path.is_file():
                        rel = file_path.relative_to(source_dir).as_posix()
                        zf.write(file_path, arcname=rel)

            sealed_bytes = self.envelope.seal(tmp_raw.read_bytes(), context=context)
            self._write_bytes_atomic(target_archive, sealed_bytes)
            return target_archive
        finally:
            if tmp_raw.exists():
                tmp_raw.unlink(missing_ok=True)

    def unpack_to_directory(
        self,
        archive_path: Path,
        dest_dir: Path,
        *,
        context: dict[str, str] | None = None,
    ) -> None:
        raw_zip_bytes = self.envelope.open(Path(archive_path).read_bytes(), context=context)
        dest_dir.mkdir(parents=True, exist_ok=True)

        fd, tmp_raw_name = tempfile.mkstemp(prefix=".tmp_unpack_", suffix=".zip")
        tmp_raw = Path(tmp_raw_name)
        try:
            os.close(fd)
            tmp_raw.write_bytes(raw_zip_bytes)
            with zipfile.ZipFile(tmp_raw, "r") as zf:
                zf.extractall(dest_dir)
        finally:
            if tmp_raw.exists():
                tmp_raw.unlink(missing_ok=True)

    def pack_entries(
        self,
        entries: dict[str, bytes],
        target_archive: Path,
        *,
        context: dict[str, str] | None = None,
    ) -> Path:
        """Packs an in-memory `{rel_path: bytes}` mapping atomically into `target_archive`."""
        target_archive = Path(target_archive)
        target_archive.parent.mkdir(parents=True, exist_ok=True)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel_path in sorted(entries.keys()):
                zf.writestr(rel_path, entries[rel_path])

        sealed_bytes = self.envelope.seal(buf.getvalue(), context=context)
        self._write_bytes_atomic(target_archive, sealed_bytes)
        return target_archive

    @staticmethod
    def _write_bytes_atomic(target_path: Path, data: bytes) -> None:
        fd, tmp_name = tempfile.mkstemp(
            prefix=".tmp_container_", suffix=".tmp", dir=str(target_path.parent)
        )
        tmp_file = Path(tmp_name)
        try:
            os.close(fd)
            tmp_file.write_bytes(data)
            tmp_file.replace(target_path)
        finally:
            if tmp_file.exists():
                tmp_file.unlink(missing_ok=True)


class ContainerStorage:
    """Domain-agnostic storage abstraction over a single archive container."""

    def __init__(self, archive_path: Path, codec: ArchiveCodec | None = None) -> None:
        self.archive_path = Path(archive_path)
        self.codec = codec or ArchiveCodec()

    def save_from_dir(self, source_dir: Path, *, context: dict[str, str] | None = None) -> Path:
        return self.codec.pack_directory(source_dir, self.archive_path, context=context)

    def extract_to_dir(self, dest_dir: Path, *, context: dict[str, str] | None = None) -> None:
        self.codec.unpack_to_directory(self.archive_path, dest_dir, context=context)

    def read_entries(
        self,
        paths: list[str] | None = None,
        *,
        context: dict[str, str] | None = None,
    ) -> dict[str, bytes]:
        """Reads all (or selected) entries from the container without extracting to disk."""
        raw_zip_bytes = self.codec.envelope.open(self.archive_path.read_bytes(), context=context)
        wanted = set(paths) if paths is not None else None
        result: dict[str, bytes] = {}
        with zipfile.ZipFile(io.BytesIO(raw_zip_bytes), "r") as zf:
            for name in zf.namelist():
                if name.endswith("/"):
                    continue
                if wanted is None or name in wanted:
                    result[name] = zf.read(name)
        return result

    def resolve_default_actor_id(
        self,
        *,
        fallback: str = "originator@local",
        context: dict[str, str] | None = None,
    ) -> str:
      """Resolves the copy's `default_actor_id` from `manifest.json` or the first `originator` in `governance/team.json`."""
      if not self.archive_path.is_file():
        return fallback
      try:
        entries = self.read_entries(
            ["manifest.json", "governance/team.json"], context=context
        )
        if "manifest.json" in entries:
          manifest = json.loads(entries["manifest.json"].decode("utf-8"))
          if manifest.get("default_actor_id"):
            return str(manifest["default_actor_id"])
        if "governance/team.json" in entries:
          data = json.loads(entries["governance/team.json"].decode("utf-8"))
          members = data.get("members", [])
          for m in members:
            if "originator" in m.get("roles", []) and m.get("actor_id"):
              return str(m["actor_id"])
          if members and members[0].get("actor_id"):
            return str(members[0]["actor_id"])
      except Exception:
        pass
      return fallback

def resolve_default_actor_id(
    archive_path: Path,
    *,
    fallback: str = "originator@local",
    context: dict[str, str] | None = None,
) -> str:
    return ContainerStorage(archive_path).resolve_default_actor_id(
        fallback=fallback, context=context
    )
