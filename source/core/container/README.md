# Container Core Framework (`source.core.container`)

A domain-agnostic, local-first multi-actor container and delta-sync engine.
It packages structured workspaces into self-contained archives, tracks file-level SHA-256 states, enforces role-based access control (RBAC) via pluggable policies, and synchronizes changes asynchronously over durable inbox/outbox delta queues.

---

## 1. Architecture: The 6 Layers

1. **Layer 1 — Physical Storage (`storage.py`)**
   - `ContainerStorage` & `ArchiveCodec`: Atomic archive packing/unpacking and selective in-memory entry extraction without full disk extraction.
2. **Layer 2 — Manifest & State Tracking (`models.py`, `packer.py`)**
   - `ContainerPacker`: Builds `manifest.json` with SHA-256 digests and actor provenance.
   - `WorkspaceFileRecord`: Tracks file states (`loaded`, `updated`, `remote_updated`).
3. **Layer 3 — Pluggable Envelope (`storage.py`)**
   - `EnvelopeProtocol`: Wraps archive and delta payloads via `seal(payload, context)` and `open(blob, context)`.
   - Ships with `PlainEnvelope` (standard readable ZIP); designed for drop-in `CryptoEnvelope` (e.g., Ed25519 signatures + X25519 encryption).
4. **Layer 4 — Delta & Queue Transport (`models.py`, `transports.py`)**
   - `DeltaManifest` & `DeltaChange`: Captures `upsert` and `delete` operations against `base_hashes`.
   - `PeerTransport`: `SharedFolderPeerTransport` (LAN/shared drive) and `HttpPeerTransport` (REST `/api/peers/...`).
5. **Layer 5 — Governance & RBAC (`policy.py`)**
   - `PermissionPolicy`: Protocol for `can_modify(actors, actor_id, rel_path)` and `validate_revocation(...)`.
   - `RevocationRecord`: Offboarding audit trail in `governance/revoked.json`.
6. **Layer 6 — Runtime Engine (`runtime.py`)**
   - `ContainerRuntime`: Coordinates workspace hydration, local saves, delta commits, inbox ingestion, and `.conflict.<actor>` preservation.

---

## 2. Quickstart (Domain-Agnostic Example)

```python
from pathlib import Path
from source.core.container import (
    Actor,
    ContainerPacker,
    ContainerRuntime,
    SharedFolderPeerTransport,
)

# 1. Pack an initial staging folder into a container archive
staging = Path("staging_project")
staging.mkdir(exist_ok=True)
(staging / "notes.md").write_text("# Hello\nInitial draft.\n", encoding="utf-8")

alice = Actor(actor_id="alice@example.org", display_name="Alice", roles=["originator"], can_delegate=True)
bob = Actor(actor_id="bob@example.org", display_name="Bob", roles=["contributor"])

archive_path = Path("alice_ws/project.container")
ContainerPacker().pack_staged_directory(
    staging,
    archive_path,
    container_id="project",
    actors=[alice, bob],
)

# 2. Open runtime as Alice, edit a file, and commit a delta
with ContainerRuntime(archive_path, node_id="alice@example.org", actor_id="alice@example.org") as rt_alice:
    rt_alice.startup(online=False)
    rt_alice.write_text("notes.md", "# Hello\nUpdated by Alice.\n")
    rt_alice.commit("Update notes")

# 3. Bob clones the base archive, attaches Alice as peer, and syncs
bob_archive = Path("bob_ws/project.container")
bob_archive.parent.mkdir(parents=True, exist_ok=True)
bob_archive.write_bytes(archive_path.read_bytes())

with ContainerRuntime(bob_archive, node_id="bob@example.org", actor_id="bob@example.org") as rt_bob:
    rt_bob.startup(online=False)
    rt_bob.attach_peer("project", SharedFolderPeerTransport(Path("alice_ws"), archive_ext=".container"))
    applied = rt_bob.sync_now()
    print("Applied deltas:", applied)
    print(rt_bob.read_text("notes.md"))
```

---

## 3. Extension Points

- **Custom Access Rules (`PermissionPolicy`)**: Implement `can_modify` and `validate_revocation` to restrict specific folders or file patterns per role (see `BookPermissionPolicy` in `source/core/book/policy.py` for a full domain implementation).
- **Custom Payload Security (`EnvelopeProtocol`)**: Pass `ArchiveCodec(envelope=MyCryptoEnvelope(...))` to `ContainerPacker`, `ContainerRuntime`, and `SharedFolderPeerTransport` to sign and encrypt both full containers and delta packets.
- **Custom Sync Transports (`PeerTransport`)**: Subclass `PeerTransport` to bridge queues over S3, WebDAV, Matrix, or email attachments.

---

## 4. Archive & Queue Layout

Inside any packed container archive:
- `manifest.json`: `format_version`, `container_id`, `series_id`, `subscribers`, and per-file `files` SHA-256 metadata.
- `governance/team.json`: Active `Actor` list (`{"members": [...]}`).
- `governance/revoked.json`: Optional list of `RevocationRecord` entries.
- `<domain files...>`: Arbitrary relative paths governed by `PermissionPolicy`.

Alongside the archive on disk (`<archive_stem>.queue/`):
- `outbox/<subscriber_id>/delta_<id>.zip`: Per-recipient delta queue (*enqueue and forget*).
- `inbox/*.zip`: Incoming delta packets awaiting verification and merge.
- `archive/*.zip`: Processed incoming deltas kept for local auditability.
