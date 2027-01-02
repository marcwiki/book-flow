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


import pytest
from source.core.container import ActorKeyBundle, CryptoEnvelope


def test_crypto_envelope_sign_and_encrypt_roundtrip() -> None:
    pytest.importorskip("cryptography")

    alice_bundle, alice_pub = ActorKeyBundle.generate("alice@node")
    bob_bundle, bob_pub = ActorKeyBundle.generate("bob@node")
    eve_bundle, _ = ActorKeyBundle.generate("eve@node")

    # Alice knows Bob's public keys; Bob knows Alice's public keys
    alice_keys = ActorKeyBundle(
        actor_id=alice_bundle.actor_id,
        signing_private_key_b64=alice_bundle.signing_private_key_b64,
        encryption_private_key_b64=alice_bundle.encryption_private_key_b64,
        peer_verify_keys_b64={**alice_bundle.peer_verify_keys_b64, "bob@node": bob_pub["ed25519_pub"]},
        peer_encrypt_keys_b64={**alice_bundle.peer_encrypt_keys_b64, "bob@node": bob_pub["x25519_pub"]},
    )
    bob_keys = ActorKeyBundle(
        actor_id=bob_bundle.actor_id,
        signing_private_key_b64=bob_bundle.signing_private_key_b64,
        encryption_private_key_b64=bob_bundle.encryption_private_key_b64,
        peer_verify_keys_b64={**bob_bundle.peer_verify_keys_b64, "alice@node": alice_pub["ed25519_pub"]},
        peer_encrypt_keys_b64={**bob_bundle.peer_encrypt_keys_b64, "alice@node": alice_pub["x25519_pub"]},
    )
    eve_keys = ActorKeyBundle(
        actor_id=eve_bundle.actor_id,
        signing_private_key_b64=eve_bundle.signing_private_key_b64,
        encryption_private_key_b64=eve_bundle.encryption_private_key_b64,
        peer_verify_keys_b64={**eve_bundle.peer_verify_keys_b64, "alice@node": alice_pub["ed25519_pub"]},
        peer_encrypt_keys_b64=eve_bundle.peer_encrypt_keys_b64,
    )

    sealed = CryptoEnvelope(alice_keys).seal(
        b"secret delta payload",
        context={"container_id": "widget", "recipient_node_id": "bob@node"},
    )

    # 1. Authorized recipient Bob verifies signature & decrypts
    assert CryptoEnvelope(bob_keys).open(sealed) == b"secret delta payload"

    # 2. Unauthorized actor Eve is rejected
    with pytest.raises(PermissionError):
        CryptoEnvelope(eve_keys).open(sealed)

    # 3. Tampered ciphertext fails Ed25519 verification
    tampered = sealed[:-1] + bytes([sealed[-1] ^ 0xFF])
    with pytest.raises(Exception):
        CryptoEnvelope(bob_keys).open(tampered)
