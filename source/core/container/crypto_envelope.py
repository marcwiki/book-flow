"""Layer 3 CryptoEnvelope (Ed25519 signatures + X25519 / ChaCha20-Poly1305 encryption).

Prepared as an opt-in `EnvelopeProtocol` implementation; `PlainEnvelope` remains the
default until activated in `ArchiveCodec(envelope=...)`.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any

MAGIC_HEADER = b"BFC1\n"

@dataclass(frozen=True)
class ActorKeyBundle:
    """Local private keys + known peer public keys for an actor/node."""

    actor_id: str
    signing_private_key_b64: str  # 32-byte Ed25519 seed (base64)
    encryption_private_key_b64: str  # 32-byte X25519 private key (base64)
    peer_verify_keys_b64: dict[str, str]  # {actor_id: 32-byte Ed25519 public key b64}
    peer_encrypt_keys_b64: dict[str, str]  # {actor_id: 32-byte X25519 public key b64}

    @classmethod
    def generate(cls, actor_id: str) -> tuple[ActorKeyBundle, dict[str, str]]:
        """Generates a fresh Ed25519 + X25519 keypair and returns `(private_bundle, public_card)`."""
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519, x25519

        sig_priv = ed25519.Ed25519PrivateKey.generate()
        enc_priv = x25519.X25519PrivateKey.generate()

        sig_priv_raw = sig_priv.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        enc_priv_raw = enc_priv.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        sig_pub_b64 = base64.b64encode(
            sig_priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        ).decode("ascii")
        enc_pub_b64 = base64.b64encode(
            enc_priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        ).decode("ascii")

        bundle = cls(
            actor_id=actor_id,
            signing_private_key_b64=base64.b64encode(sig_priv_raw).decode("ascii"),
            encryption_private_key_b64=base64.b64encode(enc_priv_raw).decode("ascii"),
            peer_verify_keys_b64={actor_id: sig_pub_b64},
            peer_encrypt_keys_b64={actor_id: enc_pub_b64},
        )
        public_card = {
            "actor_id": actor_id,
            "ed25519_pub": sig_pub_b64,
            "x25519_pub": enc_pub_b64,
        }
        return bundle, public_card

    def save_to_file(self, path: Path) -> None:
        Path(path).write_text(
            json.dumps(
                {
                    "actor_id": self.actor_id,
                    "signing_private_key_b64": self.signing_private_key_b64,
                    "encryption_private_key_b64": self.encryption_private_key_b64,
                    "peer_verify_keys_b64": self.peer_verify_keys_b64,
                    "peer_encrypt_keys_b64": self.peer_encrypt_keys_b64,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

class CryptoEnvelope:
    """
    Implements `EnvelopeProtocol` (`seal` / `open`) with:
    - ChaCha20-Poly1305 symmetric payload encryption
    - X25519 ephemeral ECDH + HKDF-SHA256 key wrapping per recipient
    - Ed25519 detached signature over canonical header + ciphertext
    """

    def __init__(self, keys: ActorKeyBundle) -> None:
        self.keys = keys

    def seal(self, payload: bytes, *, context: dict[str, str] | None = None) -> bytes:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
        from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF

        ctx = context or {}
        recipients = [self.keys.actor_id]
        if ctx.get("recipient_node_id") and ctx["recipient_node_id"] not in recipients:
            recipients.append(ctx["recipient_node_id"])
        if ctx.get("node_id") and ctx["node_id"] not in recipients:
            recipients.append(ctx["node_id"])

        dek = os.urandom(32)
        payload_nonce = os.urandom(12)
        ciphertext = ChaCha20Poly1305(dek).encrypt(payload_nonce, payload, None)

        eph_priv = x25519.X25519PrivateKey.generate()
        eph_pub_b64 = base64.b64encode(
            eph_priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        ).decode("ascii")

        wrapped_keys: dict[str, dict[str, str]] = {}
        for rid in recipients:
            pub_b64 = self.keys.peer_encrypt_keys_b64.get(rid)
            if not pub_b64:
                continue
            peer_pub = x25519.X25519PublicKey.from_public_bytes(base64.b64decode(pub_b64))
            shared = eph_priv.exchange(peer_pub)
            kek = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"bookflow-dek-wrap").derive(shared)
            wrap_nonce = os.urandom(12)
            wrapped_dek = ChaCha20Poly1305(kek).encrypt(wrap_nonce, dek, rid.encode("utf-8"))
            wrapped_keys[rid] = {
                "nonce": base64.b64encode(wrap_nonce).decode("ascii"),
                "key": base64.b64encode(wrapped_dek).decode("ascii"),
            }

        header: dict[str, Any] = {
            "v": 1,
            "sender_id": self.keys.actor_id,
            "container_id": ctx.get("container_id", ctx.get("book_id", "")),
            "ephemeral_x25519_pub": eph_pub_b64,
            "payload_nonce": base64.b64encode(payload_nonce).decode("ascii"),
            "wrapped_keys": wrapped_keys,
        }
        canonical_header = json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")

        sig_priv = ed25519.Ed25519PrivateKey.from_private_bytes(
            base64.b64decode(self.keys.signing_private_key_b64)
        )
        signature = sig_priv.sign(canonical_header + ciphertext)
        header["signature"] = base64.b64encode(signature).decode("ascii")

        header_line = json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
        return MAGIC_HEADER + header_line + ciphertext

    def open(self, blob: bytes, *, context: dict[str, str] | None = None) -> bytes:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
        from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF

        if not blob.startswith(MAGIC_HEADER):
            raise ValueError("Invalid CryptoEnvelope magic header.")

        rest = blob[len(MAGIC_HEADER) :]
        header_raw, ciphertext = rest.split(b"\n", 1)
        header: dict[str, Any] = json.loads(header_raw.decode("utf-8"))

        sender_id = str(header["sender_id"])
        sig_b64 = str(header.pop("signature"))
        verify_pub_b64 = self.keys.peer_verify_keys_b64.get(sender_id)
        if not verify_pub_b64:
            raise PermissionError(f"Unknown or untrusted sender '{sender_id}'.")

        canonical_header = json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")
        verify_key = ed25519.Ed25519PublicKey.from_public_bytes(base64.b64decode(verify_pub_b64))
        verify_key.verify(base64.b64decode(sig_b64), canonical_header + ciphertext)

        wrap_entry = header["wrapped_keys"].get(self.keys.actor_id)
        if not wrap_entry:
            raise PermissionError(f"Container/delta is not encrypted for '{self.keys.actor_id}'.")

        my_enc_priv = x25519.X25519PrivateKey.from_private_bytes(
            base64.b64decode(self.keys.encryption_private_key_b64)
        )
        eph_pub = x25519.X25519PublicKey.from_public_bytes(
            base64.b64decode(header["ephemeral_x25519_pub"])
        )
        shared = my_enc_priv.exchange(eph_pub)
        kek = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"bookflow-dek-wrap").derive(shared)
        dek = ChaCha20Poly1305(kek).decrypt(
            base64.b64decode(wrap_entry["nonce"]),
            base64.b64decode(wrap_entry["key"]),
            self.keys.actor_id.encode("utf-8"),
        )

        return ChaCha20Poly1305(dek).decrypt(
            base64.b64decode(header["payload_nonce"]),
            ciphertext,
            None,
        )
