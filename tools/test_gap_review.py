"""Cross-check the published gap review against the baseline, solver and Lean files."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class GapReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT/"site-src/consequences-evidence.zip") as archive:
            cls.data = json.loads(archive.read("gap-review.json"))
            cls.lean = archive.read("GapReview.lean").decode()
            cls.baseline = json.loads(archive.read("gap-baseline.json"))
            audit = json.loads(archive.read("audit.json"))
            cls.index = audit["gapReview"]
            cls.records = audit["rules"]
            cls.digest = audit["digest"]
            cls.rows = cls.data["rows"]
            for part in ["baseline","civil","road","social","buildings"]:
                name = f"gap-{part}.json"
                if (ROOT/"contributions/consequences"/name).read_bytes() != archive.read(name):
                    raise AssertionError("Unpublished edits in "+name)

    def test_scope(self):
        self.assertEqual(self.data,self.index)
        self.assertEqual(self.data["digest"],self.digest)
        self.assertEqual(len(self.records),10639)
        current = {(k,h["field"],h["proof"]) for k,r in self.records.items()
                   for h in r["risks"]["gaps"]["hits"]}
        self.assertEqual(current,{(r["key"],r["field"],r["proof"]) for r in self.rows})
        self.assertEqual(len(current),146)
        self.assertEqual(len({r["key"] for r in self.rows}),123)
        self.assertEqual(self.baseline,[{k:r[k] for k in ("key","proof","field","inputs","values")}
                                        for r in self.rows])

    def test_intervals(self):
        self.assertEqual(self.data["single"],110)
        names = set(re.findall(r"(?m)^theorem (\w+)",self.lean))
        for i,r in enumerate(self.rows):
            lo,mid,hi = r["values"]
            a,b = r["bounds"]
            self.assertTrue(lo <= a < mid < b <= hi)
            self.assertEqual(i<110,b-a==2)
            self.assertEqual(r["band"],"band_"+r["proof"])
            self.assertIn(r["band"],names)
            self.assertTrue(set(r["checks"]) <= names)
            self.assertIn(f"∀ n : Nat, {a} < n → n < {b} → Draft.{r['key']}.supports",self.lean)
        self.assertEqual(self.data["controls"],len({n for r in self.rows for n in r["checks"]}))
        self.assertEqual(self.data["supplemental"],sum(bool(r["checks"]) for r in self.rows))

    def test_review(self):
        self.assertEqual(self.data["counts"],Counter(r["decision"] for r in self.rows))
        self.assertEqual(self.data["counts"],dict(boundary=69,scope=68,model=6,open=3))
        self.assertEqual({r["key"] for r in self.rows if r["decision"]=="open"},
                         {"R3098661L6024","R3082725L569","R2996634L281"})
        for r in self.rows:
            self.assertTrue(r["reason"] and r["sources"])
            if r["decision"] in ("model","open"):
                self.assertTrue(r["checks"],r["proof"])
            for s in r["sources"]:
                self.assertRegex(s["url"],r"^https?://[^\s]+$")
                self.assertTrue(s["title"] and s["note"])
