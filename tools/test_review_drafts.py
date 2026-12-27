"""Exercise review feedback and the data-only path used by pull request CI."""
import contextlib
from importlib.util import find_spec
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import contribute
from rule_drafts import read_draft

if find_spec("z3"):
    import review_drafts as review


@unittest.skipUnless(find_spec("z3"), "Install tools/requirements-discovery.txt")
class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = contribute.inventory()
        cls.suite = review.load_cases(cls.queue)
        cls.key = "R2934042L109"
        cls.example = read_draft(contribute.DRAFTS / (cls.key + ".json"))

    def setUp(self):
        self.draft = dict(self.example, facts={"ready": "Bool", "age": "Nat"},
                          when="ready and age >= 18", requires="ready", examples=[
                              dict(input=dict(ready=True, age=19), supports=True),
                              dict(input=dict(ready=True, age=17), supports=False),
                              dict(input=dict(ready=False, age=19), supports=False)])

    def check(self, cases=()):
        return review.review(self.key, self.queue[self.key], self.draft, cases)

    def test_missing_edge_then_corrected(self):
        gap, = self.check()
        self.assertEqual(gap["code"], "coverage")
        self.assertEqual(gap["input"], dict(ready=True, age=18))
        self.assertEqual((gap["current"], gap["alternative"]), (True, False))
        self.assertNotIn("expected", gap)
        self.draft["examples"].append(dict(input=dict(ready=True, age=18), supports=True))
        self.assertEqual(self.check(), [])

    def test_ignored_guard_is_different_from_flipping_it(self):
        self.draft["examples"] = [dict(input=dict(ready=True, age=n), supports=n >= 18)
                                  for n in (17, 18)]
        gap, = self.check()
        self.assertIn("always treat ready as true", gap["message"])
        self.assertFalse(gap["input"]["ready"])
        self.assertFalse(gap["current"])
        self.draft["examples"].append(dict(input=dict(ready=False, age=18), supports=False))
        self.assertEqual(self.check(), [])

    def test_including_the_boundary_does_not_test_removing_a_limit(self):
        self.draft["examples"][1] = dict(input=dict(ready=True, age=18), supports=True)
        issue, = self.check()
        self.assertIn("always treat age >= 18 as true", issue["message"])
        self.assertLess(issue["input"]["age"], 18)

    def test_example_and_proof_failures_return_the_disputed_input(self):
        self.draft["requires"] = "age > 18"
        proof, = self.check()
        self.assertEqual((proof["field"], proof["input"]), ("requires", dict(ready=True, age=18)))
        self.draft["requires"] = "ready"
        self.draft["examples"][-1]["input"]["ready"] = True
        example, = self.check()
        self.assertEqual((example["field"], example["expected"], example["actual"]), ("examples", False, True))

    def test_review_case_is_independent_of_author_examples(self):
        self.draft["examples"].append(dict(input=dict(ready=True, age=18), supports=True))
        cases = [dict(given={"age": 18}, supports=False, reason="Only above 18.")]
        issue, = self.check(cases)
        self.assertEqual(issue["code"], "review-case")
        self.assertEqual(issue["input"], {"age": 18, "ready": True})
        self.assertEqual((issue["expected"], issue["actual"]), (False, True))
        self.draft["when"] = "ready and age > 18"
        self.draft["examples"][-1]["supports"] = False
        self.assertEqual(self.check(cases), [])
        for given in ({"years": 18}, {"age": True}):
            cases[0]["given"] = given
            self.assertEqual(self.check(cases)[0]["code"], "case-mapping")

    def test_reviewed_vote_domains_and_positive_control(self):
        key = "R3099035L1662"
        data = dict(facts={"proceedingsUnderLaw": "Bool", "unsecuredCreditorsQuestion": "Bool",
                           "assemblyStance": "Nat", "committeeStance": "Nat"},
                    when="proceedingsUnderLaw and unsecuredCreditorsQuestion and "
                         "assemblyStance > 0 and committeeStance > 0 and assemblyStance != committeeStance",
                    requires="assemblyStance > 0", examples=[])
        def failures():
            return [f for f in review.scope_checks(data, self.suite[key]) if f["code"] == "review-case"]
        self.assertEqual(len(failures()), 2)
        data["when"] += " and assemblyStance <= 2 and committeeStance <= 2"
        self.assertEqual(failures(), [])
        data["when"] += " and assemblyStance == 2"
        self.assertTrue(failures()[0]["expected"])

    def test_inactive_input_is_advisory_and_empty_requirement_fails(self):
        self.draft.update(when="ready and age >= 0", requires="age >= 0")
        del self.draft["examples"][1]
        self.draft["examples"].append(dict(input=dict(ready=True, age=0), supports=True))
        self.assertEqual({(i["code"], i["level"]) for i in self.check()},
                         {("inactive-fact", "warning"), ("vacuous-requirement", "error")})

    def test_invalid_files_do_not_mask_feedback_on_other_drafts(self):
        records = [(self.key, b'{"x":0,"x":1}'), (self.key, b"\xff"),
                   (self.key, json.dumps(self.draft).encode())]
        results = list(review.inspect(records, self.queue, self.suite))
        self.assertEqual([r["findings"][0]["code"] for r in results], ["invalid", "invalid", "coverage"])

    def test_clean_reference_draft_and_json_exit_status(self):
        with patch.object(sys, "argv", ["review", "--json", self.key]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(review.main(), 0)
        self.assertEqual(json.loads(output.getvalue())[0]["findings"], [])

    def test_cases_do_not_follow_a_different_revision(self):
        stale = dict(self.queue)
        key = next(iter(self.suite))
        stale[key] = dict(stale[key], source="replaced")
        with self.assertRaisesRegex(ValueError, key):
            review.load_cases(stale)

    def test_equivalent_mutations_are_excluded(self):
        self.draft.update(when="ready and age >= 18 and age > 1")
        self.draft["examples"].append(dict(input=dict(ready=True, age=18), supports=True))
        self.assertEqual(self.check(), [])

    def test_github_output_cannot_emit_extra_commands(self):
        self.draft["when"] = "ready\n::notice::injected%0A\r\n#"
        raw = json.dumps(self.draft, indent=2).encode()
        rows = list(review.inspect([(self.key, raw)], self.queue, {}))
        with tempfile.TemporaryDirectory() as temp:
            summary = Path(temp) / "summary"
            with patch.dict("os.environ", GITHUB_STEP_SUMMARY=str(summary)), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                review.report(rows, github=True)
            self.assertIn("::error file=contributions/drafts/", output.getvalue())
            self.assertNotIn("\n::notice", output.getvalue())
            self.assertNotIn("\n#", summary.read_text().split("    error")[-1])

    def test_git_uses_blobs_at_exact_commits_and_ignores_candidate_code(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.email=test@example.com", "-c",
                                                "user.name=Test", "-c", "commit.gpgSign=false",
                                                *args], cwd=root)
            git("init", "-q")
            git("commit", "--allow-empty", "-qm", "base")
            path = root / review.DIRECTORY / (self.key + ".json")
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(self.draft, indent=2))
            (root / "tools").mkdir()
            (root / "tools/review_drafts.py").write_text("raise RuntimeError('must not run')")
            git("add", ".")
            git("commit", "-qm", "draft")
            path.write_text("working tree ignored")
            args = ["review", "--repo", temp, "--diff", "HEAD^", "HEAD", "--json"]
            with patch.object(sys, "argv", args), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(review.main(), 1)
            entry, = json.loads(output.getvalue())
            issue, = entry["findings"]
            self.assertEqual(issue["code"], "coverage")
            self.assertGreater(issue["line"], 1)
            path.unlink()
            path.symlink_to(root / "tools/review_drafts.py")
            git("add", ".")
            git("commit", "-qm", "link")
            with self.assertRaisesRegex(ValueError, "ordinary"):
                list(review.changed_drafts(root, "HEAD^", "HEAD"))
