"""Reconstruct the second search and its controls from the public evidence."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class SecondSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT / "site-src/consequences-evidence.zip") as z:
            cls.report = json.loads(z.read("audit.json"))
            cls.search = json.loads(z.read("opponents.json"))
            cls.previous = {tuple(sorted(p["keys"])) for p in json.loads(z.read("candidates.json"))["pairs"]}
            cls.proofs = set(re.findall(r"(?m)^theorem (\w+)", z.read("OpponentSearch.lean").decode()))
            cls.controls = set(re.findall(r"(?m)^theorem (\w+)", z.read("Consequences.lean").decode()))
        cls.baseline = {k for p in cls.report["pairs"][:1179] for k in p["keys"]}
        cls.subjects = cls.report["rules"].keys() - cls.baseline

    def test_one_new_comparison_for_each_subject(self):
        rows = self.search["pairs"]
        self.assertEqual((len(self.previous), len(self.baseline), len(self.subjects)), (34632, 1214, 9425))
        self.assertEqual(Counter(k for r in rows for k in r["selected"]), Counter(self.subjects))
        self.assertEqual(len({tuple(r["keys"]) for r in rows}), len(rows))
        for i, r in enumerate(rows):
            self.assertEqual(r["proof"], i)
            self.assertTrue(self.subjects.intersection(r["keys"]))
            self.assertEqual(r["previous"], tuple(r["keys"]) in self.previous)
            self.assertTrue(r["citations"] or r["selected"])
            for k in r["selected"]:
                self.assertFalse(r["previous"])
                self.assertIn(k, r["keys"])
                ui = [x for x in self.report["rules"][k]["opponents"] if x["selected"]]
                self.assertEqual([x["proof"] for x in ui], [i])
                self.assertEqual(set(r["keys"]), {k, ui[0]["peer"]})
        self.assertEqual(self.search["summary"], self.report["unmatched"]["screen"])
        self.assertEqual(self.search["summary"], dict(subjects=9425, pairs=8378, fresh=8303, citations=1034,
                         linked=4035, releases=408, excluded=383, implicated=23, opposingOverlap=671))

    def test_cross_references_are_present_in_source(self):
        sources = {}
        for row in self.search["pairs"]:
            for c in row["citations"]:
                self.assertIn(c["source"], row["keys"])
                self.assertEqual(len({k.split("L")[0] for k in row["keys"]}), 2)
                rev = c["source"][1:].split("L")[0]
                if rev not in sources:
                    sources[rev] = (ROOT / f"contributions/sources/{rev}.txt").read_text().splitlines()
                self.assertIn(c["citation"], sources[rev][c["line"]-1])

    def test_lean_controls_for_every_pair(self):
        for r in self.search["pairs"]:
            i = r["proof"]
            self.assertEqual(set(r["models"]), {"11", "10", "01", "00"})
            self.assertEqual({s for s,m in r["models"].items() if m is None}, set(r["released"]))
            for state, model in r["models"].items():
                self.assertIn(f"pair{i}_{state}", self.proofs)
                if model is None:
                    self.assertTrue(r["links"])
                    self.assertIn(f"pairIndependent{i}_{state}", self.proofs)
                    model = r["released"][state]
                self.assertEqual(set(model), set(r["keys"]))
        self.assertTrue({"committeeRange", "committeeBoundary", "maintenanceAttachment",
                         "twoNotices", "noticeControls"}.issubset(self.proofs))

    def test_modeled_subset_has_priority_or_reachability_controls(self):
        pairs = self.report["pairs"][1179:1320]
        screened = {tuple(sorted(r["keys"])) for r in self.search["pairs"]}
        self.assertEqual(sum(tuple(sorted(p["keys"])) in screened for p in pairs), 5)
        counts = self.report["unmatched"]
        self.assertEqual(counts["pairs"], [p["id"] for p in pairs])
        self.assertEqual(Counter(p["verdict"] for p in pairs), {"blocked":71,"exclusive":70})
        mapped = self.subjects.intersection(k for p in pairs for k in p["keys"])
        self.assertEqual((len(mapped), len(self.subjects - mapped)), (152, 9273))
        for p in pairs:
            self.assertTrue(mapped.intersection(p["keys"]))
            i = p["id"]
            names = ([f"override{i}", f"control{i}"] if p["verdict"]=="blocked"
                     else [f"reachable{i}_0", f"reachable{i}_1"])
            self.assertTrue({f"raw{i}", *names}.issubset(self.controls), i)
