"""One-way import of the supplied RegionArchive SQLite format from a trusted operator."""
from contextlib import closing
import json
import sqlite3

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .crypto import EncryptedRegionPacket, decrypt_region
from .review import build_reviewed
from .store import Denied


def migrate(source, target, master, document, revision):
    cipher = AESGCM(master)
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        row = db.execute("SELECT manifest_nonce, manifest_ct FROM manifest WHERE doc_id=? AND revision=?",
                         (document, revision)).fetchone()
        if row is None:
            raise Denied("Legacy document or revision mismatch")
        aad = f"manifest:{document}:{revision}".encode()
        manifest = json.loads(cipher.decrypt(row[0], row[1], aad))
        rows = db.execute("SELECT region_id, alias, wrapped_key, nonce, ciphertext, aad, depends_on FROM regions").fetchall()
    if manifest != dict(doc_id=document, revision=revision, handles=sorted(row[0] for row in rows)):
        raise ValueError("Legacy manifest mismatch")
    keys = {}
    for handle, _, wrapped, *_ in rows:
        aad = f"wrap:{document}:{handle}".encode()
        keys[handle] = cipher.decrypt(wrapped[:12], wrapped[12:], aad)
    fields = []
    for handle, alias, _, nonce, ciphertext, aad, raw_deps in rows:
        deps = json.loads(raw_deps)
        packet = EncryptedRegionPacket(handle, nonce, ciphertext, aad, sorted(deps))
        value = decrypt_region(packet, keys[handle], {d: keys[d] for d in deps})
        meta = json.loads(aad)
        if (meta["doc_id"], meta["revision"], meta["region_id"]) != (document, revision, handle):
            raise Denied("Legacy region identity mismatch")
        fields.append(dict(id=handle, alias=alias, value=value, page=meta["page"]-1,
                           bounds=meta["bbox"], depends_on=deps))
    return build_reviewed(target, master, "legacy-id:"+document, revision, fields)
