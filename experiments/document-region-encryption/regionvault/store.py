"""Immutable encrypted region archive. Only the trusted service opens the key file."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import struct
import tempfile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap
from .crypto import derive_entangled_key


class Denied(PermissionError):
    """A requested region or dependency is unavailable."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def publish(path, writer):
    # Publish only closed, complete files. A concurrent creator wins without overwrite.
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        stage = Path(folder) / "stage"
        stage.touch(mode=0o600)
        writer(stage)
        with stage.open("rb") as stream:
            os.fsync(stream.fileno())
        os.link(stage, path)


def create_key(path):
    publish(path, lambda stage: stage.write_bytes(AESGCM.generate_key(bit_length=256)))


WORD = struct.Struct(">I4d")


def encode(payload, handle):
    if handle == "manifest":
        metadata = canonical({k:v for k,v in payload.items() if k != "handles"})
        identifiers = b"".join(bytes.fromhex(h) for h in payload["handles"])
        return len(metadata).to_bytes(4, "big") + metadata + identifiers
    if (set(payload) == {"value", "page", "bounds"} and isinstance(payload["value"], str)
            and type(payload["page"]) is int and 0 <= payload["page"] < 2**32
            and isinstance(payload["bounds"], (tuple, list)) and len(payload["bounds"]) == 4
            and all(type(v) is float for v in payload["bounds"])):
        return b"W" + WORD.pack(payload["page"], *payload["bounds"]) + payload["value"].encode()
    return b"J" + canonical(payload)


def decode(body, handle):
    if handle == "manifest":
        end = 4 + int.from_bytes(body[:4], "big")
        if end >= len(body) or (len(body)-end) % 16:
            raise ValueError("Invalid manifest")
        metadata = json.loads(body[4:end])
        metadata["handles"] = [body[i:i+16].hex() for i in range(end, len(body), 16)]
        return metadata
    if body[:1] == b"W":
        page, *bounds = WORD.unpack_from(body, 1)
        return dict(page=page, bounds=bounds, value=body[1+WORD.size:].decode())
    if body[:1] == b"J":
        return json.loads(body[1:])
    raise ValueError("Unsupported region encoding")


def binding(archive, handle, version):
    return canonical([f"region-store-v{version}", archive, handle])


def insert(db, master, archive, handle, payload, version, slot, *, base=None, dependencies=None):
    base = base if base is not None else AESGCM.generate_key(bit_length=256)
    key = derive_entangled_key(base, dependencies or {}, handle)
    nonce = secrets.token_bytes(12)
    body = canonical(payload) if version == 1 else encode(payload, handle)
    bucket = 256 if version == 1 else 64
    padded = len(body).to_bytes(4, "big") + body
    padded += secrets.token_bytes(-len(padded) % bucket)
    packet = AESGCM(key).encrypt(nonce, padded, binding(archive, handle, version))
    db.execute("INSERT INTO records VALUES (?, ?, ?)",
               (handle if version == 1 else slot, aes_key_wrap(master, base), nonce + packet))


def fetch_packet(db, master, handle, version, slot):
    row = db.execute("SELECT wrapped, packet FROM records WHERE handle=?", (handle if version == 1 else slot,)).fetchone()
    if row is None:
        raise Denied("Record unavailable")
    wrapped, packet = row
    return aes_key_unwrap(master, wrapped), packet


def read_record(db, master, archive, handle, version, slot, *, dependencies=None, bases=None):
    base, packet = fetch_packet(db, master, handle, version, slot)
    if bases is not None:
        bases[handle] = base
    key = derive_entangled_key(base, dependencies or {}, handle)
    plain = AESGCM(key).decrypt(packet[:12], packet[12:], binding(archive, handle, version))
    length = int.from_bytes(plain[:4], "big")
    if length > len(plain)-4:
        raise ValueError("Invalid record length")
    body = plain[4:4+length]
    return json.loads(body) if version == 1 else decode(body, handle)


