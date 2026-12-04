import os
import json
import struct
from dataclasses import dataclass
from typing import Dict, List, Optional
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BUCKET_SIZE = 512
NONCE_SIZE = 12
KEY_SIZE = 32


@dataclass(frozen=True)
class RegionMetadata:
    doc_id: str
    revision: str
    region_id: str
    page: int
    bbox: tuple[float, float, float, float]

    def to_aad(self) -> bytes:
        payload = {
            "doc_id": self.doc_id,
            "revision": self.revision,
            "region_id": self.region_id,
            "page": self.page,
            "bbox": [round(coord, 4) for coord in self.bbox],
        }
        return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


@dataclass
class EncryptedRegionPacket:
    region_id: str
    nonce: bytes
    ciphertext: bytes
    aad: bytes
    depends_on: List[str]


def pad_payload(plaintext: bytes, bucket_size: int = BUCKET_SIZE) -> bytes:
    """Pads plaintext with a 4-byte big-endian length prefix to uniform bucket sizes."""
    length_prefix = struct.pack(">I", len(plaintext))
    raw = length_prefix + plaintext
    remainder = len(raw) % bucket_size
    pad_len = 0 if remainder == 0 else (bucket_size - remainder)
    return raw + os.urandom(pad_len)


def unpad_payload(padded: bytes) -> bytes:
    """Validates length prefix and extracts original plaintext."""
    if len(padded) < 4:
        raise ValueError("Corrupted padded payload: too short")
    (orig_len,) = struct.unpack(">I", padded[:4])
    if orig_len > len(padded) - 4:
        raise ValueError("Corrupted padded payload: invalid length header")
    return padded[4 : 4 + orig_len]


def derive_entangled_key(
    base_key: bytes,
    dependency_keys: Dict[str, bytes],
    region_id: str,
) -> bytes:
    """
    Mathematically binds a region's decryption key to its required context keys.
    If any dependency key is missing or altered, decryption fails.
    """
    if not dependency_keys:
        return base_key

    ordered_material = bytearray(base_key)
    for dep_id in sorted(dependency_keys.keys()):
        ordered_material.extend(dep_id.encode("utf-8"))
        ordered_material.extend(dependency_keys[dep_id])

    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=KEY_SIZE,
        salt=None,
        info=f"regionvault-entangle:{region_id}".encode("utf-8"),
    )
    return hkdf.derive(bytes(ordered_material))


def encrypt_region(
    plaintext: str,
    meta: RegionMetadata,
    base_key: bytes,
    dependency_keys: Optional[Dict[str, bytes]] = None,
) -> EncryptedRegionPacket:
    """Encrypts a document region with uniform padding, AAD binding, and optional key entanglement."""
    deps = dependency_keys or {}
    effective_key = derive_entangled_key(base_key, deps, meta.region_id)
    nonce = os.urandom(NONCE_SIZE)
    aad = meta.to_aad()
    padded = pad_payload(plaintext.encode("utf-8"))

    ciphertext = AESGCM(effective_key).encrypt(nonce, padded, aad)
    return EncryptedRegionPacket(
        region_id=meta.region_id,
        nonce=nonce,
        ciphertext=ciphertext,
        aad=aad,
        depends_on=sorted(deps.keys()),
    )


def decrypt_region(
    packet: EncryptedRegionPacket,
    base_key: bytes,
    resolved_dependency_keys: Optional[Dict[str, bytes]] = None,
) -> str:
    """Decrypts a region packet only if AAD matches and all dependency keys are present."""
    deps = resolved_dependency_keys or {}
    if sorted(deps.keys()) != packet.depends_on:
        raise PermissionError(
            f"Missing required context keys for {packet.region_id}: "
            f"expected {packet.depends_on}, got {sorted(deps.keys())}"
        )

    effective_key = derive_entangled_key(base_key, deps, packet.region_id)
    padded = AESGCM(effective_key).decrypt(packet.nonce, packet.ciphertext, packet.aad)
    return unpad_payload(padded).decode("utf-8")
