"""Read an existing archive through the two-role local Godot test harness."""
import argparse
from contextlib import closing
import json
from pathlib import Path
from time import perf_counter

from region_store import Store, canonical
from speed_broker import serve


def demo(path, key, archive, revision):
    start = perf_counter()
    with closing(Store(path, key.read_bytes(), archive, revision)) as store:
        stats = dict(reopen_ms=round((perf_counter()-start)*1000, 3),
                     records=len(store.handles),
                     map_payload_bytes=len(canonical(dict(handles=store.handles, revision=revision))))
        return serve(store.handles, store.read, stats, revision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive_file", type=Path)
    parser.add_argument("key_file", type=Path)
    parser.add_argument("expected_archive")
    parser.add_argument("expected_revision")
    args = parser.parse_args()
    print(json.dumps(demo(args.archive_file, args.key_file, args.expected_archive,
                          args.expected_revision), indent=2))
