"""Standalone tests for the domain-agnostic `source.core.container` core framework."""

from __future__ import annotations

from pathlib import Path

from source.core.container import (
    Actor,
    ArchiveCodec,
    ContainerPacker,
    ContainerRuntime,
    SharedFolderPeerTransport,
)

class XorTestEnvelope:
    """Simple reversible test envelope verifying Layer 3 `EnvelopeProtocol` integration."""

    def __init__(self, key: int = 0x5A) -> None:
        self.key = key

    def seal(self, payload: bytes, *, context: dict[str, str] | None = None) -> bytes:
        return bytes(b ^ self.key for b in payload)

    def open(self, blob: bytes, *, context: dict[str, str] | None = None) -> bytes:
        return bytes(b ^ self.key for b in blob)


def test_domain_agnostic_container_pack_sync_and_custom_envelope(tmp_path: Path) -> None:
    codec = ArchiveCodec(envelope=XorTestEnvelope(0x42))

    alice_dir = tmp_path / "alice"
    bob_dir = tmp_path / "bob"
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "data" / "spec.txt").parent.mkdir(parents=True)
    (staging / "data" / "spec.txt").write_text("v1\n", encoding="utf-8")

    alice = Actor(actor_id="alice@node", display_name="Alice", roles=["originator"], can_delegate=True)
    bob = Actor(actor_id="bob@node", display_name="Bob", roles=["editor"])

    alice_archive = alice_dir / "widget.pkg"
    ContainerPacker(codec=codec).pack_staged_directory(
        staging,
        alice_archive,
        container_id="widget",
        series_id="hardware_v1",
        actors=[alice, bob],
    )

    # Verify archive is sealed (not plain PKZIP magic bytes)
    assert not alice_archive.read_bytes().startswith(b"PK\x03\x04")

    # Bob receives a copy of the sealed container
    bob_dir.mkdir()
    bob_archive = bob_dir / "widget.pkg"
    bob_archive.write_bytes(alice_archive.read_bytes())

    # Bob attaches Alice as peer and registers his subscription BEFORE Alice commits
    with ContainerRuntime(
            bob_archive, node_id="bob@node", actor_id="bob@node", codec=codec
    ) as rt_b:
        rt_b.startup(online=False)
        transport = SharedFolderPeerTransport(
            alice_dir, codec=codec, archive_ext=".pkg"
        )
        rt_b.attach_peer("widget", transport, auto_register=True)

        # Alice edits a file and commits a delta into Bob's outbox lane
        with ContainerRuntime(
                alice_archive, node_id="alice@node", actor_id="alice@node", codec=codec
        ) as rt_a:
            rt_a.startup(online=False)
            rt_a.write_text("data/spec.txt", "v2\n")
            assert rt_a.commit("Update spec") is not None

        # Bob pulls and consumes the sealed delta
        applied = rt_b.sync_now()
        assert len(applied) == 1
        assert rt_b.read_text("data/spec.txt") == "v2\n"

from source.core.container import (
    CompositePermissionPolicy,
    FeaturePlugin,
    OpenPermissionPolicy,
    PanelContribution,
)


def test_composite_policy_and_feature_plugin_isolation() -> None:
  class NotesPolicy:
    valid_roles = ("notetaker",)

    def can_modify(self, actors: list[Actor], actor_id: str, rel_path: str) -> bool:
      member = next((a for a in actors if a.actor_id == actor_id), None)
      return bool(member and "notetaker" in member.roles and rel_path.startswith("notes/"))

    def validate_revocation(self, actors: list[Actor], revoker_id: str, target_id: str) -> None:
      pass

  composite = CompositePermissionPolicy(OpenPermissionPolicy(), [NotesPolicy()])
  assert "notetaker" in composite.valid_roles

  alice = Actor(actor_id="alice@node", display_name="Alice", roles=["notetaker"])
  assert composite.can_modify([alice], "alice@node", "notes/todo.md") is True

  plugin = FeaturePlugin(plugin_id="demo.notes", policy=NotesPolicy())
  assert plugin.plugin_id == "demo.notes"
