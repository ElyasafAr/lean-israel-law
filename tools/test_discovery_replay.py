from pathlib import Path
import tempfile
import unittest

from discovery_replay import replay, replay_inactive


def case(requires="n >= 1", original=False, n=1):
    packet = {"source": "fixture", "text": "example text"}
    draft = dict(source="fixture", quote="example", effect="example", limits="example",
                 facts={"flag": "Bool", "n": "Nat"}, when="flag and n > 1",
                 requires=requires, examples=[
                     {"input": {"flag": True, "n": 2}, "supports": True},
                     {"input": {"flag": True, "n": 0}, "supports": False},
                 ])
    change = {"variant": "flag and n >= 1", "input": {"n": n, "flag": True},
              "original": original}
    return "R1L1", packet, draft, change


class DiscoveryReplayTests(unittest.TestCase):
    def test_proof_failure_is_isolated_and_both_witnesses_replayed(self):
        with tempfile.TemporaryDirectory() as tmp:
            statuses = replay([case(), case("n > 1"), case()], tmp)
            self.assertEqual(statuses, ["verified", "variant_rejected", "verified"])
            code = (Path(tmp) / "Discovery.lean").read_text(encoding="utf-8")
            self.assertEqual(code.count("theorem necessary"), 5)
            self.assertEqual(code.count(".supports true 1 = "), 6)
            self.assertNotIn("sorry", code)

    def test_false_witness_or_original_proof_is_fatal(self):
        for invalid in [case(original=True), case(n=0), case("n > 2")]:
            with self.subTest(case=invalid), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaisesRegex(ValueError, "Lean discovery replay failed"):
                    replay([invalid], tmp)
                self.assertFalse((Path(tmp) / "Discovery.lean").exists())

    def test_witness_is_typed_before_emitting_lean(self):
        for n in (True, -1, "1 := by sorry"):
            with self.subTest(n=n), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaisesRegex(ValueError, "Invalid witness"):
                    replay([case(n=n)], tmp)

    def test_independence_holds_for_all_replacements(self):
        key, packet, draft, _ = case()
        flag = {**draft, "when": "(flag or not flag) and n > 1"}
        count = {**draft, "when": "flag and n >= 0", "requires": "flag", "examples": [
            {"input": {"flag": True, "n": 2}, "supports": True},
            {"input": {"flag": False, "n": 0}, "supports": False},
        ]}
        with tempfile.TemporaryDirectory() as tmp:
            replay_inactive([(key, packet, flag, "flag"), (key, packet, count, "n")], tmp)
            code = (Path(tmp) / "Inactive.lean").read_text(encoding="utf-8")
            self.assertIn("supports other f1", code)
            self.assertIn("supports f0 other", code)

    def test_active_fact_fails_independence_check(self):
        key, packet, draft, _ = case()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Lean discovery replay failed"):
                replay_inactive([(key, packet, draft, "flag")], tmp)
            self.assertFalse((Path(tmp) / "Inactive.lean").exists())
