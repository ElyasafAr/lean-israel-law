"""Check the published pair reviews against the original cohort and Lean evidence."""
from collections import Counter
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class PairReviewEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT / "site-src/consequences-evidence.zip") as z:
            report = json.loads(z.read("audit.json"))
            cls.review = report["investigation"]
            cls.pairs = report["pairs"]
            cls.covered = {k for p in cls.pairs[:1156] for k in p["keys"]}
            cls.candidates = {
                p["proof"]: p for p in json.loads(z.read("candidates.json"))["pairs"]
                if p["links"] and p["opposing"] and p["models"]["11"] is not None
                and set(p["keys"]) - cls.covered
            }
            cls.cited = {frozenset(p["keys"]) for p in json.loads(z.read("references.json"))["pairs"]}
            cls.notes = json.loads(z.read("candidate-review.json"))
            cls.controls = json.loads(z.read("pair-controls.json"))
            cls.proofs = {
                file: set(re.findall(rb"(?m)^theorem (\w+) ", z.read(file + ".lean")))
                for file in ("PairReview", "Candidates", "Consequences")
            }
            cls.projections = {atom for atom in report["bindings"] if atom.startswith(("zfocus.", "zsame.", "zcross.", "zlegal."))}

    def test_cohort_and_pinned_reviews(self):
        rows = self.review["rows"]
        self.assertEqual((len(self.covered), len(rows)), (1176, 1338))
        self.assertCountEqual([r["proof"] for r in rows], list(self.candidates))
        self.assertEqual(set(self.notes), set(map(str, self.candidates)))
        self.assertEqual(set(self.controls), set(self.notes))
        self.assertEqual(self.review["buckets"], dict(cited=27, same=584, cross=727))
        for field, summary in (("depth", "depths"), ("decision", "verdicts"), ("bucket", "buckets")):
            self.assertEqual(Counter(r[field] for r in rows), self.review[summary])
        leads = set()
        for r in rows:
            i = r["proof"]
            with self.subTest(proof=i):
                candidate = self.candidates[i]
                for key in ("keys", "links", "opposing"):
                    self.assertEqual(r[key], candidate[key])
                for key, value in self.notes[str(i)].items():
                    self.assertEqual(r[key], value)
                self.assertTrue(r["reason"].strip())
                self.assertIn(r["depth"], ("close", "screen"))
                a, b = r["keys"]
                if frozenset((a, b)) in self.cited:
                    self.assertEqual((r["bucket"], r["depth"]), ("cited", "close"))
                    leads.update({a, b} - self.covered)
                else:
                    same = a.split("L")[0] == b.split("L")[0]
                    self.assertEqual(r["bucket"], "same" if same else "cross")
        self.assertEqual((len(leads), self.review["leadCount"]), (44, 44))

    def test_value_witnesses_and_released_implications(self):
        expected = set()
        releases = {}
        for r in self.review["rows"]:
            i = r["proof"]
            with self.subTest(proof=i):
                a, b = r["keys"]
                models = self.candidates[i]["models"]
                outcomes = {"00", "01", "10", "11"}
                self.assertEqual(set(models), outcomes)
                self.assertEqual(r["sharedWitness"], models["11"])
                self.assertTrue(all(models["11"][a][x] == models["11"][b][y] for x, y in r["links"]))
                self.assertCountEqual(r["possible"], [s for s in outcomes if models[s] is not None])
                for state in outcomes:
                    self.assertIn(f"pair{i}_{state}".encode(), self.proofs["Candidates"])
                control = self.controls[str(i)]
                different = control["different"]
                self.assertIs(r["different"], different is not None)
                expected.add(f"modes{i}")
                expected.add(f"different{i}" if r["different"] else f"equal{i}")
                self.assertEqual(set(control["released"]), outcomes - set(r["possible"]))
                self.assertCountEqual(r["release"], list(control["released"]))
                if r["release"]:
                    releases[i] = r["release"]
                    expected.update(f"release{s}_{i}" for s in r["release"])
                for w in [different, *control["released"].values()]:
                    if w is not None:
                        self.assertEqual(set(w), {a, b})
                        self.assertTrue(any(w[a][x] != w[b][y] for x, y in r["links"]))
                self.assertEqual(r.get("independentWitness"), different)
                self.assertEqual(r.get("counterexamples", {}), control["released"])
        self.assertEqual({r["proof"] for r in self.review["rows"] if r["decision"]=="timing"}, {30325})
        for name in (b"wageExample6061", b"wageScope6061", b"creditScope30325"):
            self.assertIn(name, self.proofs["PairReview"])
        self.assertEqual(releases, {19298: ["01"], 27621: ["01"]})
        self.assertEqual(self.review["releases"], len(releases))
        self.assertEqual(sum(r["different"] for r in self.review["rows"]), 578)
        self.assertEqual(self.review["different"], 578)
        prefixes = (b"modes", b"equal", b"different", b"release")
        actual = {x.decode() for x in self.proofs["PairReview"] if x.startswith(prefixes)}
        self.assertEqual(actual, expected)

    def test_legal_review_preserves_the_original_overlaps(self):
        indexed = {r["proof"]: r for r in self.review["rows"] if "legalReview" in r}
        self.assertEqual(set(indexed), {6061, 30325})
        wage, credit = indexed[6061], indexed[30325]
        self.assertEqual((wage["decision"], wage["atom"]), ("guard", "zlegal.ordinary_half_month_basis"))
        self.assertEqual(self.pairs[wage["pair"]]["verdict"], "exclusive")
        self.assertNotIn("pair", credit)
        self.assertNotIn("unresolved", self.review["verdicts"])
        for row in indexed.values():
            self.assertIsNotNone(row["sharedWitness"])
            review = row["legalReview"]
            for k in ("en", "he", "limitsEn", "limitsHe"):
                self.assertTrue(review[k].strip())
            self.assertGreaterEqual(len(review["sources"]), 6)
            for he, en, url in review["sources"]:
                self.assertTrue(he and en and url.startswith("https://"))
            for name in review["proofs"]:
                self.assertIn(name.encode(), self.proofs["PairReview"])
        self.assertEqual(wage["legalReview"]["proofs"],
                         ["wageRoutes6061","wageControls6061","singleAdvance6061","wageDeadlines6061"])
        self.assertEqual(credit["legalReview"]["proofs"],
                         ["creditWindow30325","creditUnavailable30325","creditControls30325"])

    def test_projections_have_reachable_branches(self):
        self.assertIn(b"ownChangeOnly", self.proofs["Consequences"])
        extra = self.pairs[1156:]
        projected = [r for r in self.review["rows"] if "pair" in r]
        self.assertCountEqual([r["atom"] for r in projected], list(self.projections))
        ids = list(range(1156, len(self.pairs)))
        self.assertEqual(self.review["pairs"], ids)
        self.assertCountEqual([r["pair"] for r in projected], ids)
        self.assertEqual(self.review["additional"], len({k for p in extra for k in p["keys"]} - self.covered))
        self.assertEqual(self.review["results"], dict(open=0, blocked=6, exclusive=17))
        self.assertEqual(self.review["verdicts"]["guard"], 17)
        self.assertEqual(self.review["verdicts"]["priority"], 6)
        for r in self.review["rows"]:
            if "pair" not in r:
                self.assertNotIn("atom", r)
                self.assertIn(r["decision"], ("separate", "scope", "unresolved", "timing"))
                continue
            i = r["pair"]
            with self.subTest(pair=i):
                pair = self.pairs[i]
                self.assertEqual((pair["id"], pair["atom"]), (i, r["atom"]))
                self.assertCountEqual(pair["keys"], r["keys"])
                self.assertIsNone(pair["effective"])
                if r["decision"] == "guard":
                    self.assertEqual(pair["verdict"], "exclusive")
                    self.assertIsNone(pair["raw"])
                    names = [f"reachable{i}_0", f"reachable{i}_1"]
                else:
                    self.assertEqual((r["decision"], pair["verdict"]), ("priority", "blocked"))
                    self.assertEqual(set(pair["raw"]), set(r["keys"]))
                    names = [f"effective{i}", f"override{i}", f"control{i}"]
                for name in [f"raw{i}", *names]:
                    self.assertIn(name.encode(), self.proofs["Consequences"])
        self.assertEqual(Counter(p["verdict"] for p in extra), dict(blocked=6, exclusive=17))