def build(path, master, digest, revision, fields, version=2, *, graph=None):
    if version not in (1, 2, 3) or (version == 3) != (graph is not None):
        raise ValueError("Unsupported archive version")
    archive = secrets.token_hex(16)
    handles = []

    def write(stage):
        with closing(sqlite3.connect(stage)) as db, db:
            if version >= 2:
                db.execute(f"PRAGMA user_version={version}")
                db.execute("CREATE TABLE records(handle INTEGER PRIMARY KEY, wrapped BLOB, packet BLOB)")
            else:
                db.execute("CREATE TABLE records(handle TEXT PRIMARY KEY, wrapped BLOB, packet BLOB)")
            db.execute("CREATE TABLE identity(archive TEXT PRIMARY KEY)")
            db.execute("INSERT INTO identity VALUES (?)", (archive,))
            manifest = dict(document=digest, revision=revision, handles=handles)
            if graph is None:
                for field in fields:
                    handle = secrets.token_hex(16)
                    insert(db, master, archive, handle, field, version, len(handles)+1)
                    handles.append(handle)
            else:
                # Reviewed archives use opaque IDs throughout the authenticated graph.
                handles.extend(secrets.token_hex(16) for _ in fields)
                bases = [AESGCM.generate_key(bit_length=256) for _ in handles]
                manifest["dependencies"] = {}
                manifest["aliases"] = {}
                for i, (field, indices) in enumerate(zip(fields, graph, strict=True)):
                    handle = handles[i]
                    deps = {handles[j]: bases[j] for j in indices}
                    manifest["dependencies"][handle] = list(deps)
                    manifest["aliases"][handle] = field["alias"]
                    insert(db, master, archive, handle, field, version, i+1,
                           base=bases[i], dependencies=deps)
            if not handles:
                raise ValueError("No regions to store")
            insert(db, master, archive, "manifest", manifest, version, 0)
    publish(path, write)
    return dict(format_version=version, archive=archive, document=digest, revision=revision, count=len(handles))


def native_fields(pdf):
    for page in pdf:
        tokens = page.get_text("words")
        if not tokens:
            raise ValueError(f"Page {page.number+1} has no text. Supply reviewed regions separately.")
        for word in tokens:
            yield dict(value=word[4], page=page.number, bounds=list(word[:4]))


class Store:
    def __init__(self, path, master, expected_archive, expected_revision):
        # The single-request server transfers this read-only connection to its worker thread.
        self.db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, check_same_thread=False)
        self.master = master
        self.archive = expected_archive
        try:
            if self.db.execute("SELECT archive FROM identity").fetchall() != [(expected_archive,)]:
                raise Denied("Archive mismatch")
            stored_version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if stored_version not in (0, 2, 3):
                raise ValueError("Unsupported archive version")
            self.version = stored_version or 1
            manifest = read_record(self.db, master, expected_archive, "manifest", self.version, 0)
            if manifest["revision"] != expected_revision:
                raise Denied("Revision mismatch")
            self.dependencies = manifest.get("dependencies", {})
            self.aliases = manifest.get("aliases", {})
            self.revision = expected_revision
            self.document = manifest["document"]
            self.handles = tuple(manifest["handles"])
            self.slots = {handle:i for i,handle in enumerate(self.handles, 1)}
            if self.version == 3:
                actual = {row[0] for row in self.db.execute("SELECT handle FROM records")}
                if actual != set(range(len(self.handles)+1)):
                    raise ValueError("Archive region set differs from manifest")
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    def authorized(self, requested, grants):
        from graphlib import TopologicalSorter
        pending = list(requested)
        if not pending:
            raise Denied("Access denied")
        required = {}
        while pending:
            handle = pending.pop()
            if handle not in grants or handle not in self.slots:
                raise Denied("Access denied")
            if handle not in required:
                required[handle] = self.dependencies.get(handle, [])
                pending.extend(required[handle])
        return tuple(TopologicalSorter(required).static_order())

    def read_group(self, requested, grants):
        order = self.authorized(requested, grants)
        bases = {}
        result = {}
        for handle in order:
            deps = {dep: bases[dep] for dep in self.dependencies.get(handle, [])}
            field = read_record(self.db, self.master, self.archive, handle, self.version,
                                self.slots[handle], dependencies=deps, bases=bases)
            result[handle] = dict(field, document=self.document, rev=self.revision, region=handle)
        return result

    def read(self, handle, grants):
        if self.dependencies.get(handle):
            raise Denied("Use read_group for dependent fields")
        if handle not in grants or handle not in self.slots:
            raise Denied("Access denied")
        field = read_record(self.db, self.master, self.archive, handle, self.version, self.slots[handle])
        return dict(field, document=self.document, rev=self.revision, region=handle)
