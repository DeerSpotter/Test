"""Local RSA distribution experiment on real PDF geometry with synthetic grants."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import secrets
from statistics import median
import struct
from time import perf_counter

import fitz
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from regionvault.store import canonical, native_fields

OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32)
ROLES = (1, 2, 4)
ENTRY = struct.Struct(">I32s")


def index(i):
    return struct.pack(">I", i)


def encrypt(key, data, context):
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(key).encrypt(nonce, data, context)


def decrypt(key, packet, context):
    return AESGCM(key).decrypt(packet[:12], packet[12:], context)


def pack(entries):
    return b"".join(ENTRY.pack(i, key) for i, key in entries.items())


def seal(public, entries):
    key = secrets.token_bytes(32)
    return public.encrypt(key, OAEP) + encrypt(key, pack(entries), b"bundle")


def unseal(private, packet):
    size = private.key_size // 8
    key = private.decrypt(packet[:size], OAEP)
    return dict(ENTRY.iter_unpack(decrypt(key, packet[size:], b"bundle")))


def tree(packets):
    levels = [[sha256(b"\x00" + index(i) + p).digest() for i, p in enumerate(packets)]]
    while len(levels[-1]) > 1:
        row = levels[-1]
        levels.append(
            [
                sha256(b"\x01" + row[i] + row[min(i + 1, len(row) - 1)]).digest()
                for i in range(0, len(row), 2)
            ]
        )
    return levels


def proof(levels, i):
    siblings = []
    for row in levels[:-1]:
        siblings.append(row[min(i ^ 1, len(row) - 1)])
        i //= 2
    return siblings


def check_proof(root, i, packet, siblings):
    node = sha256(b"\x00" + index(i) + packet).digest()
    for sibling in siblings:
        pair = sibling + node if i % 2 else node + sibling
        node = sha256(b"\x01" + pair).digest()
        i //= 2
    if node != root:
        raise ValueError("Incorrect inclusion proof")


def partition(ids, positions, limit, spatial):
    if len(ids) <= limit:
        yield ids
        return
    ordered = ids
    if spatial:
        axis = max(
            range(3),
            key=lambda a: max(positions[i][a] for i in ids) - min(positions[i][a] for i in ids),
        )
        ordered = sorted(ids, key=lambda i: positions[i][axis])
    mid = len(ids) // 2
    yield from partition(ordered[:mid], positions, limit, spatial)
    yield from partition(ordered[mid:], positions, limit, spatial)


def groups(masks, positions, spatial, limit=64):
    buckets = defaultdict(list)
    for i, mask in enumerate(masks):
        buckets[mask].append(i)
    for ids in buckets.values():
        yield from partition(ids, positions, limit, spatial)


def tune(masks, positions, requests, spatial):
    # Estimate cold supplier key bytes using the same wire accounting as retrieve.
    costs = {}
    for limit in (8, 16, 32, 64, 128, 256, 512):
        chunks = list(groups(masks, positions, spatial, limit))
        route = {i: g for g, ids in enumerate(chunks) for i in ids}
        count = sum(bool(masks[ids[0]] & 2) for ids in chunks)
        envelope = 384 + 28 + ENTRY.size * count
        sizes = []
        for ids in requests:
            touched = {route[i] for i in ids}
            sizes.append(
                envelope + 4 * len(ids) + sum(36 + ENTRY.size * len(chunks[g]) for g in touched)
            )
        costs[limit] = median(sizes)
    return min(costs, key=costs.get), costs


def queries(positions, masks):
    allowed = [i for i, m in enumerate(masks) if m & 2]
    for center in random.Random(247).sample(allowed, min(64, len(allowed))):

        def distance(i):
            return sum((x - y) ** 2 for x, y in zip(positions[i], positions[center]))

        yield sorted(allowed, key=distance)[:16]


def milliseconds(start):
    return round((perf_counter() - start) * 1000, 3)


def trial(mode, positions, masks, requests, users, signer, digest, raw, limit):
    per_field = mode == "individual"
    grouped = mode in ("permission", "spatial", "signed_spatial")
    signed = mode == "signed_spatial"
    keys = [secrets.token_bytes(32) for _ in raw]
    packets = [encrypt(k, v, digest + index(i)) for i, (k, v) in enumerate(zip(keys, raw))]
    public = {r: k.public_key() for r, k in users.items()}
    start = perf_counter()
    directory = {}
    routing = {}
    grants = {r: {} for r in ROLES}
    if grouped:
        for g, ids in enumerate(groups(masks, positions, mode != "permission", limit)):
            key = secrets.token_bytes(32)
            directory[g] = encrypt(key, pack({i: keys[i] for i in ids}), digest + index(g))
            for i in ids:
                routing[i] = g
            for r in ROLES:
                if masks[ids[0]] & r:
                    grants[r][g] = key
    else:
        for r in ROLES:
            grants[r] = {i: k for i, k in enumerate(keys) if masks[i] & r}
    if per_field:
        envelopes = {
            r: {i: public[r].encrypt(k, OAEP) for i, k in grants[r].items()} for r in ROLES
        }
        envelope_bytes = sum(4 + len(p) for e in envelopes.values() for p in e.values())
    else:
        envelopes = {r: seal(public[r], grants[r]) for r in ROLES}
        envelope_bytes = sum(map(len, envelopes.values()))
    signature = b""
    if signed:
        levels = tree(packets)
        root = levels[-1][0]
        signature = signer.sign(digest + index(len(raw)) + root, PSS, hashes.SHA256())
        verifier = signer.public_key()
    result = dict(
        group_limit=limit if grouped else None,
        distribution_ms=milliseconds(start),
        rsa_wraps=sum(map(len, grants.values())) if per_field else 3,
        recipient_bytes=envelope_bytes,
        groups=len(directory),
        shared_directory_bytes=sum(8 + len(v) for v in directory.values()) + 4 * len(routing),
        signature_and_root_bytes=len(signature) + (32 if signed else 0),
    )
    result["total_key_and_proof_storage"] = (
        envelope_bytes
        + result["shared_directory_bytes"]
        + result["signature_and_root_bytes"]
        + (sum(map(len, levels[:-1])) * 32 if signed else 0)
    )

    def retrieve(role, ids):
        if per_field:
            selected = {i: users[role].decrypt(envelopes[role][i], OAEP) for i in ids}
            size = sum(4 + len(envelopes[role][i]) for i in ids)
        else:
            selected = unseal(users[role], envelopes[role])
            size = len(envelopes[role])
        if grouped:
            expanded = {}
            for g in {routing[i] for i in ids}:
                body = decrypt(selected[g], directory[g], digest + index(g))
                expanded.update(ENTRY.iter_unpack(body))
                size += 8 + len(directory[g])
            selected = expanded
            size += 4 * len(ids)
        if signed:
            verifier.verify(signature, digest + index(len(raw)) + root, PSS, hashes.SHA256())
            size += len(signature) + 32
        for i in ids:
            if signed:
                siblings = proof(levels, i)
                check_proof(root, i, packets[i], siblings)
                size += len(siblings) * 32
            if decrypt(selected[i], packets[i], digest + index(i)) != raw[i]:
                raise AssertionError("Field differs from source")
        return size, selected

    start = perf_counter()
    for r in ROLES:
        expected = {i for i, m in enumerate(masks) if m & r}
        _, recovered = retrieve(r, sorted(expected))
        if r == 2:
            warm_keys = recovered
        if set(recovered) != expected or set(recovered.values()) != {keys[i] for i in expected}:
            raise AssertionError("Grant mismatch")
    result["all_roles_read_ms"] = milliseconds(start)
    times, sizes = [], []
    for ids in requests:
        start = perf_counter()
        size, _ = retrieve(2, ids)
        times.append(milliseconds(start))
        sizes.append(size)
    result.update(
        median_query_ms=round(median(times), 3), median_query_overhead_bytes=median(sizes)
    )

    # Warm recipient already has the complete authorized key set and verified root.
    warm = []
    for ids in requests:
        start = perf_counter()
        for i in ids:
            if signed:
                check_proof(root, i, packets[i], proof(levels, i))
            if decrypt(warm_keys[i], packets[i], digest + index(i)) != raw[i]:
                raise AssertionError("Cached read differs from source")
        warm.append((perf_counter() - start) * 1e6)
    result["warm_query_us"] = round(median(warm), 2)

    # Remove one supplier grant in the next snapshot. Leave old snapshots readable.
    i = requests[0][0]
    start = perf_counter()
    replacement = secrets.token_bytes(32)
    packets[i] = encrypt(replacement, raw[i], digest + index(i))
    survivors = [r for r in ROLES if r != 2 and masks[i] & r]
    update_bytes = len(packets[i])
    if grouped:
        old = routing[i]
        members = {j: keys[j] for j in routing if routing[j] == old and j != i}
        group_key = grants[1][old]
        directory[old] = encrypt(group_key, pack(members), digest + index(old))
        new = len(directory)
        routing[i] = new
        new_key = secrets.token_bytes(32)
        directory[new] = encrypt(new_key, pack({i: replacement}), digest + index(new))
        update_bytes += 20 + len(directory[old]) + len(directory[new])
        for r in survivors:
            grants[r][new] = new_key
    elif not per_field:
        del grants[2][i]
        for r in survivors:
            grants[r][i] = replacement
    if per_field:
        del envelopes[2][i]
        for r in survivors:
            envelopes[r][i] = public[r].encrypt(replacement, OAEP)
            update_bytes += 4 + len(envelopes[r][i])
    else:
        affected = survivors if grouped else survivors + [2]
        for r in affected:
            envelopes[r] = seal(public[r], grants[r])
            update_bytes += len(envelopes[r])
    if signed:
        levels = tree(packets)
        root = levels[-1][0]
        signature = signer.sign(digest + index(len(raw)) + root, PSS, hashes.SHA256())
        update_bytes += len(signature) + 32 * len(levels)
    result.update(update_ms=milliseconds(start), update_bytes=update_bytes)
    for r in ROLES:
        expected = {j for j, m in enumerate(masks) if m & r and (r != 2 or j != i)}
        _, recovered = retrieve(r, sorted(expected))
        if set(recovered) != expected or (replacement in recovered.values()) != (r in survivors):
            raise AssertionError("Updated grant mismatch")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    data = args.pdf.read_bytes()
    with fitz.open(stream=data, filetype="pdf") as pdf:
        fields = list(native_fields(pdf))
    positions = [(f["page"] * 10000, f["bounds"][0], f["bounds"][1]) for f in fields]
    raw = [canonical(f) for f in fields]
    users = {r: rsa.generate_private_key(public_exponent=65537, key_size=3072) for r in ROLES}
    signer = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    order = sorted(range(len(raw)), key=positions.__getitem__)
    masks = [1] * len(raw)
    for rank, i in enumerate(order):
        masks[i] |= (2 if rank % 100 < 60 else 0) | (4 if rank % 100 >= 30 else 0)
    report = dict(fields=len(raw), source=sha256(data).hexdigest(), cases={})
    for scenario in ("ordered", "shuffled"):
        if scenario == "shuffled":
            random.Random(921).shuffle(masks)
        requests = list(queries(positions, masks))
        train, held_out = requests[:32], requests[32:]
        if len(held_out) != 32:
            raise ValueError("Benchmark needs at least 64 supplier fields")
        tuning_start = perf_counter()
        by_order = tune(masks, positions, train, False)
        by_space = tune(masks, positions, train, True)
        report["cases"][scenario] = dict(
            tuning_ms=milliseconds(tuning_start),
            permission_training_bytes=by_order[1],
            spatial_training_bytes=by_space[1],
        )
        for mode in ("individual", "bundle", "permission", "spatial", "signed_spatial"):
            limit = by_order[0] if mode == "permission" else by_space[0]
            result = trial(
                mode, positions, masks, held_out, users, signer, sha256(data).digest(), raw, limit
            )
            report["cases"][scenario][mode] = result
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
