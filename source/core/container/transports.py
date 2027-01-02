"""Peer-to-peer queue transports (`SharedFolderPeerTransport` and `HttpPeerTransport`)."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import shutil
import tempfile
from source.core.container.storage import ArchiveCodec, ContainerStorage
from source.core.container.models import PeerSubscription, utc_now


class PeerTransport:
    """Abstract transport interface for pulling/dequeuing from a fellow peer's outbox."""

    def register_consumer(self, container_id: str, subscriber_id: str, endpoint: str = "") -> None:
        raise NotImplementedError

    def pull_and_dequeue(self, container_id: str, subscriber_id: str, dest_inbox_dir: Path) -> list[Path]:
        raise NotImplementedError


class SharedFolderPeerTransport(PeerTransport):
  """
    Zero-config transport over a shared folder, LAN share, or local test directory.
    Expects peer root containing `<book_id>.book` and `<book_id>.queue/outbox/<subscriber_id>/`.
    """

  def __init__(
          self,
          peer_root: Path,
          *,
          codec: ArchiveCodec | None = None,
          archive_ext: str = ".book",
  ) -> None:
      self.peer_root = Path(peer_root)
      self.codec = codec or ArchiveCodec()
      self.archive_ext = (
          archive_ext if archive_ext.startswith(".") else f".{archive_ext}"
      )

  def register_consumer(
      self, container_id: str, subscriber_id: str, endpoint: str = ""
  ) -> None:
    peer_archive_path = self.peer_root / f"{container_id}{self.archive_ext}"
    if not peer_archive_path.is_file():
      raise FileNotFoundError(f"Fellow book not found at {peer_archive_path}")

    storage = ContainerStorage(peer_archive_path, codec=self.codec)
    with tempfile.TemporaryDirectory(prefix="bf_reg_") as tmp_dir:
      tmp_path = Path(tmp_dir)
      storage.extract_to_dir(
          tmp_path, context={"container_id": container_id, "node_id": subscriber_id}
      )

      manifest_path = tmp_path / "manifest.json"
      manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
      subs: list[dict] = manifest.setdefault("subscribers", [])
      if not any(s.get("subscriber_id") == subscriber_id for s in subs):
        subs.append(
            asdict(
                PeerSubscription(
                    subscriber_id=subscriber_id,
                    endpoint=endpoint,
                    registered_at=utc_now(),
                )
            )
        )
        manifest_path.write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        storage.save_from_dir(
            tmp_path, context={"container_id": container_id, "node_id": subscriber_id}
        )

    outbox_lane = (
        self.peer_root / f"{container_id}.queue" / "outbox" / subscriber_id
    )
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
