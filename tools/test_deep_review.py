"""Check follow-up labels, authorities and formal evidence without using a solver."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class FollowupEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT/"site-src/consequences-evidence.zip") as z:
            cls.gaps = json.loads(z.read("gap-review.json"))
            cls.followup = json.loads(z.read("deep-review.json"))
            cls.lean = z.read("DeepReview.lean").decode().split("namespace DeepReview\n", 1)[1]
            cls.cases = cls.followup["cases"]
            cls.sources = {}
            for topic in ("lift", "rail", "fee"):
                name = "deep-"+topic+".json"
                raw = (ROOT/"contributions/consequences"/name).read_bytes()
                if z.read(name) != raw:
                    raise AssertionError("Unpublished review "+name)
                cls.sources[topic] = json.loads(raw)

    def test_coverage(self):
        self.assertEqual(self.followup, self.gaps["followup"])
        self.assertEqual(self.followup["digest"], self.gaps["digest"])
        rows = self.gaps["rows"]
        self.assertEqual(set(self.cases), {r["proof"] for r in rows if r["decision"] == "open"})
        self.assertEqual({n["topic"] for n in self.cases.values()}, set(self.sources))
        counts = Counter(self.cases.get(r["proof"], r)["decision"] for r in rows)
        self.assertEqual(sum(counts.values()), 146)
        self.assertEqual(counts, self.followup["counts"])
        self.assertEqual(counts, dict(boundary=69, scope=68, model=6, open=2, resolved=1))
        self.assertEqual(self.cases["gap_R2996634L281_2"]["decision"], "resolved")

    def test_links(self):
        for proof, record in self.cases.items():
            self.assertEqual(proof, record["proof"])
            self.assertEqual({k:v for k,v in record.items() if k not in ("checks","topic")},
                             self.sources[record["topic"]])
            self.assertRegex(record["summaryHe"], "[א-ת]")
            self.assertTrue(record["summary"] and record["reason"] and record["limits"])
            self.assertLessEqual({"case","history","regulation"}, {s["kind"] for s in record["sources"]})
            for s in record["sources"]:
                self.assertRegex(s["url"], r"^https?://[^\s]+$")
                self.assertTrue(s["title"] and s["note"])

    def test_proofs(self):
        names = re.findall(r"(?m)^theorem (\w+)", self.lean)
        self.assertCountEqual(names, [n for item in self.cases.values() for n in item["checks"]])
        self.assertEqual(self.followup["theorems"], len(set(names)))
        self.assertEqual(len(names), 15)
        self.assertLessEqual({"liftWithMovingEquipment", "liftDisagreement", "schoolPlatformAtEquality",
                              "railThreeClocks", "railKnownOrder", "railSeparateProsecutionAssessment",
                              "feeGuardRedundant", "feeCourtAmounts"}, set(names))
        self.assertNotRegex(self.lean, r"\b(sorry|axiom|admit|native_decide)\b")
        for proof, record in self.cases.items():
            self.assertTrue(record["checks"])
            self.assertIn("Draft."+proof.split("_")[1]+".supports", self.lean)
