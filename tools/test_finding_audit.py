"""Regression checks for a publication and the preserved reporting baseline."""
from copy import deepcopy
import unittest

from finding_audit import BASELINE, ambiguity, differences, inventory, read
from parse import parse_page
from refs import decode


class FindingAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = read(BASELINE)
        cls.current = inventory()

    def test_same_edition_keeps_every_export_and_count(self):
        # A future edition can still run the reconciliation above. --check
        # explicitly compares any edition to this historical baseline.
        current, baseline = self.current, self.baseline
        if (current["source"]["search_manifest_sha256"] == baseline["source"]["search_manifest_sha256"]
                and current["proof_record"]["inputs_sha256"] == baseline["proof_record"]["inputs_sha256"]):
            changes = differences(current, baseline)
            # Rechecking the same Lean files can legitimately change run metadata.
            self.assertEqual([k for k in changes if k != "proof_record"], [])
            self.assertTrue(current["proof_record"]["matches_inputs"])

    def test_baseline_distinguishes_groups_and_occurrences(self):
        report = self.baseline
        csv = report["csv"]
        self.assertEqual(csv["external-faults.csv"]["rows"], 4610)
        self.assertEqual(csv["external-faults.csv"]["displayed_groups_or_rows"], 1548)
        self.assertEqual(csv["not-in-force-refs.csv"]["rows"], 505)
        self.assertEqual(report["counts"]["executable"]["refs_to_laws_not_in_force"], 1061)
        self.assertEqual(csv["duplicates.csv"]["rows"], 138 + 336 + 496)
        self.assertEqual(csv["duplicates.csv"]["displayed_groups_or_rows"], 138)
        self.assertEqual(csv["registry-in-force-without-text.csv"]["rows"], 12)
        self.assertIsNone(report["source"]["registry_as_of"])

    def test_same_row_count_but_changed_export_is_reported(self):
        updated = deepcopy(self.baseline)
        updated["csv"]["internal-faults.csv"]["sha256"] = "0" * 64
        self.assertEqual(differences(updated, self.baseline), ["internal-faults.csv"])

    def test_link_expansion_is_distinct_from_the_review_row_count(self):
        snapshot = self.baseline["ambiguity"]
        self.assertEqual((snapshot["classified_links"], snapshot["emitted_lookups"]), (809, 811))
        self.assertEqual([r["labels"] for r in snapshot["range_candidates"]], [["2", "8"], ["4", "6"]])
        self.assertEqual(snapshot["extra_identical_rows_retained"], 1)
        page = parse_page(1, "מקור:חוק דוגמה", "@ 2. A\n@ 8. B\n= תוספת =\n"
                          "@ 2. C\n@ 8. D\n[[תקנות 2 עד 8]]")
        result, stats = decode([page], {})
        self.assertEqual(stats["ambiguous"], 1)
        self.assertEqual([r["label"] for r in result["refs"][0]["ambiguous"]], ["2", "8"])

    def test_identical_occurrences_are_not_evidence_of_a_range(self):
        row = ["Example", "sch1:", "3", "סעיף 3", "20"]
        trace = ambiguity([row, row], 2)
        self.assertEqual(trace["range_candidates"], [])
        self.assertEqual(trace["extra_identical_rows_retained"], 1)
        self.assertEqual(trace["emitted_lookups"], 2)
