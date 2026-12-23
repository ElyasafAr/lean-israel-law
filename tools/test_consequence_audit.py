"""Regression checks for the published snapshot and optional solver."""
import json
from importlib.util import find_spec
import unittest
from zipfile import ZipFile

from validation import ROOT

if find_spec("z3"):
    from consequence_audit import Effect, stronger, test_group as check_group


class PublishedAudit(unittest.TestCase):
    def test_report_matches_standalone_evidence(self):
        site = ROOT / "site-src"
        report = (site / "consequences-data.json").read_bytes()
        with ZipFile(site / "consequences-evidence.zip") as z:
            self.assertEqual(z.read("audit.json"), report)
            proofs = z.read("Consequences.lean").decode()
            scenarios = z.read("Scenarios.lean").decode()
            for name in ("panicThreshold", "paymentBoundary", "drainageExclusion",
                         "specialToiletGuards", "voteOverlap", "feeOverlap"):
                self.assertIn("theorem " + name + " ", scenarios)
            models = [q.get("model") for q in json.loads(z.read("cases.json"))["symbolic"]]
            self.assertIn({"headcount": 100}, models)
            self.assertIn({"paymentDay": 31}, models)
            for path in (ROOT / "contributions/consequences").iterdir():
                if path.suffix in {".tsv", ".json", ".sha256"}:
                    self.assertEqual(path.read_bytes(), z.read(path.name))
        data = json.loads(report)
        self.assertEqual(len(data["rules"]), data["summary"]["drafts"])
        self.assertTrue(all(r["conclusions"] for r in data["rules"].values()))
        update = data["update"]
        added = set(update["rules"])
        self.assertEqual(len(added), 190)
        self.assertEqual(len(added) + update["previous"]["drafts"], len(data["rules"]))
        self.assertEqual(sum(len(data["rules"][k]["conclusions"]) for k in added), update["effects"])
        changed = {tuple(p["keys"]): p["verdict"] for p in data["pairs"]
                   if not added.isdisjoint(p["keys"])}
        self.assertEqual(changed, {
            ("R3098661L7956", "R3098661L7980"): "blocked",
            ("R3099041L793", "R3099041L846"): "blocked",
            ("R3098661L3296", "R3098661L3316"): "exclusive",
            ("R3098661L3296", "R3098661L3322"): "exclusive",
            ("R3098661L3296", "R3098661L3325"): "exclusive",
            ("R3098661L1041", "R3098661L3322"): "blocked",
        })
        self.assertEqual(update["pairs"], [p["id"] for p in data["pairs"] if tuple(p["keys"]) in changed])
        baseline, revised = proofs.split("end Original")
        first, revised = revised.split("end FirstReview")
        self.assertIn("theorem noticeAndKnowledge ", revised)
        self.assertIn("theorem grossAndPayable ", revised)
        self.assertEqual(data["summary"]["firstReview"], dict(open=2,exclusive=44,blocked=41,separate=2))
        self.assertEqual([p["id"] for p in data["pairs"] if p.get("firstWitness")], [14,76])
        expected = {4:"statutory",5:"statutory",6:"statutory",7:"statutory",13:"case",
                    14:"case",21:"guard",45:"statutory",61:"statutory",69:"guard",
                    70:"guard",76:"statutory",77:"statutory",81:"separate",82:"separate"}
        self.assertEqual({p["id"]: p["review"]["treatment"] for p in data["pairs"]
                          if "review" in p}, expected)
        self.assertEqual(data["summary"]["results"], dict(open=0,exclusive=44,blocked=43,separate=2))
        self.assertEqual(data["summary"]["baseline"], dict(open=15,exclusive=41,blocked=33))
        for pair in data["pairs"]:
            i = pair["id"]
            self.assertEqual(pair["core"], sorted(pair["keys"]))
            self.assertIn(f'theorem raw{i} ', revised)
            self.assertEqual(f'theorem effective{i} ' in revised, bool(pair["raw"]))
            self.assertEqual(bool(pair["effective"]), pair["verdict"] == "open")
            self.assertEqual(bool(pair["raw"]), pair["verdict"] != "exclusive")
            if i in expected:
                self.assertTrue(pair["original"])
                self.assertIn(f"theorem effective{i} ", baseline)
                review = pair["review"]
                self.assertEqual(review["keys"], pair["keys"])
                if i in (14,76):
                    self.assertIn(f"theorem effective{i} ", first)
                    self.assertIn(f"theorem scope{i} ", revised)
                    self.assertTrue(review["history"])
                    self.assertEqual(len(review["scope"]), 4)
                    self.assertEqual(review["winner"], "R2935355L60" if i==14 else "R3098661L7980")
                self.assertGreaterEqual(len(review["sources"]), 2)
                if "winner" in review:
                    self.assertIn(f"theorem override{i} ", revised)
                    self.assertIn(f"theorem control{i} ", revised)
                    self.assertEqual(pair["verdict"], "blocked")
                elif expected[i] == "guard":
                    for side in (0,1):
                        self.assertIn(f"theorem reachable{i}_{side} ", revised)
                elif expected[i] == "separate":
                    self.assertIn(f"theorem joint{i} ", revised)
                    self.assertEqual(review["projection"]["atom"], "seller.voucher_channel_satisfied")


@unittest.skipUnless(find_spec("z3"), "Optional discovery solver")
class ConsequenceChecks(unittest.TestCase):
    def setUp(self):
        self.group = [Effect(k,m,"actor.action") for k,m in
                      [("A","duty"),("B","forbid"),("C","permit")]]
        self.drafts = {e.key:dict(when="on",facts={"on":"Bool"}) for e in self.group}

    def check(self, edges, conditions=()):
        results = []
        check_group(self.group, self.drafts, edges, conditions, [], results)
        return results

    def test_only_undefeated_rules_override(self):
        edges = [dict(winner="B",loser="A",basis="express"),
                 dict(winner="C",loser="B",basis="express")]
        self.assertEqual([p["verdict"] for p in self.check(edges)], ["blocked","blocked"])
        # A and C are compatible. C's intervention can restore A against a fourth rule.
        self.group.append(Effect("D","exempt","actor.action"))
        self.drafts["D"] = self.drafts["A"]
        pair = next(p for p in self.check(edges, ["B_on", "C_on"]) if p["keys"] == ["A","D"])
        self.assertEqual(pair["verdict"], "open")

    def test_candidate_is_inactive_and_false_trigger_is_silent(self):
        edge = dict(winner="B",loser="A",basis="candidate")
        self.assertEqual(self.check([edge])[0]["verdict"], "open")
        self.assertEqual(self.check([edge], ["not (A_on and B_on)"])[0]["verdict"], "exclusive")
        with self.assertRaisesRegex(ValueError,"individually"):
            self.check([], ["not A_on"])

    def test_inferred_edges_are_checked_for_cycles(self):
        for basis in ("case", "statutory"):
            edge = dict(winner="B",loser="A",basis=basis)
            self.assertEqual(self.check([edge])[0]["verdict"], "blocked")
            with self.assertRaisesRegex(ValueError,"cycle"):
                stronger(self.group,[edge,dict(winner="A",loser="B",basis="express")])

    def test_cycle_rejected(self):
        with self.assertRaisesRegex(ValueError,"cycle"):
            stronger(self.group,[dict(winner=a,loser=b,basis="express") for a,b in ["AB","BA"]])
