"""Only a complete, pristine volunteer assignment can skip unrelated PR work."""
import contextlib
import io
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import draft_ci as scope


class DraftScope(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.base = self.git("write-tree")
        self.drafts = self.root / "contributions/drafts"
        self.drafts.mkdir(parents=True)
        self.keys = [f"R42L{i}" for i in range(7, 19)]
        self.inventory = {k: dict(context="body", path=["heading"], text="@ 1. חוק")
                          for k in self.keys}

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root).decode().strip()

    def snapshot(self):
        self.git("add", "-A")
        return self.git("write-tree")

    def write(self, *keys):
        for key in keys:
            (self.drafts / f"{key}.json").write_text("{}", encoding="utf-8")
        return self.snapshot()

    def select(self, head, base=None):
        with patch.object(scope.contribute, "inventory", return_value=self.inventory):
            return scope.batch(self.root, base or self.base, head)

    def test_source_order_and_supported_sizes(self):
        for n in (1, 5, 10):
            head = self.write(*self.keys[:n])
            self.assertEqual(self.select(head), self.keys[:n])
        # Uncommitted files never decide the tree comparison.
        (self.root / "unrelated").write_text("untracked")
        self.assertEqual(self.select(head), self.keys[:10])

    def test_no_batch_for_gaps_headings_notices_or_unknown_sources(self):
        self.assertFalse(self.select(self.base))
        self.assertFalse(self.select(self.write(*self.keys[:2])))
        self.assertFalse(self.select(self.write(*self.keys[3:6])))
        head = self.write(self.keys[2])
        self.assertFalse(self.select(head))  # six additions
        (self.drafts / f"{self.keys[5]}.json").unlink()
        head = self.snapshot()
        self.assertEqual(self.select(head), self.keys[:5])
        item = self.inventory[self.keys[2]]
        item["path"] = ["another heading"]
        self.assertFalse(self.select(head))
        item.update(path=["heading"], text="@ 1. : ((בוטל))")
        self.assertFalse(self.select(head))
        del self.inventory[self.keys[2]]
        self.assertFalse(self.select(head))

    def test_modified_deleted_renamed_mixed_changes_use_full_ci(self):
        key, other = self.keys[:2]
        first = self.write(key)
        path = self.drafts / f"{key}.json"
        path.write_text('{"change":true}')
        self.assertFalse(self.select(self.snapshot(), first))
        self.assertFalse(self.select(self.base, first))
        path.rename(self.drafts / f"{other}.json")
        self.assertFalse(self.select(self.snapshot(), first))
        self.write(*self.keys[2:5])
        (self.root / "tools").mkdir()
        (self.root / "tools/draft_ci.py").write_text("raise AssertionError()")
        # Four ordinary draft additions + one program still cannot be a batch.
        self.assertFalse(self.select(self.snapshot()))

    def test_only_ordinary_files_with_exact_canonical_paths(self):
        path = self.drafts / f"{self.keys[0]}.json"
        path.symlink_to("target")
        self.assertFalse(self.select(self.snapshot()))
        path.unlink()
        self.write(self.keys[0])
        self.git("update-index", "--chmod=+x", str(path))
        self.assertFalse(self.select(self.git("write-tree")))
        path.unlink()
        for name in ("R042L7.json", "R42L7.json\n", "R42L7.json.bak", "R42L7.JSON",
                     "R42L7.json\nkeys=R42L7", "nested/R42L7.json"):
            path = self.drafts / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("{}")
            self.assertFalse(self.select(self.snapshot()))
            path.unlink()

    def test_incomplete_and_ambiguous_diffs(self):
        row = (b":000000 100644 " + b"0" * 40 + b" " + b"a" * 40
               + b" A\0contributions/drafts/R42L7.json\0")
        self.assertEqual(scope.additions(row), {"R42L7"})
        for malformed in (b"", row[:-1], row * 5, row + b"other\0",
                          row.replace(b"a" * 40, b"a" * 12)):
            self.assertFalse(scope.additions(malformed))

    def test_special_interactions_and_unavailable_history(self):
        key = next(iter(scope.LINKED))
        self.inventory[key] = self.inventory[self.keys[0]]
        self.assertFalse(self.select(self.write(key)))
        with patch.object(sys, "argv", ["script", str(self.root), self.base, "missing"]), \
                patch.object(scope, "batch", side_effect=subprocess.CalledProcessError(1, "git")), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            scope.main()
        self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
