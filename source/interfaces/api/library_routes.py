"""FastAPI routes for the buyer's personal bookshelf and on-demand watermarked downloads."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from source.core.fulfillment import WatermarkInfo
from source.interfaces.api.auth import get_current_user, get_db_path
from source.services.db import sqlite_connection
from source.services.user_repository import (
    UserRecord,
    add_library_item,
    get_user_library,
    init_user_schema,
)

router = APIRouter(prefix="/api/library", tags=["library"])


class LibraryEntryOut(BaseModel):
    id: str
    book_id: str
    edition_key: str
    target_lang: str
    order_ref: str
    purchased_at: str
    available_formats: list[str]


def _get_books_root() -> Path:
    return Path(os.environ.get("BOOKFLOW_BOOKS_DIR", "books")).resolve()


def _detect_available_formats(edition_key: str) -> list[str]:
    """Leitet aus dem Edition-Key die enthaltenen digitalen Formate ab."""
    key = edition_key.lower()
    if "bundle" in key or "complete" in key:
        return ["pdf", "epub", "html", "obsidian"]
    for fmt in ("pdf", "epub", "html", "obsidian"):
        if fmt in key:
            return [fmt]
    return ["pdf", "epub", "html", "obsidian"]


def _cleanup_temp_dir(path: Path) -> None:
    """Räumt temporäre Build-Artefakte nach dem Datei-Download auf."""
    import shutil
    shutil.rmtree(path, ignore_errors=True)


@router.get("", response_model=list[LibraryEntryOut])
def list_my_library(
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> list[LibraryEntryOut]:
    """Gibt das persönliche Bücherregal des eingeloggten Lesers zurück."""
    init_user_schema(db_path)
    items = get_user_library(db_path, user.id)
    return [
        LibraryEntryOut(
            id=item.id,
            book_id=item.book_id,
            edition_key=item.edition_key,
            target_lang=item.target_lang,
            order_ref=item.order_ref,
            purchased_at=item.purchased_at,
            available_formats=_detect_available_formats(item.edition_key),
        )
        for item in items
    ]


@router.get("/{item_id}/download")
def download_library_item(
    item_id: str,
    background_tasks: BackgroundTasks,
    fmt: str = Query(default="pdf", pattern="^(pdf|epub|html|obsidian|bundle)$"),
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> FileResponse:
    """
    Erzeugt on-demand (in ca. 1 Sekunde) eine personalisierte Ausgabe mit Käufer-Wasserzeichen
    und liefert sie zum Download aus.
    """
    init_user_schema(db_path)

    with sqlite_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM library_items WHERE id = ? AND user_id = ?",
            (item_id, user.id),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Buch-Lizenz nicht gefunden oder kein Zugriff.",
        )

    allowed_formats = _detect_available_formats(row["edition_key"])
    if fmt != "bundle" and fmt not in allowed_formats:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Format '{fmt}' ist in deiner gekauften Edition ({row['edition_key']}) nicht enthalten.",
        )

    book_id = row["book_id"]
    target_lang = row["target_lang"]
    config_path = _get_books_root() / book_id / "config.yaml"
    if not config_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Buch-Konfiguration für '{book_id}' nicht gefunden.",
        )

    # Personalisiertes Wasserzeichen aus den hinterlegten Kaufdaten aufbauen
    watermark = WatermarkInfo(
        buyer_name=row["buyer_name"] or user.display_name or user.email,
        buyer_email=user.email,
        order_id=row["order_ref"],
    )

    # Isoliertes Temp-Verzeichnis für diesen Download-Request (wird nach Versand gelöscht)
    tmp_dir = Path(tempfile.mkdtemp(prefix="bookflow_dl_"))
    background_tasks.add_task(_cleanup_temp_dir, tmp_dir)

    output_file = _build_personalized_artifact(
        config_path=config_path,
        book_id=book_id,
        target_lang=target_lang,
        fmt=fmt,
        watermark=watermark,
        work_dir=tmp_dir,
    )

    return FileResponse(
        path=output_file,
        filename=output_file.name,
        media_type="application/octet-stream",
    )


def _build_personalized_artifact(
    config_path: Path,
    book_id: str,
    target_lang: str,
    fmt: str,
    watermark: WatermarkInfo,
    work_dir: Path,
) -> Path:
    """
    Use your existing FulfillmentService directly, including interprocess_lock,
    to provide the desired format (or complete bundle) in a personalized way.
    """
    import shutil
    from source.core.build_bundle import create_delivery_bundle
    from source.core.config import get_settings
    from source.core.fulfillment import DeliveryOrder
    from source.core.runner import run_pipeline
    from source.services.file_lock import interprocess_lock
    from source.services.fulfillment_service import FulfillmentService

    settings = get_settings()
    service = FulfillmentService(settings=settings)
    artifacts_dir = settings.workspace_root / "out" / book_id

    order = DeliveryOrder(
        order_id=watermark.order_id,
        customer_name=watermark.buyer_name,
        customer_email=watermark.buyer_email,
        book_id=book_id,
        target_language=target_lang,
    )

    with interprocess_lock(service._book_lock_path(book_id)):
        run_pipeline(config_path, mode="build", watermark=watermark)

        # Complete ZIP bundle via your existing delivery logic
        if fmt == "bundle":
            return create_delivery_bundle(
                order=order,
                artifacts_dir=artifacts_dir,
                bundle_output_dir=work_dir,
            )

        # Back up a single file from out/<book_id>/ (and zip the folder if necessary)
        lang_tag = target_lang.replace("-", "_")
        if fmt in ("pdf", "epub"):
            candidates = sorted(artifacts_dir.glob(f"*_{lang_tag}.{fmt}")) or sorted(
                artifacts_dir.glob(f"*_{target_lang}.{fmt}")
            )
            if not candidates:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Artefakt für Format '{fmt}' ({target_lang}) wurde nicht erzeugt.",
                )
            dest = work_dir / candidates[0].name
            shutil.copy2(candidates[0], dest)
            return dest

        # HTML or Obsidian are directories -> pack them as a ZIP file for download in the browser
        dir_candidates = sorted(artifacts_dir.glob(f"*_{target_lang}_{fmt}"))
        if not dir_candidates or not dir_candidates[0].is_dir():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Verzeichnis für '{fmt}' ({target_lang}) nicht gefunden.",
            )
        zip_base = work_dir / dir_candidates[0].name
        archive_path = shutil.make_archive(str(zip_base), "zip", root_dir=dir_candidates[0])
        return Path(archive_path)



