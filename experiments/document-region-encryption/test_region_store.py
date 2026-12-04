"""Run python -m unittest -v test_region_store with PyMuPDF and cryptography."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.keywrap import InvalidUnwrap
from region_store import Store, build, create_key, Denied


class PersistentRegions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.key_path = root/"master"
        create_key(self.key_path)
        self.master = self.key_path.read_bytes()
        self.path = root/"archive"
        self.fields = [dict(value=v, page=0, bounds=[0, i, 10, i+1])
                       for i, v in enumerate(["42.7 Pa", "PRIVATE-ORCHID-971"])]
        self.id = build(self.path, self.master, "source", "B", self.fields)["archive"]

    def test_restart_and_revocation(self):
        with closing(Store(self.path, self.master, self.id, "B")) as store:
            first, second = store.handles
        with closing(Store(self.path, self.master, self.id, "B")) as store:
            grants = {first}
            self.assertEqual(store.read(first, grants)["value"], "42.7 Pa")
            self.assertRaises(Denied, store.read, second, grants)
            grants.clear()
            self.assertRaises(Denied, store.read, first, grants)
            self.assertEqual(store.read(second, {second})["value"], self.fields[1]["value"])
        self.assertNotIn(b"PRIVATE-ORCHID-971", self.path.read_bytes())

    def test_expected_identity(self):
        self.assertRaises(Denied, Store, self.path, self.master, "another", "B")
        self.assertRaises(Denied, Store, self.path, self.master, self.id, "A")
        self.assertRaises(InvalidUnwrap, Store, self.path, bytes(32), self.id, "B")

    def test_context_binding(self):
        with closing(Store(self.path, self.master, self.id, "B")) as store:
            first, second = store.handles
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE records SET (wrapped,packet)=(SELECT wrapped,packet FROM records WHERE handle=?) WHERE handle=?", (2,1))
        with closing(Store(self.path, self.master, self.id, "B")) as store:
            self.assertRaises(InvalidTag, store.read, first, {first})

    def test_publish_once(self):
        self.assertRaises(FileExistsError, create_key, self.key_path)
        self.assertRaises(FileExistsError, build, self.path, self.master, "other", "C", self.fields)
        self.assertEqual(self.key_path.read_bytes(), self.master)
        other = self.path.with_name("empty")
        self.assertRaises(ValueError, build, other, self.master, "source", "A", [])
        self.assertFalse(other.exists())


    def test_formats_preserve_fields(self):
        fields = self.fields + [
            dict(value="−5.13 µPa", page=7, bounds=[0.01, 1.125, 10.123456789, 20.0]),
            dict(value="long" * 300, unit="Pa", revision="B"),
        ]
        for version in (1, 2):
            path = self.path.with_name(str(version))
            receipt = build(path, self.master, "source", "B", fields, version)
            with closing(Store(path, self.master, receipt["archive"], "B")) as store:
                for handle, expected in zip(store.handles, fields, strict=True):
                    record = store.read(handle, {handle})
                    self.assertEqual(record, dict(expected, document="source", rev="B", region=handle))
