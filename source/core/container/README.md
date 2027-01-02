# Container Core Framework (`source.core.container`)

A domain-agnostic, local-first multi-actor container, delta-sync, and vertical-plugin engine.
It packages structured workspaces into self-contained archives, tracks file-level SHA-256 states, enforces role-based access control (RBAC) via composable policies, synchronizes changes asynchronously over durable inbox/outbox delta queues, and exposes a pluggable presenter/UI-shell architecture.

---

## 1. Architecture: The 6 Layers + Vertical Plugins

1. **Layer 1 — Physical Storage (`storage.py`)**
   - `ContainerStorage` & `ArchiveCodec`: Atomic archive packing/unpacking, selective in-memory entry reads, and copy identity resolution (`resolve_default_actor_id`).
2. **Layer 2 — Manifest & State Tracking (`models.py`, `packer.py`)**
   - `ContainerPacker`: Builds `manifest.json` with SHA-256 digests and actor provenance.
   - `WorkspaceFileRecord`: Tracks file states (`loaded`, `updated`, `remote_updated`).
3. **Layer 3 — Pluggable Envelope (`storage.py`, `crypto_envelope.py`)**
   - `EnvelopeProtocol`: Wraps archive and delta payloads via `seal(payload, context)` and `open(blob, context)`.
   - `PlainEnvelope`: Default transparent ZIP envelope for local inspection and zero-dependency setups.
   - `CryptoEnvelope` & `ActorKeyBundle` *(opt-in)*: ChaCha20-Poly1305 payload encryption, per-recipient X25519 + HKDF-SHA256 key wrapping, and Ed25519 signature verification.
4. **Layer 4 — Delta & Queue Transport (`models.py`, `transports.py`)**
   - `DeltaManifest` & `DeltaChange`: Captures `upsert` and `delete` operations against `base_hashes`.
   - `PeerTransport`: `SharedFolderPeerTransport` (LAN/shared drive, configurable `archive_ext`) and `HttpPeerTransport` (REST `/api/peers/...`).
5. **Layer 5 — Governance & Composable RBAC (`policy.py`, `plugin.py`)**
   - `PermissionPolicy` & `OpenPermissionPolicy`: Pluggable ACL and revocation checks (`can_modify`, `validate_revocation`, `valid_roles`).
   - `CompositePermissionPolicy`: Merges a base policy with additive plugin policies.
   - `RevocationRecord`: Offboarding audit trail in `governance/revoked.json`.
6. **Layer 6 — Runtime, Sessions & Vertical Plugins (`runtime.py`, `session.py`, `governance_session.py`, `plugin.py`)**
   - `ContainerRuntime`: Coordinates workspace hydration, local saves, delta commits, inbox ingestion, and `.conflict.<actor>` preservation.
   - `BaseContainerSession` & `GovernanceSession`: Domain-agnostic presenter base class and built-in governance/team/peer session.
   - `FeaturePlugin`, `PanelContribution` & `ContainerFactoryProtocol`: Vertical slices bundling domain policy, config validation, container creation, sessions, and role-gated UI tabs.

---

## 2. Quickstart (Domain-Agnostic Sync Example)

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

# 3. Bob clones the base archive, registers as subscriber, and syncs
bob_archive = Path("bob_ws/project.container")
bob_archive.parent.mkdir(parents=True, exist_ok=True)
bob_archive.write_bytes(archive_path.read_bytes())

with ContainerRuntime(bob_archive, node_id="bob@example.org", actor_id="bob@example.org") as rt_bob:
    rt_bob.startup(online=False)
    rt_bob.attach_peer(
        "project",
        SharedFolderPeerTransport(Path("alice_ws"), archive_ext=".container"),
        auto_register=True,
    )
    applied = rt_bob.sync_now()
    print("Applied deltas:", applied)
    print(rt_bob.read_text("notes.md"))
```

---

## 3. Building a Vertical `FeaturePlugin`

A `FeaturePlugin` packages model/storage paths, additive RBAC rules, a `BaseContainerSession` subclass, and role-restricted UI panels into one pluggable unit:

```python
from source.core.container import (
    BaseContainerSession,
    FeaturePlugin,
    PanelContribution,
)

plugin = FeaturePlugin(
    plugin_id="example.notes",
    policy=NotesPermissionPolicy(),        # Additive path ACLs & valid_roles
    config_validator=validate_notes_yaml,  # Optional config.yaml validator for GovernanceSession
    container_factory=NotesFactory(),      # Optional ContainerFactoryProtocol for "New Project"
    panels=(
        PanelContribution(
            panel_id="notes",
            label="Notes",
            icon="description",
            required_roles=("originator", "notetaker"),
            session_factory=lambda rt: NotesSession(rt),
            ui_builder=build_notes_panel,
        ),
    ),
)
```

Passing `[plugin]` to `launch_container_studio(...)` automatically composes policies, mounts role-visible tabs, and attaches the built-in **Governance** tab. *(See `source/core/book/plugin.py` for the full Book-Flow publishing plugin.)*

---

## 4. Activating Layer 3 (`CryptoEnvelope`)

By default, `ArchiveCodec()` uses `PlainEnvelope`. To sign and encrypt archives and delta packets with Ed25519 + X25519 (requires `cryptography`):

```python
from source.core.container import ActorKeyBundle, ArchiveCodec, CryptoEnvelope

alice_keys, alice_public_card = ActorKeyBundle.generate("alice@example.org")
# Exchange `alice_public_card` out-of-band / during invitation and pass codec to Packer, Runtime & Transport:
secure_codec = ArchiveCodec(envelope=CryptoEnvelope(alice_keys))
```

---

## 5. Archive & Queue Layout

Inside any packed container archive:
- `manifest.json`: `format_version`, `container_id`, `series_id`, `default_actor_id`, `subscribers`, and per-file `files` SHA-256 metadata.
- `governance/team.json`: Active `Actor` list (`{"members": [...]}`).
- `governance/revoked.json`: Optional list of `RevocationRecord` entries.
- `<domain files...>`: Arbitrary relative paths governed by `PermissionPolicy`.

Alongside the archive on disk (`<archive_stem>.queue/`):
- `outbox/<subscriber_id>/delta_<id>.zip`: Per-recipient delta queue (*enqueue and forget*).
- `inbox/*.zip`: Incoming delta packets awaiting verification and merge.
- `archive/*.zip`: Processed incoming deltas kept for local auditability.
