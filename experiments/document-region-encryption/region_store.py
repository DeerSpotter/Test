"""Immutable encrypted region archive. Only the trusted service opens the key file."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
from time import perf_counter

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap
from run import canonical, Denied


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


def binding(archive, handle):
    return canonical(["region-store-v1", archive, handle])


def insert(db, master, archive, handle, payload):
    key = AESGCM.generate_key(bit_length=256)
    nonce = secrets.token_bytes(12)
    body = canonical(payload)
    padded = len(body).to_bytes(4, "big") + body
    padded += secrets.token_bytes(-len(padded) % 256)
    packet = AESGCM(key).encrypt(nonce, padded, binding(archive, handle))
    db.execute("INSERT INTO records VALUES (?, ?, ?)",
               (handle, aes_key_wrap(master, key), nonce + packet))


def read_record(db, master, archive, handle):
    row = db.execute("SELECT wrapped, packet FROM records WHERE handle=?", (handle,)).fetchone()
    if row is None:
        raise Denied("Record unavailable")
    wrapped, packet = row
    key = aes_key_unwrap(master, wrapped)
    plain = AESGCM(key).decrypt(packet[:12], packet[12:], binding(archive, handle))
    length = int.from_bytes(plain[:4], "big")
    if length > len(plain)-4:
        raise ValueError("Invalid record length")
    return json.loads(plain[4:4+length])


def build(path, master, digest, revision, fields):
    archive = secrets.token_hex(16)
    handles = []

    def write(stage):
        with closing(sqlite3.connect(stage)) as db, db:
            db.execute("CREATE TABLE records(handle TEXT PRIMARY KEY, wrapped BLOB, packet BLOB)")
            db.execute("CREATE TABLE identity(archive TEXT PRIMARY KEY)")
            db.execute("INSERT INTO identity VALUES (?)", (archive,))
            for field in fields:
                handle = secrets.token_hex(16)
                insert(db, master, archive, handle, field)
                handles.append(handle)
            if not handles:
                raise ValueError("No regions to store")
            insert(db, master, archive, "manifest",
                   dict(document=digest, revision=revision, handles=handles))
    publish(path, write)
    return dict(archive=archive, document=digest, revision=revision, count=len(handles))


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
            manifest = read_record(self.db, master, expected_archive, "manifest")
            if manifest["revision"] != expected_revision:
                raise Denied("Revision mismatch")
            self.revision = expected_revision
            self.document = manifest["document"]
            self.handles = tuple(manifest["handles"])
            self.members = frozenset(self.handles)
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    def read(self, handle, grants):
        if handle not in grants or handle not in self.members:
            raise Denied("Access denied")
        field = read_record(self.db, self.master, self.archive, handle)
        return dict(field, document=self.document, rev=self.revision, region=handle)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["key", "import"])
    parser.add_argument("key", type=Path)
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--revision")
    args = parser.parse_args()
    if args.operation == "key":
        create_key(args.key)
    else:
        if not (args.pdf and args.out and args.revision):
            parser.error("import requires --pdf, --out and --revision")
        import fitz
        start = perf_counter()
        raw = args.pdf.read_bytes()
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            receipt = build(args.out, args.key.read_bytes(), hashlib.sha256(raw).hexdigest(),
                            args.revision, native_fields(pdf))
        receipt.update(import_ms=round(1000*(perf_counter()-start), 2),
                       archive_bytes=args.out.stat().st_size, pdf_bytes=len(raw))
        print(json.dumps(receipt))
