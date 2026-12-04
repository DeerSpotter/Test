"""Run python compare_archives.py INPUT.pdf with Godot 4 on PATH."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import tempfile
from time import perf_counter

import fitz
from persistent_demo import demo
from region_store import Store, build, create_key, native_fields


def compare(source):
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    with fitz.open(stream=raw, filetype="pdf") as pdf:
        expected = list(native_fields(pdf))
    runs = []
    with tempfile.TemporaryDirectory() as folder:
        key = Path(folder) / "master"
        create_key(key)
        master = key.read_bytes()
        for i, version in enumerate((1, 2, 2, 1, 1, 2)):
            path = Path(folder) / f"{i}.sqlite"
            start = perf_counter()
            with fitz.open(stream=raw, filetype="pdf") as pdf:
                receipt = build(path, master, digest, "demo-1", native_fields(pdf), version)
            elapsed = (perf_counter()-start)*1000
            archive = receipt["archive"]
            with closing(Store(path, master, archive, "demo-1")) as store:
                grants = set(store.handles)
                for handle, field in zip(store.handles, expected, strict=True):
                    actual = store.read(handle, grants)
                    if actual != dict(field, document=digest, rev="demo-1", region=handle):
                        raise AssertionError("Field round trip failed")
                packet_bytes = store.db.execute("SELECT sum(length(packet)) FROM records").fetchone()[0]
            report = demo(path, key, archive, "demo-1")
            runs.append(dict(version=version, import_ms=round(elapsed, 2), bytes=path.stat().st_size,
                             packet_bytes=packet_bytes, verified=len(expected), godot=report))
    return dict(source_sha256=digest, source_bytes=len(raw), runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    print(json.dumps(compare(parser.parse_args().pdf), indent=2))
