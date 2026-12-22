from importlib.util import find_spec
import json
import subprocess
import unittest

from contribute import DRAFTS, ROOT, inventory
from rule_drafts import read_draft
from rule_interactions import RULES

if find_spec("z3"):
    from discovery_interactions import lean_code, scan


@unittest.skipUnless(find_spec("z3"), "Optional z3-solver is not installed")
class DiscoveryInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drafts = {key: read_draft(DRAFTS / f"{key}.json") for key, _ in RULES.values()}
        cls.rows = json.loads(json.dumps(scan(cls.drafts)))
        cls.results = {r["name"]: r for r in cls.rows}

    def test_sick_pay_overlaps_and_controls(self):
        for name, work, offer in (("both", True, True), ("neither", False, False),
                                  ("work", True, False), ("offer", False, True)):
            row = self.results[f"sick-{name}"]
            self.assertGreaterEqual(row["input"]["day"], 4)
            self.assertEqual(row["outputs"], dict(base=True, workExclusion=work,
                                                  offerExclusion=offer, sickGate=not (work or offer)))

    def test_hotel_core_has_individually_possible_assumptions(self):
        overlap = self.results["hiring-overlap"]
        self.assertEqual(overlap["status"], "unsat")
        self.assertEqual(set(overlap["core"]), {"hotel exception", "hiring prohibition"})
        self.assertEqual(self.results["hiring-control"]["outputs"],
                         dict(hotelException=False, hiringCase=True))
        self.assertEqual(self.results["hiring-exempt"]["outputs"],
                         dict(hotelException=True, hiringCase=False))

    def test_due_does_not_imply_payment(self):
        for label, paid in (("paid", True), ("unpaid", False)):
            row = self.results[f"leave-{label}"]
            self.assertEqual(row["input"]["paid"], paid)
            self.assertEqual(row["outputs"], dict(redemptionDue=True, wagePayment=paid))

    def test_subset_and_interface_drift(self):
        key, _ = RULES["redemptionDue"]
        self.assertEqual(scan({key: self.drafts[key]}), [])
        broken = dict(self.drafts[key], facts={})
        with self.assertRaisesRegex(ValueError, "review the fact mapping"):
            scan({**self.drafts, key: broken})

    def test_replay_witnesses_and_hotel_exclusion(self):
        code = lean_code(inventory(), DRAFTS, self.rows)
        self.assertIn("¬ (hotelException hotel true", code)
        checked = subprocess.run(["lean", "-DwarningAsError=true", "--stdin"], input=code,
                                 text=True, cwd=ROOT, capture_output=True, timeout=90)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
