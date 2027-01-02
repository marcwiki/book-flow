"""HTTP/LAN Peer Outbox API for `.book` consumer registration, delta pull, and dequeue."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import re
import tempfile

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from source.core.config import Settings, get_settings
from source.core.container.models import PeerSubscription, utc_now
from source.core.container.storage import ContainerStorage

router = APIRouter(prefix="/api/peers", tags=["peers"])

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_SAFE_DELTA_RE = re.compile(r"^delta_[A-Za-z0-9_.-]+\.zip$")


class PeerRegisterRequest(BaseModel):
    subscriber_id: str = Field(..., min_length=1, max_length=128)
    endpoint: str = Field(default="", max_length=512)


def _validate_token(value: str, label: str) -> str:
    if not _SAFE_ID_RE.match(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label}: '{value}'",
        )
    return value


def _resolve_peer_book(settings: Settings, book_id: str) -> tuple[Path, Path]:
    """Resolves `(book_zip_path, queue_dir)` for `book_id` inside workspace."""
    _validate_token(book_id, "book_id")
    candidates = [
        settings.workspace_root / "books" / f"{book_id}.book",
        settings.workspace_root / "workspace" / "books" / f"{book_id}.book",
        settings.workspace_root / f"{book_id}.book",
    ]
    for book_zip in candidates:
        if book_zip.is_file():
            queue_dir = book_zip.parent / f"{book_zip.stem}.queue"
            return book_zip, queue_dir

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Book archive '{book_id}.book' not found on this peer.",
    )


@router.post("/{book_id}/register")
def register_peer_consumer(
    book_id: str,
    body: PeerRegisterRequest,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
  """Registers a consumer `subscriber_id` for future outbox delta fan-out."""
  subscriber_id = _validate_token(body.subscriber_id, "subscriber_id")
  book_zip, queue_dir = _resolve_peer_book(settings, book_id)

  storage = ContainerStorage(book_zip)
  with tempfile.TemporaryDirectory(prefix="bf_http_reg_") as tmp_dir:
    tmp_path = Path(tmp_dir)
    storage.extract_to_dir(
        tmp_path, context={"book_id": book_id, "node_id": subscriber_id}
    )

    manifest_path = tmp_path / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    subs: list[dict] = manifest.setdefault("subscribers", [])
    if not any(s.get("subscriber_id") == subscriber_id for s in subs):
      subs.append(
          asdict(
              PeerSubscription(
                  subscriber_id=subscriber_id,
                  endpoint=body.endpoint.strip(),
                  registered_at=utc_now(),
              )
          )
      )
      manifest_path.write_text(
          json.dumps(manifest, indent=2), encoding="utf-8"
      )
      storage.save_from_dir(
          tmp_path, context={"book_id": book_id, "node_id": subscriber_id}
      )

  outbox_lane = queue_dir / "outbox" / subscriber_id
  outbox_lane.mkdir(parents=True, exist_ok=True)
  return {
      "status": "registered",
      "book_id": book_id,
      "subscriber_id": subscriber_id,
  }


@router.get("/{book_id}/outbox/{subscriber_id}")
def list_peer_outbox(
    book_id: str,
    subscriber_id: str,
    settings: Settings = Depends(get_settings),
) -> dict[str, list[str]]:
    """Lists pending delta ZIP filenames waiting in `subscriber_id`'s outbox lane."""
    _validate_token(subscriber_id, "subscriber_id")
    _, queue_dir = _resolve_peer_book(settings, book_id)
    lane = queue_dir / "outbox" / subscriber_id
    if not lane.is_dir():
        return {"deltas": []}

    deltas = sorted(p.name for p in lane.glob("delta_*.zip") if p.is_file())
    return {"deltas": deltas}


@router.get("/{book_id}/outbox/{subscriber_id}/{delta_filename}")
def download_peer_delta(
    book_id: str,
    subscriber_id: str,
    delta_filename: str,
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    """Downloads a single delta ZIP packet from `subscriber_id`'s outbox lane."""
    _validate_token(subscriber_id, "subscriber_id")
    if not _SAFE_DELTA_RE.match(delta_filename):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid delta filename.")

    _, queue_dir = _resolve_peer_book(settings, book_id)
    pkt_path = (queue_dir / "outbox" / subscriber_id / delta_filename).resolve()
    lane_root = (queue_dir / "outbox" / subscriber_id).resolve()

    if not pkt_path.is_relative_to(lane_root) or not pkt_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delta packet not found.")

    return FileResponse(pkt_path, media_type="application/zip", filename=delta_filename)


@router.delete("/{book_id}/outbox/{subscriber_id}/{delta_filename}")
def dequeue_peer_delta(
    book_id: str,
    subscriber_id: str,
    delta_filename: str,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Dequeues (deletes) an acknowledged delta packet from `subscriber_id`'s outbox lane."""
    _validate_token(subscriber_id, "subscriber_id")
    if not _SAFE_DELTA_RE.match(delta_filename):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid delta filename.")

    _, queue_dir = _resolve_peer_book(settings, book_id)
    pkt_path = (queue_dir / "outbox" / subscriber_id / delta_filename).resolve()
    lane_root = (queue_dir / "outbox" / subscriber_id).resolve()

    if not pkt_path.is_relative_to(lane_root) or not pkt_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delta packet not found.")

    pkt_path.unlink()
    return {"status": "dequeued", "delta": delta_filename}
