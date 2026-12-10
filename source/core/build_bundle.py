"""Packages buyer-personalized book artifacts and SHA-256 manifests into ZIP bundles."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import re

from .models import DeliveryOrder

def _manifest_entry(file_path: Path, staging_dir: Path) -> dict[str, str | int]:
    """Builds a manifest dictionary entry with relative path, size, and SHA-256."""
    return {
        "filename": file_path.relative_to(staging_dir).as_posix(),
        "size_bytes": file_path.stat().st_size,
        "sha256": calculate_sha256(file_path),
    }

def calculate_sha256(filepath: Path) -> str:
    """Computes the hex SHA-256 checksum for a file in 4 KB chunks."""
    sha256_hash = hashlib.sha256()
    with filepath.open("rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def _manifest_entry(file_path: Path, staging_dir: Path) -> dict[str, str | int]:
    """Builds a manifest dictionary entry with relative path, size, and SHA-256."""
    return {
        "filename": file_path.relative_to(staging_dir).as_posix(),
        "size_bytes": file_path.stat().st_size,
        "sha256": calculate_sha256(file_path),
    }


def create_delivery_bundle(
    order: DeliveryOrder,
    artifacts_dir: Path,
    bundle_output_dir: Path,
) -> Path:
    """Bundles built artifacts for the target language and a SHA-256 manifest into a ZIP."""
    staging_dir = bundle_output_dir / f"staging_{order.order_id}"
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    try:
        files_manifest: list[dict[str, str | int]] = []

        def _matches_target(item: Path) -> bool:
            name = item.name
            if not name.startswith(f"{order.book_id}_"):
                return False
            suffix_part = name[len(order.book_id):]
            return bool(
                re.search(rf"[_-]{re.escape(order.target_language)}(?:[._-]|$)", suffix_part)
            )

        for item in sorted(artifacts_dir.iterdir()):
            # 1. Single-file artifacts (PDF, EPUB 3, single-page HTML – mono & bilingual)
            if item.is_file() and _matches_target(item):
                dest = staging_dir / item.name
                shutil.copy2(item, dest)
                files_manifest.append(_manifest_entry(dest, staging_dir))

            # 2. Multi-file directories (Obsidian Vault, chapter HTML; exclude raw _typst)
            elif (
                    item.is_dir()
                    and _matches_target(item)
                    and not item.name.endswith("_typst")
            ):
                dest_dir = staging_dir / item.name
                shutil.copytree(item, dest_dir)
                for subfile in sorted(dest_dir.rglob("*")):
                    if subfile.is_file():
                        files_manifest.append(_manifest_entry(subfile, staging_dir))

        if not files_manifest:
            raise FileNotFoundError(
                f"No output artifacts found for language '{order.target_language}' in '{artifacts_dir}'."
            )

        manifest = {
            "order_id": order.order_id,
            "book_id": order.book_id,
            "customer_name": order.customer_name,
            "language": order.target_language,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "files": files_manifest,
        }

        manifest_path = staging_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        zip_base_name = bundle_output_dir / f"bundle_{order.order_id}_{order.target_language}"
        return Path(shutil.make_archive(str(zip_base_name), "zip", staging_dir))
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
