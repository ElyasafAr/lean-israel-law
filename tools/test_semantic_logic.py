"""Checks for the directional and lexical stages of the semantic audit."""
from importlib.util import find_spec
import unittest

if find_spec("z3"):
    from semantic_logic import _CHECK, _LIMITED, _READINGS, cues, inspect_rule, polarity, shape


@unittest.skipUnless(find_spec("z3"), "Optional discovery solver")
class SemanticLogicTests(unittest.TestCase):
    def test_direction_and_nonnegative_domain(self):
        draft = dict(facts=dict(a="Bool", b="Bool", c="Bool", count="Nat"),
                     when="(a and not b) or (c and count < 0)")
        self.assertEqual(polarity(draft), dict(a="enables", b="blocks", c="inert"))

    def test_branch_selector(self):
        draft = dict(facts=dict(a="Bool", b="Bool", c="Bool"),
                     when="(a and b) or (not a and c)")
        self.assertEqual(polarity(draft), dict(a="both", b="enables", c="enables"))

    def test_negative_modal_phrases(self):
        self.assertEqual(cues("המוכר אינו רשאי"), ["forbid"])
        self.assertEqual(cues("לא יהיה העובד זכאי"), ["deny"])
        self.assertEqual(cues("The agent may not sell and must give notice."), ["duty", "forbid"])
        self.assertEqual(cues("רשאית היא וחייבת"), ["duty", "permit"])
        self.assertEqual(cues("must notify"), ["duty"])

    def test_negated_connective(self):
        self.assertEqual(shape("not (a or (b and c))"), dict(all=1, any=1))
        self.assertEqual(shape("not (a or b or c)"), dict(all=2, any=0))

    def test_single_rule_trace(self):
        quote = "רשאי הממונה לבחור\nאחד מאלה"
        packet = dict(text="@ 1.\n: " + quote, line=45)
        draft = dict(facts=dict(a="Bool"), when="a", quote=quote, effect="The official may choose.",
                     limits="One route only.")
        result = inspect_rule("test", draft, packet, ["permit"])
        self.assertEqual(result["status"], "review")
        self.assertEqual(result["lines"], [46, 47])
        self.assertEqual(result["cue"], ["permit"])
        self.assertIn("any", result["connectors"])
        self.assertTrue(result["limitCue"])

    def test_dispositions_do_not_overlap(self):
        self.assertFalse(_READINGS.keys() & _CHECK.keys())
        self.assertFalse(_LIMITED.keys() & (_READINGS.keys() | _CHECK.keys()))
