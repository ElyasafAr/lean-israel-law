"""Check every disposition and proof reference against the published 671-pair cohort."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class OverlapEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT/"site-src/consequences-evidence.zip") as z:
            cls.audit = json.loads(z.read("audit.json"))
            cls.review = cls.audit["overlaps"]
            cls.inputs = {r["proof"]:r for r in json.loads(z.read("opponents.json"))["pairs"]
                          if r["opposing"] and r["links"] and r["models"]["11"] is not None}
            cls.notes = {}
            for part in "abc":
                notes = json.loads(z.read(f"overlap-{part}.json"))
                if notes.keys() & cls.notes.keys():
                    raise AssertionError("Duplicate decision")
                cls.notes.update(notes)
            cls.replay = json.loads(z.read("overlaps.json"))
            cls.proofs = set(re.findall(r"(?m)^theorem (\w+)",z.read("OverlapReview.lean").decode()))
            cls.decisions = set(re.findall(r"(?m)^theorem (\w+)",z.read("Consequences.lean").decode()))

    def test_review_reconstructs_all_overlaps(self):
        rows = self.review["rows"]
        self.assertEqual(len(rows),671)
        self.assertEqual(len({k for r in rows for k in r["keys"]}),917)
        self.assertCountEqual([r["proof"] for r in rows],list(self.inputs))
        self.assertEqual(self.notes.keys(),set(map(str,self.inputs)))
        self.assertEqual(Counter(r["decision"] for r in rows),self.review["counts"])
        self.assertEqual(sum(r["same"] for r in rows),209)
        self.assertEqual({r["proof"] for r in rows if r["citations"]},{1785,4813})
        for r in rows:
            i = r["proof"]
            note = self.notes[str(i)]
            for field in ("keys","opposing","links","citations"):
                self.assertEqual(r[field],self.inputs[i][field])
            for field in ("decision","reason"):
                self.assertEqual(r[field],note[field])
            self.assertGreater(len(r["reason"]),40)
            self.assertEqual(r["same"],len({k.split("L")[0] for k in r["keys"]})==1)

    def test_each_unequal_witness_and_forced_equality(self):
        controls = self.replay["controls"]
        self.assertEqual(controls.keys(),self.notes.keys())
        self.assertEqual(sum(m is not None for m in controls.values()),329)
        self.assertEqual(self.review["different"],329)
        for r in self.review["rows"]:
            i = str(r["proof"])
            m = controls[i]
            self.assertEqual(r["different"],m is not None)
            if m is not None:
                a,b = r["keys"]
                self.assertEqual(set(m),{a,b})
                self.assertTrue(any(m[a][x]!=m[b][y] for x,y in r["links"]))
                self.assertIn("different"+i,self.proofs)
            else:
                self.assertIn("forced"+i,self.proofs)

    def test_shared_decision_is_an_explicit_hypothesis(self):
        self.assertEqual(self.replay["decisions"].keys(), self.notes.keys())
        for r in self.review["rows"]:
            self.assertEqual(r["outcomes"], self.replay["decisions"][str(r["proof"])])
            self.assertEqual(len(r["outcomes"]), len(r["opposing"]))
            for o in r["outcomes"]:
                self.assertIn(o["proof"], self.proofs)
                self.assertNotEqual(*o["values"])

    def test_named_scenarios_and_exemption(self):
        self.assertEqual(self.review["scenarios"],len(self.replay["named"]))
        self.assertEqual(self.review["pairs"],[1320])
        self.assertEqual(self.review["additional"],1)
        for r in self.review["rows"]:
            self.assertEqual(r["checks"],self.replay["named"].get(str(r["proof"]),[]))
            self.assertTrue(set(r["checks"]) <= self.proofs)
            if r["decision"]=="cumulative":
                self.assertTrue(r["checks"],r["proof"])
            if r["proof"]!=4746:
                self.assertNotIn("pair",r)
                self.assertIn(r["decision"],("distinct","cumulative"))
                continue
            self.assertEqual(r["decision"],"priority")
            p = self.audit["pairs"][r["pair"]]
            self.assertEqual((p["id"],p["verdict"],p["atom"]),(1320,"blocked","zzza.internet_opening"))
            self.assertEqual(p["keys"],r["keys"])
            edge, = [e for e in self.audit["links"] if e["atom"]==p["atom"]]
            self.assertEqual(edge["winner"],"R3084941L415")
            self.assertEqual(edge["basis"],"express")
            self.assertTrue({"raw1320","effective1320","override1320","control1320"} <= self.decisions)
        self.assertTrue({"wageAgreement","independentAttendance","eventDates"} <= self.proofs)
