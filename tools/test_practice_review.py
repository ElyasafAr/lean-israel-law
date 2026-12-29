"""Verify the published enforcement review and preserve the earlier decisions."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class PracticeEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT / "site-src/consequences-evidence.zip") as z:
            cls.gaps = json.loads(z.read("gap-review.json"))
            cls.review = json.loads(z.read("practice-review.json"))
            cls.cases = cls.review["cases"]
            cls.body = z.read("PracticeReview.lean").decode().split("namespace PracticeReview\n", 1)[1]
            cls.sources = {}
            for topic in ("lift", "rail", "boundaries"):
                name = f"practice-{topic}.json"
                raw = (ROOT/"contributions/consequences"/name).read_bytes()
                if raw != z.read(name):
                    raise AssertionError("Unpublished evidence "+topic)
                cls.sources[topic] = json.loads(raw)

    def test_original_and_latest(self):
        self.assertEqual(self.review, self.gaps["practice"])
        self.assertEqual(self.review["digest"], self.gaps["digest"])
        prior = self.gaps["followup"]["cases"]
        self.assertEqual(set(self.cases), {p for p,r in prior.items() if r["decision"] == "open"})
        self.assertEqual(set(self.cases), {"gap_R3098661L6024_1", "gap_R3082725L569_9"})
        combined = {**prior, **self.cases}
        counts = Counter(combined.get(r["proof"], r)["decision"] for r in self.gaps["rows"])
        self.assertEqual(self.review["counts"], counts)
        self.assertEqual(counts["open"], 2)
        self.assertEqual(counts["resolved"], 1)
        self.assertEqual(sum(counts.values()), 146)

    def test_sources(self):
        for proof, case in self.cases.items():
            topic = case["topic"]
            self.assertEqual(case["proof"], proof)
            self.assertEqual(self.sources[topic],
                             {k:v for k,v in case.items() if k not in ("topic","checks","comparison")})
            comparison = case["comparison"]
            self.assertEqual(self.sources["boundaries"][topic],
                             {k:v for k,v in comparison.items() if k != "checks"})
            sources = case["sources"]+comparison["sources"]
            self.assertLessEqual({"history","case","practice","regulation","guidance"},
                                 {s["kind"] for s in sources})
            for s in sources:
                self.assertRegex(s["url"], r"^https?://[^\s]+$")
                self.assertTrue(s["title"] and s["note"])

    def test_checked_publication(self):
        names = re.findall(r"(?m)^theorem (\w+)", self.body)
        linked = [n for c in self.cases.values() for n in c["checks"]+c["comparison"]["checks"]]
        self.assertCountEqual(names, linked)
        self.assertEqual(self.review["theorems"], len(set(linked)))
        self.assertEqual(len(linked), 15)
        self.assertLessEqual({"liftOpinionWarningOnlyForCoveredAdjustment","shopExceptionDelta",
                              "hallExitAtEquality","railDeliveryBuffer","firstLateDisagreement",
                              "railLetterMisclassification","railPendingObjection"}, set(names))
        self.assertNotRegex(self.body, r"\b(sorry|axiom|admit|native_decide)\b")
