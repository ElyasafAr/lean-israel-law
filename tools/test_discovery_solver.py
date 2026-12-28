import importlib.util
import unittest
from unittest.mock import patch

if importlib.util.find_spec("z3") is not None:
    import z3
    from discovery_solver import analyze, translate


@unittest.skipUnless(importlib.util.find_spec("z3"), "optional z3-solver not installed")
class DiscoverySolverTests(unittest.TestCase):
    def setUp(self):
        # Preserve the original gap even if the tutorial adds a unanimous example.
        self.majority = {
            "facts": {"defaultsApply": "Bool", "assigned": "Nat", "acting": "Nat"},
            "when": "defaultsApply and assigned > 1 and acting <= assigned and acting * 2 > assigned",
            "requires": "acting > 0",
            "examples": [
                {"input": {"defaultsApply": True, "assigned": n, "acting": a}, "supports": outcome}
                for n, a, outcome in [(3, 2, True), (4, 2, False), (1, 1, False)]
            ],
        }

    def test_majority(self):
        result = analyze(self.majority)
        self.assertEqual(result["necessary"], "unsat")
        self.assertEqual(result["requirement_kind"], "weaker")
        self.assertEqual(result["inactive"], [])
        self.assertEqual(result["unknown_facts"], [])
        variants = result["mutations"]
        self.assertEqual([m["status"] for m in variants], ["covered", "witness", "covered"])
        self.assertIn("acting < assigned", variants[1]["variant"])
        self.assertEqual(variants[1]["input"], {"defaultsApply": True, "assigned": 2, "acting": 2})
        self.assertIs(variants[1]["original"], True)
        self.assertEqual(variants[1]["necessary"], "unsat")

    def test_nonnegative_integers_and_inactive_facts(self):
        draft = {
            "facts": {"n": "Nat", "a": "Bool", "b": "Bool"},
            "when": "(n >= 0 and a) or (a and b)", "requires": "a",
            "examples": [
                {"input": {"n": 3, "a": True, "b": True}, "supports": True},
                {"input": {"n": 1, "a": False, "b": False}, "supports": False},
            ],
        }
        result = analyze(draft)
        self.assertEqual(result["inactive"], ["n", "b"])
        self.assertEqual(result["requirement_kind"], "equivalent")
        self.assertEqual(analyze(dict(draft, requires="n >= 0"))["requirement_kind"], "tautology")
        self.assertEqual(result["mutations"][0]["input"], {"n": 0, "a": True, "b": False})

    def test_unbounded_semantics(self):
        draft = {
            "facts": {"n": "Nat", "eligible": "Bool"},
            "when": "n < 1000000000 + 1 and eligible", "requires": "n <= 1000000000",
            "examples": [
                {"input": {"n": 5, "eligible": True}, "supports": True},
                {"input": {"n": 2, "eligible": False}, "supports": False},
            ],
        }
        result = analyze(draft)
        self.assertEqual(result["necessary"], "unsat")
        mutation, = result["mutations"]
        self.assertEqual(mutation["input"], {"n": 1000000001, "eligible": True})
        self.assertEqual(mutation["necessary"], "sat")
        self.assertIs(mutation["original"], False)

    def test_equivalent_and_unknown_are_distinct(self):
        draft = {
            "facts": {"n": "Nat"},
            "when": "n * 2 < 3", "requires": "n != 0",
            "examples": [{"input": {"n": 0}, "supports": True},
                         {"input": {"n": 2}, "supports": False}],
        }
        result = analyze(draft)
        self.assertEqual(result["necessary"], "sat")
        self.assertEqual(result["requirement_kind"], "invalid")
        self.assertEqual(result["counterexample"], {"n": 0})
        self.assertEqual(result["mutations"][0]["status"], "equivalent")
        with patch.object(z3.Optimize, "check", return_value=z3.unknown), \
                patch.object(z3.Solver, "check", return_value=z3.unknown):
            unknown = analyze(draft)
        self.assertEqual(unknown["necessary"], "unknown")
        self.assertEqual(unknown["requirement_kind"], "unknown")
        self.assertEqual(unknown["unknown_facts"], ["n"])
        self.assertEqual(unknown["inactive"], [])
        self.assertEqual(unknown["mutations"][0]["status"], "unknown")
        self.assertNotIn("input", unknown["mutations"][0])

    def test_matching_an_example_is_required(self):
        self.majority["examples"][0]["supports"] = False
        with self.assertRaisesRegex(ValueError, "disagrees"):
            analyze(self.majority)

    def test_uncompilable_variants_are_marked(self):
        draft = {
            "facts": {"n": "Nat"}, "when": "n > 1", "requires": "n >= 1",
            "examples": [{"input": {"n": 0}, "supports": False},
                         {"input": {"n": 2}, "supports": True}],
        }
        duplicate, = analyze(draft)["mutations"]
        self.assertEqual(duplicate["status"], "unknown")
        self.assertIn("duplicates", duplicate["reason"])

        name = "x" * 62
        draft["facts"] = {name: "Nat"}
        draft["when"] = "+".join([name] * 8) + ">1"
        draft["requires"] = name + ">=1"
        for row in draft["examples"]:
            row["input"] = {name: row["input"]["n"]}
        compact, = analyze(draft)["mutations"]
        self.assertEqual(compact["status"], "equivalent")
        self.assertLessEqual(len(compact["variant"]), 512)
        draft["when"] = "+".join([name] * 8) + ">10000000"
        self.assertEqual(len(draft["when"]), 512)
        draft["examples"][1]["input"][name] = 2000000
        long_variant, = analyze(draft)["mutations"]
        self.assertEqual(long_variant["status"], "unknown")
        self.assertIn("length", long_variant["reason"])

    def test_closed_expression_language(self):
        facts = {"n": "Nat", "ok": "Bool"}
        symbols = {"n": z3.IntVal(2), "ok": z3.BoolVal(False)}
        condition = "not ok and n + 1 == 3 and (n * 2 != 4 or 1 < n)"
        self.assertTrue(z3.is_true(z3.simplify(translate(condition, facts, symbols))))
        for invalid in ["f(n)", "n * n < 3", "n and ok", "n > -1", "ok == 1", "1 < n < 3"]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                translate(invalid, facts, symbols)
