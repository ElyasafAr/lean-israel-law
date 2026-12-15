"""Offline failure cases for the recovery pins and independent proof record."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from proof_inputs import ROOT
from verify_recovery import verify_fresh_log, verify_pages, verify_registry


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_registry_bytes_and_file_inventory_are_separate_checks(self):
        text = b'[{"id":1}]'
        path = self.root / "table.json"
        path.write_bytes(text)
        sha = hashlib.sha256(text).hexdigest()
        inventory = hashlib.sha256(f"{sha}  table.json\n".encode()).hexdigest()
        pins = dict(checksums_sha256=inventory, files={path.name: dict(rows=1, sha256=sha)})
        self.assertEqual(verify_registry(self.root, pins), inventory)
        with self.assertRaisesRegex(ValueError, "registry inventory"):
            verify_registry(self.root, dict(pins, checksums_sha256="0" * 64))
        path.write_bytes(text.replace(b"1", b"2"))
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            verify_registry(self.root, pins)
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            verify_registry(self.root, pins)

    def test_ordered_pages_and_same_size_substitution(self):
        pages = self.root / "pages"
        pages.mkdir()
        manifest = []
        inventory = hashlib.sha256()
        for key, value in [(1, b"hello"), (3, b"")]:
            name = f"{key}.txt"
            (pages / name).write_bytes(value)
            manifest.append(dict(pageid=key, revid=10 + key, title="Page", bytes=len(value)))
            inventory.update(name.encode() + b"\0" + hashlib.sha256(value).digest())
        (self.root / "manifest.json").write_text(json.dumps(manifest))
        pins = dict(pages_sha256=inventory.hexdigest(), page_files=2, empty_page_ids=[3], instruments=1)
        expected = [("Page", 1, 11)]
        self.assertEqual(verify_pages(self.root, pins, expected), 1)
        with self.assertRaisesRegex(ValueError, "revisions"):
            verify_pages(self.root, pins, [("Page", 1, 18)])
        (pages / "1.txt").write_bytes(b"HELLO")
        with self.assertRaisesRegex(ValueError, "page inventory"):
            verify_pages(self.root, pins, expected)

    def test_old_record_cannot_stand_in_for_new_run(self):
        original = ROOT / "results/build-log.txt"
        with self.assertRaisesRegex(ValueError, "separate replay"):
            verify_fresh_log(original)
        log = self.root / "local"
        log.write_text(original.read_text().replace("PASS Gen/shard-01.lean",
                                                    "PASS Gen/shard-01.lean (already checked)"))
        with self.assertRaisesRegex(ValueError, "cached"):
            verify_fresh_log(log)
        log.write_text("exit status: 0\n")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            verify_fresh_log(log)
