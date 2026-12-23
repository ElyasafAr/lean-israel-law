"""Regression tests for the source-to-quantity and effective threshold checks."""
from importlib.util import find_spec
import json
import unittest

from semantic_values import _bounds, _influence, _measurements, _READINGS, _reading, review
from validation import ROOT


def draft(key):
    path = ROOT / "contributions/drafts" / (key + ".json")
    return json.loads(path.read_bytes())


class QuantityTests(unittest.TestCase):
    def test_numeric_dimensions_and_decimal_scaling(self):
        limits = [dict(field=name, value=n, expression=name)
                  for name, n in [("widthCm", 90), ("durationMinutes", 90), ("ageYears", 90)]]
        self.assertEqual(_measurements("0.90 מטרים", limits)[0]["matches"], ["widthCm"])
        self.assertEqual(_measurements("1.5 שעות", limits)[0]["matches"], ["durationMinutes"])
        self.assertEqual(_measurements("90 ימים", limits)[0]["matches"], [])
        self.assertEqual(_measurements("[[סעיף 90 ימים]]", limits), [])
        self.assertEqual(_measurements("40¹⁄₂ מטרים", limits), [])

    def test_pairs_require_a_single_fact_change(self):
        d = {"when": "adult and hours > 8", "examples": [
            {"input": {"adult": True, "hours": 9}, "supports": True},
            {"input": {"adult": False, "hours": 8}, "supports": False},
            {"input": {"adult": True, "hours": 7}, "supports": False},
        ]}
        self.assertEqual(_bounds(d)[0]["pairs"], [])
        d["examples"].append({"input": {"adult": True, "hours": 8}, "supports": False})
        self.assertEqual(_bounds(d)[0]["pairs"], [[3, 0]])

    def test_distinct_roles_and_changed_text(self):
        k = "R3098661L2808"
        d = draft(k)
        status, note = _reading(k, d)
        self.assertEqual(status, "covered")
        self.assertIn("attached pair", note)
        self.assertIn("cluster", note)
        self.assertEqual(_reading(k, dict(d, when=d["when"].replace("<= 300", "< 300")))[0], "review")
        self.assertEqual(_reading("R2966242L24", draft("R2966242L24"))[0], "limited")
        self.assertEqual(_reading("R3008074L52", draft("R3008074L52"))[0], "covered")

    def test_boolean_only_quote(self):
        q = "בתוך שבעה ימים"
        d = {"quote": q, "when": "timely", "facts": {"timely": "Bool"}, "examples": []}
        evidence = review({"r": d}, {"r": {"line": 20, "text": "@ 2.\n" + q}})["r"][0]
        self.assertEqual(evidence["lines"], [21])
        self.assertEqual(evidence["influence"], {})
        self.assertIn("caller", evidence["note"])

    @unittest.skipUnless(find_spec("z3"), "Optional discovery solver")
    def test_whole_formula_can_reverse_a_local_bound(self):
        self.assertEqual(_influence({"facts": {"n": "Nat", "m": "Nat", "r": "Nat"},
                                     "when": "not (n <= 2) and m == 7 and r >= 0"}),
                         {"n": ["enables"], "m": ["enables", "blocks"], "r": []})

    @unittest.skipUnless(find_spec("z3"), "Optional discovery solver")
    def test_all_previously_flagged_phrases_have_a_close_reading(self):
        from contribute import inventory
        results = review({k: draft(k) for k in _READINGS}, inventory())
        rows = [entries[0] for entries in results.values()]
        self.assertEqual(len(rows), 43)
        self.assertEqual(sum(row["originalFlags"] for row in rows), 46)
        self.assertTrue(all(row["closeReading"] and row["lines"] for row in rows))
        self.assertTrue(all(row["status"] in ("covered", "limited") for row in rows))
