import contextlib
import copy
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import contribute as queue
from rule_drafts import compile_rule, read_draft


class DraftTests(unittest.TestCase):
    key = "R2934042L109"

    @classmethod
    def setUpClass(cls):
        cls.sources = queue.inventory()
        cls.section = cls.sources[cls.key]
        cls.example = read_draft(queue.DRAFTS / f"{cls.key}.json")

    def test_replay_all_contributed_rules_and_examples(self):
        keys = sorted(path.stem for path in queue.DRAFTS.glob("*.json"))
        queue.check(self.sources, keys)

    def test_provenance(self):
        self.assertEqual(self.section["label"], "20")
        self.assertNotIn("@ 21.", self.section["text"])
        self.assertIn("oldid=2934042", self.section["url"])
        bad = self.example.copy()
        for field, edit in (("quote", "wrong section"), ("source", "other source"),
                            ("human", True), ("limits", ""), ("when", "acting > 0"),
                            ("requires", self.example["when"]), ("examples", self.example["examples"][:1])):
            with self.subTest(edit=field), self.assertRaises(ValueError):
                compile_rule(self.key, self.section, {**bad, field: edit})

    def test_lines_and_repeated_labels(self):
        data = "<שם> חוק\n@ 1. ראש\n: טקסט\n@ הערה\n: נספח\n== תוספת ==\n@ 1. חוזר\n"
        parsed = queue.packets(42, data, ["חוק", "חוק", 0, 2])
        self.assertEqual(list(parsed), ["R42L2", "R42L7"])
        self.assertEqual(parsed["R42L7"]["context"], "sch1")
        self.assertNotIn("הערה", parsed["R42L2"]["text"])
        with self.assertRaises(ValueError):
            queue.packets(42, data, ["חוק", "חוק", 0, 1])
        with self.assertRaises(ValueError):
            queue.packets(42, data, ["חוק", "חוק", 1, 2])

    def test_a_new_revision_never_reuses_the_old_volunteer_binding(self):
        rev = 2934042
        text = (queue.SOURCES / f"{rev}.txt").read_text(encoding="utf-8")
        row = queue.catalog()[rev]
        before = queue.packets(rev, text, row)[self.key]
        self.assertEqual(before, self.section)
        after = queue.packets(rev + 1, text + ": Added text\n", row)
        self.assertNotIn(self.key, after)
        with self.assertRaisesRegex(ValueError, "Source changed"):
            compile_rule("R2934043L109", after["R2934043L109"], self.example)
        self.assertEqual(self.example["source"], before["source"])

    def test_typed_expressions_and_cases(self):
        for term in ["lambda: True", "defaultsApply or unknown", "defaultsApply > 1",
                     "acting * assigned > 0", "acting", "1 < 2", "acting + -1 > 2",
                     "acting.real == 0", "foo()", "acting > 0\n#check"]:
            with self.subTest(term=term), self.assertRaises(ValueError):
                compile_rule(self.key, self.section, {**self.example, "when": term})
        for value in (False, -3, 2.5, "3", None):
            changed = copy.deepcopy(self.example)
            changed["examples"][0]["input"]["acting"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                compile_rule(self.key, self.section, changed)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('{"when": "a", "when": "b"}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                read_draft(path)

    def test_kernel_rejects_false_proof_and_example(self):
        broken = copy.deepcopy(self.example)
        broken["examples"][0]["supports"] = False
        bad_theorem = {**self.example, "requires": "acting > assigned"}
        code = "import Std\n" + compile_rule(self.key, self.section, broken)
        code += compile_rule(self.key, self.section, bad_theorem).replace("Draft.R", "Draft.OtherR")
        result = subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", "--stdin"],
                                cwd=queue.ROOT, input=code, capture_output=True, text=True, timeout=90)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("decide", result.stdout)
        self.assertIn("grind", result.stdout)

    def test_offline_no_public_write_or_overwrite(self):
        with tempfile.TemporaryDirectory(dir=queue.ROOT) as temp, patch.object(queue, "DRAFTS", Path(temp)), \
                patch.object(queue, "gh", side_effect=AssertionError), contextlib.redirect_stdout(io.StringIO()):
            one = {self.key: self.section}
            queue.start(one, set(), offline=True, claim=False)
            path = Path(temp) / f"{self.key}.json"
            self.assertEqual(read_draft(path)["source"], self.section["source"])
            path.write_text("work in progress")
            queue.start(one, set(), offline=True, claim=False)
            self.assertEqual(path.read_text(), "work in progress")
            with self.assertRaises(ValueError):
                queue.start(one, {self.key}, offline=True, claim=False)

    def test_priority_expiration_and_concurrent_claim(self):
        now = datetime(2026, 12, 12, tzinfo=timezone.utc)
        def issue(n, days=1, **changes):
            return dict({"number": n, "owner": "a", "title": "[Lean] " + self.key, "state": "open",
                         "created_at": (now-timedelta(days=days)).isoformat()}, **changes)
        active = queue.live_claims([issue(7), issue(1, 7), issue(2, state="closed"),
                                    issue(3, pull_request={}), issue(4, title="misc"), issue(6)], now)
        self.assertEqual(active[self.key]["number"], 6)
        one = {self.key: self.section}
        self.assertEqual(queue.choose(one, set(), active, "a"), self.key)
        with self.assertRaises(ValueError):
            queue.choose(one, set(), active, "b")
        with patch.object(queue, "claims", return_value=active), \
                patch.object(queue, "gh", return_value="https://github.com/test/issues/7"), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(ValueError, "not confirmed"):
            queue.reserve(self.key, self.section, "b")

    def test_claim_stops_before_duplicate(self):
        with patch.object(queue, "gh", return_value="b"), patch.object(queue, "reserve") as reserve, \
                patch.object(queue, "claims", return_value={self.key: dict(number=1, owner="a")}), \
                self.assertRaisesRegex(ValueError, "Already taken"):
            queue.confirm_claim(self.sources, self.key)
        reserve.assert_not_called()

    def test_annotation_after_a_complete_sentence_is_not_a_repeal(self):
        # The first schedule to the Consumer Protection Law adds a note on the next line.
        entry = "@ 1. (תיקון: תשס״ה) : שירותי מלונאות בישראל.\n: ((פורסמו תקנות.))"
        self.assertEqual(queue.candidates({self.key: dict(text=entry)}, set(), {}), [self.key])

    def test_skip_consolidations_and_repealed_items(self):
        for label in ("@ 2. : ((הנוסח שולב))", "@ 29. (תיקון: תשכ״ד) : (((בוטל).))"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                queue.choose({"R1L2": dict(text=label)}, set(), {}, None)

    def test_amendment_comments_before_consolidation_notices(self):
        # Insolvency Law §§359–372 use comments on both sides of the colon.
        packets = {k: v for k, v in self.sources.items() if k.startswith("R3099035L")}
        skipped = set(packets) - set(queue.candidates(packets, set(), {}))
        self.assertEqual({packets[k]["label"] for k in skipped}, {str(n) for n in range(359, 373)})
        self.assertTrue(all("<!--" in packets[k]["text"] and "הנוסח שולב" in packets[k]["text"]
                            for k in skipped))
        actual = "@ 1. <!-- amendment --> : הוראה תקפה. ((הערה))"
        self.assertEqual(queue.candidates({self.key: dict(text=actual)}, set(), {}), [self.key])


if __name__ == "__main__":
    unittest.main()
