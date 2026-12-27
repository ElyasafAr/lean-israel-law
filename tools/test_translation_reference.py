"""Regression checks for the independent draft interpreter and its witnesses."""
from importlib.util import find_spec
import unittest
from unittest.mock import patch

if find_spec("z3"):
    import z3
    from translation_reference import analyze, evaluate, lean


@unittest.skipUnless(find_spec("z3"), "Optional discovery solver")
class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.facts = {"ready": "Bool", "age": "Nat"}
        self.draft = {
            "facts": self.facts, "when": "ready and age >= 18", "requires": "ready",
            "examples": [{"input": {"ready": True, "age": 19}, "supports": True},
                         {"input": {"ready": False, "age": 19}, "supports": False}],
        }

    def test_precedence_and_typed_lean(self):
        expr = "ready or not age + 2 * 3 <= 9 and age != 5"
        for ready, age, expected in [(False, 2, False), (False, 4, True),
                                     (False, 5, False), (True, 5, True), (False, 10**30, True)]:
            self.assertIs(evaluate(expr, self.facts, {"ready": ready, "age": age}), expected)
        self.assertEqual(lean("ready and not age > 3", self.facts),
                         "((f0 = true) ∧ (¬ (f1 > (3 : Nat))))")
        self.assertFalse(evaluate("(age + 2) * 3 < 10", self.facts, {"ready": True, "age": 2}))

    def test_invalid_language_or_inputs(self):
        for expr in ["age * age == 0", "age > ready", "age", "not age", "age == 1 == 1",
                     "ready not ready", "ready()", "1 - age == 0", "ready # comment",
                     "(ready", "age == 1000000001", "other or ready"]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                lean(expr, self.facts)
        for inputs in [{"ready": 1, "age": 20}, {"ready": True, "age": False},
                       {"ready": True, "age": -1}, {"ready": True}]:
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                evaluate("ready", self.facts, inputs)

    def test_missed_boundary_produces_executable_gap(self):
        result = analyze(self.draft)
        self.assertEqual([p["supports"] for p in result["probes"]], [True, False])
        self.assertEqual(result["mutations"], 3)
        self.assertEqual(result["detected"], 3)
        self.assertEqual(result["equivalent"], 0)
        self.assertEqual(result["missed"], 1)
        self.assertEqual(result["gaps"], [result["witness"]])
        gap = result["witness"]
        self.assertEqual(gap["kind"], "boundary")
        self.assertEqual(gap["input"], {"ready": True, "age": 18})
        self.assertIs(gap["supports"], True)
        self.assertIs(gap["mutant"], False)
        self.draft["examples"].append({"input": gap["input"], "supports": True})
        self.assertEqual(analyze(self.draft)["gaps"], [])

    def test_all_missed_sites_replayed_and_equivalents_excluded(self):
        self.draft["when"] = "ready and age >= 18 and age <= 20 and age >= 0"
        result = analyze(self.draft)
        self.assertEqual(result["missed"], len(result["gaps"]))
        self.assertEqual(result["mutations"], result["detected"] + result["equivalent"])
        self.assertGreater(result["equivalent"], 0)
        self.assertEqual({g["input"]["age"] for g in result["gaps"] if g["kind"] == "boundary"},
                         {18, 20})
        for gap in result["gaps"]:
            self.assertIs(evaluate(gap["when"], self.facts, gap["input"]), gap["mutant"])
            self.assertIs(evaluate(self.draft["when"], self.facts, gap["input"]), gap["supports"])
            self.assertIsNot(gap["supports"], gap["mutant"])

    def test_mismatched_translator_and_bad_requirement_fail(self):
        with patch("discovery_solver.translate", return_value=z3.BoolVal(False)):
            with self.assertRaisesRegex(ValueError, "Production mismatch"):
                analyze(self.draft)
        self.draft["requires"] = "age > 18"
        with self.assertRaisesRegex(ValueError, "not necessary"):
            analyze(self.draft)
