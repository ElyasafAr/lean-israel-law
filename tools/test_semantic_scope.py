"""Regression tests of a scope probe, including counterfactual draft edits."""
import ast
import json
import unittest

from contribute import DRAFTS, inventory
from rule_drafts import read_draft
from semantic_scope import _citations, _possible, review


def possible(expression, **values):
    return _possible(ast.parse(expression, mode="eval").body, values)


class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets = inventory()

    def check_draft(self, key, when=None):
        draft = read_draft(DRAFTS / (key + ".json"))
        if when:
            draft = dict(draft, when=when)
        return review({key: draft}, self.packets)[key]

    def test_path_coverage(self):
        self.assertEqual(possible("(a or b) and not x", x=True), {False})
        self.assertEqual(possible("a or (b and not x)", x=True), {False, True})
        self.assertEqual(possible("a and not (x or y)", x=True), {False})
        self.assertEqual(possible("a and not (x and y)", x=True), {False, True})
        self.assertEqual(possible("a and not (x and days >= 15)", x=True, days=15), {False})
        self.assertEqual(possible("a and not (x and days >= 15)", x=True, days=14), {False, True})

    def test_38d_contractual_exception(self):
        key = "R2934136L336"
        self.assertEqual(self.check_draft(key)[0]["status"], "covered")
        old = self.check_draft(key, "chargedUnderDebitAuthorisation and "
                               "exceedsReasonablyExpectedAmount and not subsectionCExceptionApplies")
        self.assertEqual(old[0]["lines"], [340, 341, 342])
        self.assertEqual(old[0]["status"], "review")

    def test_scope_predicate_in_irrelevant_branch_is_insufficient(self):
        key = "R3008074L69"
        self.assertEqual(self.check_draft(key)[0]["status"], "covered")
        weakened = self.check_draft(key, "resigned or not policeOrPrisonServiceMember")
        self.assertEqual(weakened[0]["status"], "review")
        self.assertEqual(weakened[0]["lines"], [189])

    def test_joint_39_exclusion(self):
        key = "R3099043L44"
        self.assertEqual(self.check_draft(key)[0]["status"], "covered")
        one_provider = self.check_draft(key, "isDealer and not (isService and bankingCorporation)")
        self.assertEqual(one_provider[0]["status"], "review")

    def test_schedule_is_not_main_act(self):
        # Both the consumer statute and the first schedule have an item 2.
        entries = self.check_draft("R3099043L1430")
        self.assertFalse(any(1306 in e["lines"] or 1398 in e["lines"] for e in entries))
        self.assertEqual(list(_citations("[[סעיף 3 לחוק אחר]] [[סעיף 3א(ב)]]")), ["3א"])

    def test_subsection_specificity(self):
        # Women's Employment Law §10(c)'s exclusions address work after birth.
        # Do not apply them to the pregnancy route in subsection (a).
        entries = self.check_draft("R3084928L303")
        self.assertFalse(any(306 in e["lines"] for e in entries))

    def test_published_corrections_have_matching_probes(self):
        readings = json.loads((DRAFTS.parent / "translation/readings.json").read_text())
        applied = [r["key"] for r in readings if r.get("applied")]
        self.assertGreaterEqual(len(applied), 20)
        drafts = {key: read_draft(DRAFTS / (key + ".json")) for key in applied}
        for key, entries in review(drafts, self.packets).items():
            self.assertTrue(any(e["status"] == "covered" for e in entries), key)
            self.assertFalse(any(e["status"] == "review" for e in entries), key)
