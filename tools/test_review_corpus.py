"""Exercise reviewer expectations even on a PR which only changes checking code."""
from importlib.util import find_spec
import json
import re
import unittest

import contribute
import rule_drafts
from validation import ROOT

if find_spec("z3"):
    import review_drafts


class ReviewerCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = contribute.inventory()
        cls.saved = json.loads((ROOT / "contributions/review-cases.json").read_bytes(),
                               object_pairs_hook=rule_drafts.unique_fields)

    def test_wave_coverage_and_source_anchors(self):
        delta = json.loads((ROOT / "contributions/consequences/wave.json").read_bytes())
        changes = set(delta["added"]) | set(delta["revised"])
        self.assertEqual(len(changes), 3217)
        self.assertFalse(changes - self.saved.keys())
        for key in sorted(changes):
            with self.subTest(key=key):
                entry = self.saved[key]
                self.assertEqual(entry["source"], self.queue[key]["source"])
                self.assertTrue(entry["cases"])
                basis = entry["basis"]
                self.assertIn(basis, {"section", "reassessed", "numeric", "interface-scope",
                                      "role-cue", "subject-cue", "event-cue"})
                if basis.endswith("-cue") or basis == "interface-scope":
                    anchor = re.search("«([^»]+)»", entry["cases"][0]["reason"])
                    self.assertIsNotNone(anchor)
                    self.assertIn(anchor[1], " ".join(self.queue[key]["text"].split()))

    @unittest.skipUnless(find_spec("z3"), "Install the discovery solver to replay reviewer cases")
    def test_all_committed_expectations(self):
        suite = review_drafts.load_cases(self.queue)
        for key, cases in suite.items():
            with self.subTest(key=key):
                record = rule_drafts.read_draft(contribute.DRAFTS / f"{key}.json")
                self.assertEqual(record["source"], self.queue[key]["source"])
                findings = review_drafts.scope_checks(record, cases)
                self.assertEqual([f for f in findings if f["code"] in
                                  {"case-mapping", "review-case"}], [])
