import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .models import DeliveryOrder

def calculate_sha256(filepath: Path) -> str:
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def create_delivery_bundle(
    order: DeliveryOrder,
    artifacts_dir: Path,
    bundle_output_dir: Path,
) -> Path:
    """Bündelt fertige Übersetzungsdateien der Zielsprache + Metadaten in ein ZIP-Archiv."""
    staging_dir = bundle_output_dir / f"staging_{order.order_id}"
    staging_dir.mkdir(parents=True, exist_ok=True)

    files_manifest = []
    lang_file_marker = f"_{order.target_language}."
    lang_dir_marker = f"_{order.target_language}_"

    for item in sorted(artifacts_dir.iterdir()):
        # 1. Einzeldateien der Zielsprache (PDF, EPUB, Single-Page HTML)
        if item.is_file() and lang_file_marker in item.name:
            dest = staging_dir / item.name
            shutil.copy2(item, dest)
            files_manifest.append({
                "filename": item.name,
                "size_bytes": dest.stat().st_size,
                "sha256": calculate_sha256(dest),
            })

        # 2. Ordner der Zielsprache (Obsidian-Vault, Kapitel-HTML; ohne _typst)
        elif (
            item.is_dir()
            and lang_dir_marker in item.name
            and not item.name.endswith("_typst")
        ):
            dest_dir = staging_dir / item.name
            shutil.copytree(item, dest_dir)
            for subfile in sorted(dest_dir.rglob("*")):
                if subfile.is_file():
                    rel_name = subfile.relative_to(staging_dir).as_posix()
                    files_manifest.append({
                        "filename": rel_name,
                        "size_bytes": subfile.stat().st_size,
                        "sha256": calculate_sha256(subfile),
                    })

    if not files_manifest:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise FileNotFoundError(
            f"Keine Ausgabedateien für Sprache '{order.target_language}' in '{artifacts_dir}' gefunden."
        )

    # Verleger- & Auslieferungs-Manifest erstellen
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
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # ZIP-Bundle erstellen
    zip_base_name = bundle_output_dir / f"bundle_{order.order_id}_{order.target_language}"
    archive_path = Path(shutil.make_archive(str(zip_base_name), "zip", staging_dir))

    # Staging-Ordner aufräumen
    shutil.rmtree(staging_dir)

    return archive_path
