import contextlib
import copy
import io
import json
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

    def test_example_limit(self):
        rows = [{"input": {"defaultsApply": True, "assigned": 24, "acting": n},
                 "supports": n > 12} for n in range(25)]
        draft = {**self.example, "examples": rows[:24]}
        self.assertEqual(compile_rule(self.key, self.section, draft).count("example :"), 24)
        with self.assertRaisesRegex(ValueError, "Supply 2–24 examples"):
            compile_rule(self.key, self.section, {**draft, "examples": rows})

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
            queue.start(one, set(), offline=True, claim=False, size=1)
            path = Path(temp) / f"{self.key}.json"
            self.assertEqual(read_draft(path)["source"], self.section["source"])
            path.write_text("work in progress")
            queue.start(one, set(), offline=True, claim=False, size=1)
            self.assertEqual(path.read_text(), "work in progress")
            with self.assertRaises(ValueError):
                queue.start(one, {self.key}, offline=True, claim=False, size=1)

    def test_priority_expiration_and_concurrent_claim(self):
        now = datetime(2026, 12, 12, tzinfo=timezone.utc)
        def issue(n, days=1, **changes):
            return dict({"number": n, "owner": "a", "title": "[Lean] " + self.key, "state": "open",
                         "created_at": (now-timedelta(days=days)).isoformat()}, **changes)
        active = queue.live_claims([issue(7), issue(1, 7), issue(2, state="closed"),
                                    issue(3, pull_request={}), issue(4, title="misc"), issue(6)], now)
        self.assertEqual(active[self.key]["number"], 6)
        one = {self.key: self.section}
        self.assertEqual(queue.choose(one, set(), active, "a", size=1), [self.key])
        with self.assertRaises(ValueError):
            queue.choose(one, set(), active, "b", size=1)
        with patch.object(queue, "claims", return_value=active), \
                patch.object(queue, "gh", return_value="https://github.com/test/issues/7"), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(ValueError, "not confirmed"):
            queue.reserve([self.key], one, "b")

    def test_claim_stops_before_duplicate(self):
        with patch.object(queue, "gh", return_value="b"), patch.object(queue, "reserve") as reserve, \
                patch.object(queue, "claims", return_value={self.key: dict(number=1, owner="a")}), \
                self.assertRaisesRegex(ValueError, "Already taken"):
            queue.confirm_claim(self.sources, [self.key])
        reserve.assert_not_called()

    def test_annotation_after_a_complete_sentence_is_not_a_repeal(self):
        # The first schedule to the Consumer Protection Law adds a note on the next line.
        entry = "@ 1. (תיקון: תשס״ה) : שירותי מלונאות בישראל.\n: ((פורסמו תקנות.))"
        self.assertEqual(queue.candidates({self.key: dict(text=entry)}, set(), {}), [self.key])

    def test_skip_consolidations_and_repealed_items(self):
        for label in ("@ 2. : ((הנוסח שולב))", "@ 29. (תיקון: תשכ״ד) : (((בוטל).))"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                queue.choose({"R1L2": dict(text=label)}, set(), {}, None, size=1)

    def test_amendment_comments_before_consolidation_notices(self):
        # Insolvency Law §§359–372 use comments on both sides of the colon.
        packets = {k: v for k, v in self.sources.items() if k.startswith("R3099035L")}
        skipped = set(packets) - set(queue.candidates(packets, set(), {}))
        self.assertEqual({packets[k]["label"] for k in skipped}, {str(n) for n in range(359, 373)})
        self.assertTrue(all("<!--" in packets[k]["text"] and "הנוסח שולב" in packets[k]["text"]
                            for k in skipped))
        actual = "@ 1. <!-- amendment --> : הוראה תקפה. ((הערה))"
        self.assertEqual(queue.candidates({self.key: dict(text=actual)}, set(), {}), [self.key])

    def test_duplicate_numbers_in_one_heading_use_source_lines(self):
        keys = [f"R3099041L{n}" for n in (4768, 4776, 4781, 4784, 4793)]
        self.assertEqual(queue.batch_labels(self.sources, keys),
                         "6, 7, 8, 9 (L4784), 9 (L4793)")
        for key in keys[-2:]:
            self.assertEqual(queue.batch_labels(self.sources, [key]), f"9 (L{self.sources[key]['line']})")
            self.assertEqual(self.sources[key]["label"], "9")
        # The same number in different schedules does not collide within a heading.
        for key in ("R3098661L376", "R3098661L8065"):
            self.assertEqual(queue.batch_labels(self.sources, [key]), "2.01")

    def test_permit_schedule_numbers_and_notices(self):
        packets = {k: v for k, v in self.sources.items() if k.startswith("R3098661L")}
        available = set(queue.candidates(packets, set(), {}))
        self.assertEqual(len(available), 936)
        for line, label, selectable in [(193, "1.01", False), (6896, "10.10א", False),
                                        (7382, "19.05", False), (1058, "3.2.1.17", True),
                                        (4689, "4.01", True)]:
            with self.subTest(line=line):
                key = f"R3098661L{line}"
                self.assertEqual(packets[key]["label"], label)
                self.assertEqual(key in available, selectable)
        # The second and fifth schedules both have an item 2.01.
        first, other = "R3098661L376", "R3098661L8065"
        self.assertTrue({first, other} <= available)
        self.assertEqual([packets[k]["label"] for k in (first, other)], ["2.01", "2.01"])
        self.assertEqual([packets[k]["context"] for k in (first, other)], ["sch2", "sch5"])
        self.assertEqual(packets[first]["path"][0], "תוספת שניה")

    def test_traffic_schedules_keep_their_own_headings(self):
        # Item 1 occurs in the body and several schedules. A schedule's internal
        # sequence number can differ from the printed number after schedule 14A.
        body, first, tenth, last = (self.sources[f"R3102746L{line}"]
                                   for line in (19, 6245, 7875, 8021))
        self.assertEqual([item["label"] for item in (body, first, tenth, last)], ["1"] * 4)
        self.assertEqual(body["context"], "body")
        self.assertEqual(len({item["context"] for item in (body, first, tenth, last)}), 4)
        self.assertEqual([item["path"][0] for item in (first, tenth, last)],
                         ["תוספת ראשונה", "תוספת עשירית", "תוספת חמש עשרה"])
        self.assertTrue(first["path"][1].startswith("חלק א"))

    def test_traffic_ordinance_alternative_wording(self):
        keys = ["R3099039L1386", "R3099039L1394"]
        self.assertEqual(queue.candidates({k: self.sources[k] for k in keys}, set(), {}), keys)
        self.assertEqual(queue.batch_labels(self.sources, keys), "69א (L1386), 69א (L1394)")
        self.assertIn("החל מיום תחילתן", self.sources[keys[1]]["text"])

    def test_national_insurance_former_numbers_and_partial_repeal(self):
        packets = {k: v for k, v in self.sources.items() if k.startswith("R3103918L")}
        available = set(queue.candidates(packets, set(), {}))
        self.assertEqual(len(available), 522)
        self.assertTrue({"R3103918L422", "R3103918L1939"}.isdisjoint(available))
        # Only subsection (a) of §165 is repealed. The rest is still a task.
        self.assertIn("R3103918L1408", available)
        self.assertIn(": (ב)", packets["R3103918L1408"]["text"])
        linked = {self.key: dict(text="@ 1. [[217א]] : ((הערה))")}
        self.assertEqual(queue.candidates(linked, set(), {}), [self.key])

    def test_insurance_tables_have_separate_numbering(self):
        keys = ["R3103918L4679", "R3103918L4688", "R3103918L4931"]
        self.assertEqual(len({self.sources[k]["context"] for k in keys}), 3)
        for key in keys:
            item = self.sources[key]
            self.assertEqual(item["label"], "1")
            self.assertTrue(item["context"].startswith("לוח "))
            self.assertNotRegex(" ".join(item["path"]), r"__NOTOC__|<עוגן")
            self.assertEqual(queue.batch_labels(self.sources, [key]), "1")

    def test_alternate_wordings_in_social_and_family_laws(self):
        for rev, label, first, second in [(3103918, "283", 2638, 2641),
                                          (3102686, "7ג", 146, 170),
                                          (3024225, "20", 88, 96)]:
            keys = [f"R{rev}L{n}" for n in (first, second)]
            self.assertEqual(queue.batch_labels(self.sources, keys),
                             f"{label} (L{first}), {label} (L{second})")
            self.assertNotEqual(self.sources[keys[0]]["text"], self.sources[keys[1]]["text"])


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = queue.inventory()
        existing = {p.stem for p in queue.DRAFTS.glob("*.json")}
        drafted = existing.intersection(queue.candidates(cls.sources, set(), {}))
        cls.keys = next(queue.batches(cls.sources, drafted, 10))
        cls.group = {k: cls.sources[k] for k in cls.keys}

    def issue(self, keys, number=12):
        return dict(number=number, owner="volunteer", title="[Lean] " + " ".join(keys),
                    state="open", created_at=datetime.now(timezone.utc).isoformat())

    def test_default_five_and_explicit_single(self):
        with tempfile.TemporaryDirectory(dir=queue.ROOT) as temp, \
                patch.object(queue, "DRAFTS", Path(temp)), \
                patch.object(queue, "inventory", return_value=self.group), \
                patch.object(queue, "gh", side_effect=AssertionError), \
                patch("sys.argv", ["contribute.py", "start", "--offline"]), \
                contextlib.redirect_stdout(io.StringIO()):
            queue.main()
            files = [k for k in self.keys if (Path(temp) / f"{k}.json").exists()]
            self.assertEqual(len(files), 5)
            self.assertIn(files, list(queue.batches(self.group, self.keys, 5)))
        one = {self.keys[0]: self.group[self.keys[0]]}
        with self.assertRaisesRegex(ValueError, "--size 1"):
            queue.choose(one, set(), {}, None)
        self.assertEqual(queue.choose(one, set(), {}, None, size=1), self.keys[:1])

    def test_start_exact_sizes_and_no_publication(self):
        for size in queue.SIZES:
            out = io.StringIO()
            with self.subTest(size=size), tempfile.TemporaryDirectory(dir=queue.ROOT) as temp, \
                    patch.object(queue, "DRAFTS", Path(temp)), contextlib.redirect_stdout(out), \
                    patch.object(queue, "gh", side_effect=AssertionError):
                queue.start(self.group, set(), offline=True, claim=False, size=size)
                keys = [k for k in self.keys if (Path(temp) / f"{k}.json").is_file()]
                self.assertEqual(len(keys), size)
                self.assertIn(keys, list(queue.batches(self.group, self.keys, size)))
                self.assertIn("check " + " ".join(keys), out.getvalue())
                self.assertIn("review_drafts.py " + " ".join(keys), out.getvalue())
                self.assertIn("claim " + " ".join(keys), out.getvalue())
                for k in keys:
                    self.assertEqual(read_draft(Path(temp) / f"{k}.json"), queue.template(self.group[k]))

    def test_no_mixed_revision_context_heading_or_gaps(self):
        for field, value in [("path", ["new chapter"]), ("context", "sch1"), ("text", "@ 5. : ((בוטל))")]:
            group = copy.deepcopy(self.group)
            group[self.keys[4]][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "smaller"):
                queue.choose(group, set(), {}, None, 10)
        other = {("R1L1" if k == self.keys[-1] else k): v for k, v in self.group.items()}
        with self.assertRaises(ValueError):
            queue.choose(other, set(), {}, None, 10)
        with self.assertRaises(ValueError):
            queue.choose(self.group, {self.keys[3]}, {}, None, 10)
        for keys in [self.keys[::-1], self.keys[:2], self.keys[:4] + [self.keys[6]], self.keys[:1] * 5]:
            with self.assertRaises(ValueError):
                queue.validate_batch(self.group, keys)

    def test_one_reservation_resume_collision_and_expiry(self):
        now = datetime.now(timezone.utc)
        batch = self.issue(self.keys)
        single = self.issue([self.keys[4]], 11)
        taken = queue.live_claims([batch, single], now)
        self.assertEqual(list(taken), [self.keys[4]])
        with self.assertRaises(ValueError):
            queue.choose(self.group, set(), taken, "volunteer", 10)
        single["created_at"] = (now - timedelta(days=7)).isoformat()
        taken = queue.live_claims([batch, single], now)
        self.assertEqual(list(taken), self.keys)
        self.assertEqual(queue.choose(self.group, set(), taken, "volunteer", 10), self.keys)
        for size in queue.SIZES:
            with self.assertRaises(ValueError):
                queue.choose(self.group, set(), taken, "someone", size)
        with self.assertRaises(ValueError):
            queue.choose(self.group, set(), taken, "volunteer", 1)
        with patch.object(queue, "check_upstream"), \
                patch.object(queue, "gh", side_effect=["volunteer", "https://github.com/test/issues/12",
                                                   "volunteer"]) as gh, \
                patch.object(queue, "claims", side_effect=[{}, taken, taken]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            queue.confirm_claim(self.group, self.keys)
            queue.confirm_claim(self.group, self.keys)
            self.assertEqual(gh.call_count, 3)
            self.assertIn(batch["title"], gh.call_args_list[1].args)
        self.assertEqual(queue.live_claims([batch], now + timedelta(days=8)), {})

    def test_retry_resumes_files_and_preserves_edits(self):
        for size in queue.SIZES:
            active = {}

            def record(keys, group, who):
                issue = self.issue(keys)
                active.update(dict.fromkeys(keys, issue))
                return issue

            with self.subTest(size=size), tempfile.TemporaryDirectory(dir=queue.ROOT) as temp, \
                    patch.object(queue, "DRAFTS", Path(temp)), patch.object(queue, "check_upstream"), \
                    patch.object(queue, "gh", return_value="volunteer"), \
                    patch.object(queue, "claims", return_value=active), \
                    patch.object(queue, "reserve", side_effect=record) as reserve, \
                    contextlib.redirect_stdout(io.StringIO()):
                queue.start(self.group, set(), offline=False, claim=True, size=size)
                keys = list(active)
                self.assertEqual(len(keys), size)
                edited = Path(temp) / f"{keys[0]}.json"
                edited.write_text("unfinished edit")
                for partial in (False, True):
                    if partial:
                        (Path(temp) / f"{keys[-1]}.json").unlink()
                    existing = {p.stem for p in Path(temp).glob("*.json")}
                    queue.start(self.group, existing, offline=False, claim=True, size=size)
                    self.assertEqual({p.stem for p in Path(temp).glob("*.json")}, set(keys))
                    if not partial or size > 1:
                        self.assertEqual(edited.read_text(), "unfinished edit")
                reserve.assert_called_once()

    def test_one_landed_draft_blocks_both_public_claim_paths(self):
        landed = self.keys[2]
        tree = dict(truncated=False, tree=[dict(path=f"contributions/drafts/{landed}.json")])
        keys = self.keys[:5]
        group = {k: self.group[k] for k in keys}
        for resume in (False, True):
            active = dict.fromkeys(keys, self.issue(keys)) if resume else {}
            with self.subTest(resume=resume), patch.object(queue, "claims", return_value=active), \
                    patch.object(queue, "gh", side_effect=["volunteer", json.dumps(tree)] * 2) as gh, \
                    patch.object(queue, "reserve") as reserve:
                with self.assertRaisesRegex(ValueError, landed):
                    queue.confirm_claim(group, keys)
                with self.assertRaisesRegex(ValueError, landed):
                    queue.start(group, set(), offline=False, claim=True, size=5)
                reserve.assert_not_called()
                for request in gh.call_args_list[1::2]:
                    self.assertIn("git/trees/main?recursive=1", request.args[1])

    def test_incomplete_upstream_tree_blocks_publication(self):
        with patch.object(queue, "gh", return_value='{"truncated": true, "tree": []}'), \
                self.assertRaisesRegex(ValueError, "incomplete"):
            queue.check_upstream(self.keys)

    def test_upstream_check_uses_exact_draft_paths(self):
        # A real ten-section batch can contain both L8 and L80.
        short, longer = "R2933984L8", "R2933984L80"
        tree = dict(truncated=False, tree=[dict(path=f"examples/{short}.json"),
                                           dict(path=f"contributions/drafts/{longer}.json")])
        with patch.object(queue, "gh", return_value=json.dumps(tree)):
            queue.check_upstream([short])
            with self.assertRaisesRegex(ValueError, rf"Already on main: {longer}\."):
                queue.check_upstream([short, longer])

    def test_status_includes_inline_reviews_and_resolution(self):
        url = "https://github.com/test/pull/1"
        summary = dict(url=url, comments=[], reviews=[dict(body="Summary")])
        threads = [dict(isResolved=done, path="draft.json", line=7,
                        comments=dict(nodes=[dict(body="Inline", url=url + "#discussion")], totalCount=1))
                   for done in (False, True)]
        with patch.object(queue, "gh", side_effect=[
                json.dumps(summary), "\n".join(map(json.dumps, threads))]) as gh:
            result = queue.pr_status(1)
        self.assertEqual(result["reviews"], summary["reviews"])
        self.assertEqual(result["reviewThreads"], threads)
        self.assertIn("--paginate", gh.call_args.args)
        self.assertIn("isResolved", " ".join(gh.call_args.args))
        threads[0]["comments"]["totalCount"] = 101
        with patch.object(queue, "gh", side_effect=[json.dumps(summary), json.dumps(threads[0])]):
            self.assertEqual(queue.pr_status(1)["reviewThreads"][0]["moreRepliesAt"], url + "/files")

    def test_status_includes_rule_feedback_for_current_job(self):
        url = f"https://github.com/{queue.REPO}/actions/runs/8/job/9"
        check = dict(name="Rule review", detailsUrl=url, workflowName="CI",
                     status="COMPLETED", conclusion="FAILURE")
        pr = dict(headRefOid="abc", statusCheckRollup=[check, dict(check, name="Unrelated"),
                  dict(check, detailsUrl="https://example.org/9")])
        note = dict(path="draft.json", line=9, level="failure", message="Missing boundary")
        with patch.object(queue, "gh", side_effect=[json.dumps(pr), json.dumps(note), ""]) as gh:
            result = queue.pr_status(1)
            self.assertIn(f"repos/{queue.REPO}/check-runs/9/annotations", gh.call_args_list[1].args)
        self.assertEqual(result["ruleReview"], [dict(url=url, status="COMPLETED", conclusion="FAILURE",
                                                    annotations=[note])])
        with patch.object(queue, "gh", side_effect=[json.dumps(pr), ValueError("Unavailable"), ""]):
            self.assertIn("error", queue.pr_status(1)["ruleReview"][0])

    def test_submit_one_checked_pr_only(self):
        keys = self.keys[:5]
        files = []
        for k in keys:
            path = f"contributions/drafts/{k}.json"
            sha = subprocess.check_output(["git", "hash-object", path], cwd=queue.ROOT, text=True).strip()
            files.append(dict(filename=path, status="added", sha=sha))
        taken = dict.fromkeys(keys, self.issue(keys))
        with patch.object(queue, "claims", return_value=taken), patch.object(queue, "check") as check, \
                contextlib.redirect_stdout(io.StringIO()):
            for changes in [files[:-1], files + [files[0]], [{**files[0], "sha": "stale"}] + files[1:],
                            [{**files[0], "status": "modified"}] + files[1:]]:
                with patch.object(queue, "gh", side_effect=["volunteer", json.dumps(
                        dict(status="ahead", files=changes))]) as gh, self.assertRaises(ValueError):
                    queue.submit(self.group, keys)
                self.assertEqual(gh.call_count, 2)
            with patch.object(queue, "gh", side_effect=["volunteer", json.dumps(
                    dict(status="ahead", files=files)), "https://github.com/test/pull/13"]) as gh:
                queue.submit(self.group, keys)
                check.assert_called_with(self.group, keys)
                self.assertEqual(gh.call_count, 3)
                args = gh.call_args.args
                self.assertEqual(args[:2], ("pr", "create"))
                self.assertIn("volunteer:codex/rule-" + keys[0], args)
                self.assertIn("Closes #12", args[-1])
                for k in keys:
                    self.assertIn(k, args[-1])


if __name__ == "__main__":
    unittest.main()
