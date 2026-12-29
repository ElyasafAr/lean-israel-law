"""Check the public evidence independently of the optional solver."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class RiskReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT/"site-src/consequences-evidence.zip") as z:
            cls.audit = json.loads(z.read("audit.json"))
            data = json.loads(z.read("risks.json"))
            cls.digest, cls.scans = data["digest"], data["scans"]
            cls.proofs = {n:set(re.findall(r"(?m)^theorem (\w+)",z.read(s["file"]).decode().split("namespace LegalRisk",1)[1]))
                          for n,s in cls.scans.items()}

    def test_coverage_and_legal_examples(self):
        self.assertEqual(self.digest,self.audit["digest"])
        self.assertEqual(set(self.scans),{"gaps","duties","loopholes","cycles","facts"})
        self.assertEqual(sum(len(s["findings"]) for s in self.scans.values()),13)
        for n,s in self.scans.items():
            self.assertEqual(s["rows"].keys(),self.audit["rules"].keys())
            self.assertEqual(len(s["rows"]),10639)
            self.assertEqual(self.audit["risks"][n],{k:v for k,v in s.items() if k not in ("rows","issues")})
            self.assertEqual(len(self.proofs[n]), s["theorems"])
            for f in s["findings"]:
                self.assertTrue(set(f["proofs"]) <= self.proofs[n])
                self.assertTrue(set(f["keys"]) <= self.audit["rules"].keys())
                self.assertTrue(all(f[k] for k in ("reason","reasonHe","title","titleHe")))

    def test_splits_and_gaps_match_kernel_witnesses(self):
        gaps = self.scans["gaps"]["rows"]
        splits = self.scans["loopholes"]["rows"]
        totals = Counter()
        for k,g in gaps.items():
            l = splits[k]
            ui = self.audit["rules"][k]["risks"]
            self.assertEqual(g["tested"],l["fields"])
            totals.update(fields=g["tested"],numeric=bool(g["tested"]),split=bool(l["witnesses"]),gap=bool(g["hits"]))
            for name,group,field in (("gaps",g,"hits"),("loopholes",l,"witnesses")):
                self.assertEqual(ui[name][field],[{x:y for x,y in w.items() if x!="inputs"} for w in group[field]])
                for w in group[field]:
                    self.assertIn(w["proof"], self.proofs[name])
                    self.assertTrue(g["tested"])
            for w in g["hits"]:
                x,y,z=w["values"]
                self.assertTrue(0<=x<y<z)
                self.assertNotIn(w["field"],w["inputs"])
                totals.update(gaps=1,isolated=z-x==2)
            for w in l["witnesses"]:
                x,y=w["parts"]
                self.assertTrue(0<x<=y)
                self.assertEqual(x+y,w["inputs"][w["field"]])
                totals["totalOnly" if w["totalFires"] else "partsOnly"]+=1
        self.assertEqual(dict(totals),dict(fields=6367,numeric=3698,split=3456,gap=123,gaps=146,
                                          isolated=110,totalOnly=3941,partsOnly=3398))
        self.assertIn([2499,2500,2501],[w["values"] for w in gaps["R3098661L6024"]["hits"]])
        self.assertEqual(splits["R3085755L193"]["treatment"],"aggregate")

    def test_boolean_controls_cover_non_numeric_drafts(self):
        rows = self.scans["facts"]["rows"]
        gaps = self.scans["gaps"]["rows"]
        self.assertEqual(sum(bool(r["flags"]) for r in rows.values()),10584)
        self.assertEqual(sum("switches" in r for r in rows.values()),4897)
        self.assertEqual(sum(len(r.get("switches",[]))==2 for r in rows.values()),496)
        for k,r in rows.items():
            self.assertTrue(r["flags"] or gaps[k]["tested"])
            self.assertEqual({n:v for n,v in r.items() if n!="inputs"}, self.audit["rules"][k]["risks"]["facts"])
            if "switches" in r:
                self.assertIn(r["proof"],self.proofs["facts"])
                self.assertEqual(len(set(r["switches"])),len(r["switches"]))
                self.assertTrue(all(r["inputs"][n] is False for n in r["switches"]))
        self.assertEqual(rows["R2968536L78"]["switches"],["mainClaimFiled","mainClaimWithdrawn"])

    def test_directed_walks_and_ranks(self):
        rows = self.scans["cycles"]["rows"]
        priority = set()
        members = Counter(r["loop"] for r in rows.values() if "loop" in r)
        self.assertEqual((len(members),sum(members.values()),max(members.values())),(175,655,47))
        self.assertEqual(sum(len(r["out"]) for r in rows.values()),9664)
        for k,r in rows.items():
            for t in r.get("priorityTo",[]):
                priority.add((k,t))
                self.assertLess(r["priorityRank"],rows[t]["priorityRank"])
            for t in r["out"]:
                self.assertNotEqual(k,t)
                if r["rank"]==rows[t]["rank"]:
                    self.assertEqual(r["loop"],rows[t]["loop"])
                else:
                    self.assertLess(r["rank"],rows[t]["rank"])
            if "loop" in r:
                loop=r["loop"]
                self.assertEqual(members[loop],r["size"])
                walk=r["walk"]
                self.assertEqual((walk[0],walk[-1]),(k,k))
                self.assertGreater(len(walk),2)
                for a,b in zip(walk,walk[1:]):
                    self.assertIn(b,rows[a]["out"])
                for prefix in ("citationCycle","citationOpen","citationOrder"):
                    self.assertIn(prefix+str(loop),self.proofs["cycles"])
        self.assertEqual(priority,{(e["loser"],e["winner"]) for e in self.audit["links"]
                                   if e["basis"] in {"case","statutory","express"}})
        self.assertEqual(len(priority),1232)

    def test_each_issue_and_scope_projection(self):
        s=self.scans["duties"]
        self.assertEqual(len(s["issues"]),11780)
        self.assertEqual(sum(r["duties"]>0 for r in s["rows"].values()),1522)
        self.assertEqual(sum(r["duties"] for r in s["rows"].values()),1566)
        incompatible={i["original"] for i in s["issues"] if i["rawIncompatible"]}
        self.assertEqual(incompatible,{p["atom"] for p in self.audit["pairs"] if p["raw"]})
        self.assertEqual(len(incompatible),484)
        self.assertEqual(s["summary"]["unresolved"],0)
        for k,r in s["rows"].items():
            issues=[s["issues"][i] for i in r["issues"]]
            self.assertCountEqual([i["original"] for i in issues],[a for _,a in self.audit["rules"][k]["conclusions"]])
            self.assertTrue(all(k in i["keys"] and i["proof"] in self.proofs["duties"] for i in issues))
