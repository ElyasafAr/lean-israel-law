from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from contribute import inventory
from discover import review, run
from test_discovery_replay import case

if find_spec("z3"):
    from discovery_suite import minimize


@unittest.skipUnless(find_spec("z3"), "Optional z3-solver is not installed")
class DiscoveryTests(unittest.TestCase):
    def test_one_row_distinguishes_two_boundaries(self):
        draft = dict(facts={"x": "Nat", "y": "Nat"}, when="x <= 10 and y >= 5")
        changes = [dict(variant="x < 10 and y >= 5"), dict(variant="x <= 10 and y > 5")]
        self.assertEqual(minimize(draft, changes, 5000), "minimum")
        for change in changes:
            self.assertEqual(change["input"], {"x": 10, "y": 5})
            self.assertTrue(change["original"])

    def test_disjoint_boundaries_retain_both_examples(self):
        draft = dict(facts={"x": "Nat"}, when="x >= 1 and x <= 5")
        changes = [dict(variant="x > 1 and x <= 5", input={"x": 1}),
                   dict(variant="x >= 1 and x < 5", input={"x": 5})]
        self.assertEqual(minimize(draft, changes, 5000), "minimum")
        self.assertEqual([c["input"]["x"] for c in changes], [1, 5])

    def test_unknown_is_reported_separately(self):
        rule = dict(mutations=[dict(status="unknown")], facts=1, examples=2,
                    requirement_kind="weaker", inactive=[], unknown_facts=["x"])
        summary, tests = review(dict(rules={"R1L1": rule}, interactions=[]))
        self.assertEqual(summary["unknown"], 2)
        self.assertFalse(tests)

    def test_report_replay_and_escaping(self):
        queue = inventory()
        # A fixture keeps the test valid when the live drafts gain examples.
        key, packet, draft, _ = case()
        queue.update({key: packet, "R1L2": packet})
        payload = "</script><script>alert(1)</script>"
        drafts = {key: dict(draft, effect=payload),
                  "R1L2": dict(draft, requires="n > 1 and flag")}
        with tempfile.TemporaryDirectory() as tmp, patch("discover.scan") as scan:
            from discovery_solver import analyze
            rules = {k: dict(**analyze(d), examples=len(d["examples"]), facts=len(d["facts"]),
                             effect=d["effect"]) for k, d in drafts.items()}
            scan.return_value = queue, drafts, dict(rules=rules, interactions=[])
            dest = Path(tmp)
            self.assertEqual(run(dest, 5000), 0)
            report = (dest / "index.html").read_text(encoding="utf-8")
            self.assertNotIn(payload, report)
            self.assertIn(r"\u003c/script>", report)
            self.assertIn("reverseImplication", (dest / "Requirements.lean").read_text())
            self.assertIn('"n": 1', (dest / "examples.json").read_text())
