import os
import pytest
from cryptography.exceptions import InvalidTag
from regionvault.crypto import (
    BUCKET_SIZE,
    RegionMetadata,
    decrypt_region,
    encrypt_region,
)


def test_uniform_512_byte_padding():
    key = os.urandom(32)
    meta_short = RegionMetadata("doc1", "v1", "r1", 1, (0, 0, 10, 10))
    meta_long = RegionMetadata("doc1", "v1", "r2", 1, (0, 20, 100, 40))

    pkt_short = encrypt_region("5", meta_short, key)
    pkt_long = encrypt_region("A" * 300, meta_long, key)

    # Both payloads fit inside a single 512-byte bucket (+ 16-byte GCM auth tag)
    assert len(pkt_short.ciphertext) == BUCKET_SIZE + 16
    assert len(pkt_long.ciphertext) == BUCKET_SIZE + 16
    assert decrypt_region(pkt_short, key) == "5"
    assert decrypt_region(pkt_long, key) == "A" * 300


def test_aad_prevents_packet_swapping_or_coordinate_tampering():
    key = os.urandom(32)
    meta = RegionMetadata("doc1", "v1", "r1", 1, (10.0, 20.0, 50.0, 60.0))
    pkt = encrypt_region("42.7", meta, key)

    # Simulate an attacker altering the bounding box in AAD
    tampered_meta = RegionMetadata("doc1", "v1", "r1", 1, (10.0, 20.0, 50.0, 99.0))
    pkt.aad = tampered_meta.to_aad()

    with pytest.raises(InvalidTag):
        decrypt_region(pkt, key)


def test_hkdf_entanglement_blocks_out_of_context_decryption():
    unit_key = os.urandom(32)
    val_key = os.urandom(32)
    wrong_key = os.urandom(32)

    val_meta = RegionMetadata("doc1", "v1", "r_val", 1, (10, 10, 40, 20))
    pkt = encrypt_region("42.7", val_meta, val_key, dependency_keys={"r_unit": unit_key})

    # Fails if unit key is omitted
    with pytest.raises(PermissionError):
        decrypt_region(pkt, val_key)

    # Fails cryptographic authentication if an incorrect unit key is supplied
    with pytest.raises(InvalidTag):
        decrypt_region(pkt, val_key, {"r_unit": wrong_key})

    # Succeeds only when exact dependency keys match
    assert decrypt_region(pkt, val_key, {"r_unit": unit_key}) == "42.7"
