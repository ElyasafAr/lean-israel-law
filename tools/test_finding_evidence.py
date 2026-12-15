"""Reconcile every compact item with its source export and revision."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest

from finding_evidence import BASE_COMMIT, ROOT, batches, compact_item, published, read
from link_trace import export
from proof_inputs import fingerprint


class PublishedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = published()
        cls.rows = cls.meta.rows

    def test_versioned_ids_and_publication_pins(self):
        self.assertEqual(len(self.rows), len({v["finding_id"] for v in self.rows.values()}))
        self.assertEqual(self.meta.proof_digest, fingerprint())
        self.assertTrue(all(v["link_id"] is None for v in self.rows.values()))
        if self.meta.csv_commit != BASE_COMMIT:
            return
        self.assertEqual(len(self.rows), 7331)
        row = self.rows["external-faults", 2]
        self.assertEqual((row["source"]["native_id"], row["source"]["revision"]), (248, 3081404))
        self.assertEqual(row["source"]["line"], 957)
        self.assertIsNone(row["source"]["digest"])
        self.assertEqual(row["citation"]["candidates"], ["חוק הביטוח הלאומי"])
        self.assertEqual(row["explanation"], "year_conflict")
        self.assertEqual(row["machine_result"], "unmatched")
        self.assertEqual(row["provenance"]["proof_inputs_sha256"], fingerprint())
        self.assertEqual(row["review"]["status"], "unreviewed")
        self.assertEqual(self.rows["ambiguous-sections", 2]["citation"]["candidates"], ["body", "sch2"])
        self.assertIsNone(self.rows["ambiguous-sections", 2]["provenance"]["proof_inputs_sha256"])
        gap = self.rows["registry-in-force-without-text", 2]
        self.assertEqual(gap["source"]["registry_id"], 2000822)
        self.assertIsNone(gap["source"]["revision"])
        self.assertIsNone(gap["provenance"]["registry_as_of"])
        self.assertEqual(self.rows["not-in-force-refs", 2]["machine_result"], "unchecked")

    def test_all_paged_evidence_joins_to_one_csv_line(self):
        expected = {}
        for item in self.rows.values():
            key = item["category"]
            fields = item["export"]["fields"]
            if key == "unchecked" or key == "duplicates" and (
                    fields["context"] != "body" or fields["where"] != "same heading"):
                continue
            expected[key, item["export"]["line"]] = compact_item(item)
        directory = ROOT / "docs/data/evidence"
        pages = Counter()
        for path in sorted(directory.glob("*.json")):
            page = read(path)
            key = page["type"]
            self.assertEqual(path.name, f'{key}-{page["page"]}.json')
            self.assertEqual(page["csv_commit"], self.meta.csv_commit)
            self.assertEqual(page["snapshot"], self.meta.snapshot)
            self.assertEqual(page["proof_digest"], self.meta.proof_digest)
            self.assertLessEqual(len(page["groups"]), 25)
            for group in page["groups"]:
                pages[key] += 1
                self.assertTrue(group)
                for item in group:
                    self.assertEqual(expected.pop((key, item["line"])), item)
        self.assertFalse(expected)
        data = read(ROOT / "docs/data/results.json")
        self.assertEqual(pages, {k: v["total"] for k, v in data.items() if isinstance(v, dict) and "rows" in v})

    def test_group_boundaries_never_split_an_occurrence_or_drop_a_row(self):
        groups = [[1] * 231, [2] * 208, [3] * 42, [4]] + [[5]] * 25
        self.assertEqual([len(x) for x in batches(groups)], [1, 2, 25, 1])

    def test_registry_input_is_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "registry.json"
            path.write_text("[]")
            with self.assertRaisesRegex(ValueError, "input"):
                export(path, sample=path.with_name("sample"), registry=path)
            self.assertEqual(path.read_text(), "[]")
