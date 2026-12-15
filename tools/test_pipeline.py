"""Small regression tests for the parser, recorded proofs and committed snapshot."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from checks import section_index
from ci_proofs import combine
from generate import internal_positions
from parse import parse_page
from proof_inputs import ROOT, fingerprint, record_matches
from refs import check_alignment, decode, parse_anchor


class Parsing(unittest.TestCase):
    def test_source_lines_survive_multiline_comments(self):
        text = "@ 1. Title\n<!--\n[[hidden]]\n-->\n: (א) [[סעיף 2]]\n@ 2. End"
        page = parse_page(1, "מקור:Example", text)
        self.assertEqual([(link["line"], link["text"]) for link in page["links"]], [(5, "סעיף 2")])
        self.assertEqual(page["sections"][1]["line"], 6)

    def test_structural_anchor_takes_precedence(self):
        self.assertEqual(parse_anchor("סעיף 3 לתוספת הראשונה")[0], "struct")
        self.assertEqual(parse_anchor("סעיף 3(א)"), ("section", ["3"], "(א)"))

    def test_reject_partial_or_misordered_inputs(self):
        pages = [{"page": "מקור:A"}, {"page": "מקור:B"}]
        check_alignment(pages, {"titles": ["A", "B"], "refs": [{}, {}]})
        for titles, refs in [(["B", "A"], [{}, {}]), (["A", "B"], [{}])]:
            with self.assertRaises(ValueError):
                check_alignment(pages, {"titles": titles, "refs": refs})


class CitationLists(unittest.TestCase):
    def decode_line(self, text):
        pages = [
            parse_page(1, "מקור:חוק דוגמה", "@ 1. Test\n" + text),
            parse_page(2, "מקור:חוק אחר", "@ 1. Target"),
            parse_page(3, "מקור:חוק שני", "@ 1. Second"),
        ]
        result, classes = decode(pages, {})
        refs = result["refs"][0]
        self.internal = [r["label"] for r in refs["internal"]]
        self.cross = [(r["label"], r["to"]) for r in refs["cross"]]
        self.external = [r["to"] for r in refs["external"]]
        self.classes = classes

    def test_list_items_are_not_section_references(self):
        self.decode_line("[[בפרטים 4]], [[5]], [[ו-6]] או [[7]]")
        self.assertEqual(self.classes["struct"], 4)
        self.assertEqual(self.internal, [])
        self.assertEqual(self.cross, [])

    def test_forward_range_follows_law_named_at_end(self):
        self.decode_line("[[+|סעיפים 16א]], [[+|17א]], [[18א עד 18ג]], [[+|24(ג)]] [[ו־37(ג) לחוק אחר]]")
        self.assertEqual(self.cross, [(n, 1) for n in ("16א", "17א", "18א", "18ג", "24", "37")])
        self.assertEqual(self.external, [1])
        self.assertEqual(self.internal, [])

    def test_previous_law_and_explicit_change_of_target(self):
        self.decode_line("[[בחוק אחר]] - [[-|תקנות 8]], [[10]], [[14]], [[סעיף 2 לחוק שני]] [[ו-3]]")
        self.assertEqual(self.cross, [("8", 1), ("10", 1), ("14", 1), ("2", 2), ("3", 2)])
        self.assertEqual(self.external, [1, 2])

    def test_explicit_targets_break_an_item_list(self):
        self.decode_line("[[בפרטים 4]], [[#5|5]], [[6]], [[סימן ד' לפרק 11]], [[+|7]], [[8 לחוק אחר]]")
        self.assertEqual(self.internal, ["5", "6"])
        self.assertEqual(self.cross, [("7", 1), ("8", 1)])

    def test_skip_words_cells_and_line_breaks_end_a_list(self):
        for separator in (" [[https://example.com|link]] ", " עבור ", " || ", "\n"):
            with self.subTest(separator=separator):
                self.decode_line("[[סעיף 3 לחוק אחר]]" + separator + "[[4]]")
                self.assertEqual(self.cross, [("3", 1)])
                self.assertEqual(self.internal, ["4"])

    def test_unresolved_law_does_not_become_local(self):
        self.decode_line("[[סעיף 3 לחוק חסר]] [[ו-4]]")
        self.assertEqual(self.classes["cross-unresolved"], 2)
        self.assertEqual(self.internal, [])
        self.assertEqual(self.external, [None])


class ScheduleTargets(unittest.TestCase):
    def decode_pages(self, first, other="@ 1. Other"):
        pages = [parse_page(1, "מקור:חוק דוגמה", first), parse_page(2, "מקור:חוק אחר", other)]
        refs = decode(pages, {})[0]["refs"][0]
        self.sections = pages[0]["sections"]
        self.citations = refs["internal"]
        self.internal = [(r["target_ctx"], r["label"]) for r in self.citations]
        self.cross = [(r["target_ctx"], r["label"]) for r in refs["cross"]]
        self.ambiguous = refs["ambiguous"]
        self.structural = refs["struct"]

    def test_body_and_sibling_cannot_borrow_a_schedule_number(self):
        self.decode_pages("[[סעיף 7]]\n@ 1. Body\n[[סעיף 7]]\n= תוספת ראשונה =\n@ 7. Only here\n"
                          "= תוספת שנייה =\n@ 1. Second\n[[סעיף 7]]")
        self.assertEqual(self.internal, [("body", "7")] * 3)
        self.assertEqual([r[-1] for r in internal_positions(self.sections, self.citations)], [3, 3, 3])

    def test_ambiguity_is_separate_and_heading_does_not_inherit_last_site(self):
        self.decode_pages("@ 1. Body\n@ 2. Body\n= תוספת =\n[[סעיף 1]]\n@ 1. Also here\n"
                          "[[סעיף 1 לחוק זה]]\n[[סעיף 2]]\n[[סעיף 3]]\n@ 3. Only here")
        self.assertEqual(self.internal, [("body", "1"), ("body", "2"), ("sch1", "3")])
        self.assertEqual([(r["site"], r["label"], r["candidates"]) for r in self.ambiguous],
                         [("sch1:", "1", ["body", "sch1"])])

    def test_explicit_schedule_uses_heading_not_encounter_order(self):
        self.decode_pages("@ 1. Main\n[[סעיף 1(א) לתוספת הראשונה]]\n[[תוספת שניה סעיף 1|לשם]]\n"
                          "= תוספת שנייה =\n@ 1. Second\n= תוספת ראשונה =\n@ 1. First\n"
                          "[[סעיף 1 לתוספת זו]]\n[[סעיף 1 לתוספת השלישית]]\n[[סעיף 1 לתוספת]]")
        self.assertEqual(self.internal, [("sch2", "1"), ("sch1", "1"), ("sch2", "1")])
        self.assertEqual(self.citations[0]["sub"], "(א)")
        self.assertEqual([r[-1] for r in internal_positions(self.sections, self.citations)], [2, 1, 2])
        self.assertEqual(self.structural, 2)

    def test_note_mark_inside_a_section_number(self):
        # חוק רישוי עסקים 7ג1, תקנות הדיג 8א and תקנות סימני המסחר 22א carry such a mark.
        self.decode_pages("@ 1. Main\n[[סעיף 7ג1]]\n[[סעיף 8א]]\n[[סעיף 22א]]\n"
                          "@ ((7))ג1. Uniform specification <עוגן 7ג1>\n@ 8((א)). Fishing\n"
                          "@ ((22א)). Amendment (תיקון: תשע\"ד)\n@ ((ראו הערה)). Not a number")
        self.assertEqual([(s["label"], s["title"]) for s in self.sections],
                         [("1", "Main"), ("7ג1", "Uniform specification <עוגן 7ג1>"),
                          ("8א", "Fishing"), ("22א", "Amendment"), ("", "((ראו הערה)). Not a number")])
        self.assertEqual([r[-1] for r in internal_positions(self.sections, self.citations)], [1, 2, 3])

    def test_explicit_missing_section_does_not_fall_back_to_body(self):
        self.decode_pages("@ 1. Main\n[[סעיף 1 לתוספת]]\n= תוספת =\n@ 2. Different")
        self.assertEqual(internal_positions(self.sections, self.citations), [("body:1", "sch1", "1", 2)])

    def test_subdivisions_are_scoped_even_if_a_number_restarts(self):
        page = parse_page(1, "מקור:חוק דוגמה", "@ 1. Main\n: (א) A\n= תוספת ראשונה =\n@ 1. First\n"
                          ": (ב) B\n= תוספת שניה =\n@ 1. Second\n: (ג) C\n@ 1. Restart\n: (ד) D")
        self.assertEqual(section_index(page), {("body", "1"): {"(א)"}, ("sch1", "1"): {"(ב)"},
                                               ("sch2", "1"): {"(ג)", "(ד)"}})

    def test_cross_instrument_and_named_body_lists(self):
        self.decode_pages("@ 1. Main\n@ 2. Main\n= תוספת =\n@ 1. Schedule\n@ 2. Schedule\n"
                          "[[סעיף 1 לחוק זה]], [[2]]\n[[סעיף 1 לחוק אחר]]\n"
                          "[[#1|סעיף 1 לתוספת הראשונה לחוק אחר]]",
                          "@ 2. Other\n= תוספת ראשונה =\n@ 1. Schedule")
        self.assertEqual(self.internal, [("body", "1"), ("body", "2")])
        self.assertEqual(self.cross, [("body", "1"), ("sch1", "1")])
        self.assertFalse(self.ambiguous)


class ProofRecords(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json", "IlLaw/Basic.lean",
                     "tools/proof_inputs.py", "tools/build-all.sh"):
            dest = self.root / name
            dest.parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / name, dest)
        (self.root / "Gen").mkdir()
        (self.root / "IlLaw.lean").write_text("import IlLaw.Basic\nimport IlLaw.Index\n")
        self.index = self.root / "IlLaw/Index.lean"
        self.index.write_text("def answer : Nat := 1\n")
        (self.root / "Gen/shard-01.lean").write_text(
            "import IlLaw.Index\nexample : answer = 1 := by decide +kernel\n")
        self.report = (f"proof inputs sha256: {fingerprint(self.root)}\n"
                       "PASS Gen/shard-01.lean\nBUILD-ALL DONE: 1 of 1 shards passed\nexit status: 0\n")

    def test_parallel_batches_require_matching_inputs_and_exact_coverage(self):
        (self.root / "Gen/shard-02.lean").write_text("example : True := by trivial")
        prefix = "proof inputs sha256: " + fingerprint(self.root) + "\n"
        a = prefix + "PASS Gen/shard-01.lean\n"
        b = prefix + "PASS Gen/shard-02.lean\n"
        self.assertTrue(record_matches(combine([b, a], self.root), self.root))
        for invalid in ([a], [a, a], [a, b, b], [a, b.replace(prefix, "stale\n")],
                        [a, b + "FAIL Gen/shard-02.lean\n"]):
            with self.assertRaises(ValueError):
                combine(invalid, self.root)

    def test_only_a_complete_matching_run_is_accepted(self):
        self.assertTrue(record_matches(self.report, self.root))
        for broken in (self.report.replace("shard-01", "shard-02"),
                       self.report.replace("exit status: 0", "exit status: 1"),
                       self.report + "PASS Gen/shard-01.lean\n",
                       self.report + "FAIL Gen/shard-01.lean\n",
                       self.report.split("\n", 1)[1]):
            self.assertFalse(record_matches(broken, self.root))
        for name in ("Gen/shard-01.lean", "IlLaw/Basic.lean", "IlLaw/Index.lean", "lean-toolchain"):
            path = self.root / name
            old = path.read_bytes()
            path.write_bytes(old + b"\n")
            self.assertFalse(record_matches(self.report, self.root), name)
            path.write_bytes(old)

    @unittest.skipUnless(shutil.which("lake"), "requires Lean")
    def test_real_lean_cache_rechecks_an_unchanged_shard_when_index_changes(self):
        def build():
            return subprocess.run(["sh", "tools/build-all.sh", "1"], cwd=self.root,
                                  capture_output=True, text=True)
        first = build()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertTrue(record_matches(first.stdout, self.root))
        cached = build()
        self.assertIn("(already checked)", cached.stdout)
        self.assertTrue(record_matches(cached.stdout, self.root))
        self.index.write_text("def answer : Nat := 2\n")
        stale = build()
        self.assertNotEqual(stale.returncode, 0)
        self.assertIn("FAIL Gen/shard-01.lean", stale.stdout)
        self.assertFalse(record_matches(stale.stdout, self.root))


class Snapshot(unittest.TestCase):
    def test_readme_only_uses_tracked_inputs_and_reports_a_stale_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("Gen", "IlLaw", "tools", "results"):
                shutil.copytree(ROOT / folder, root / folder)
            for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json"):
                shutil.copy(ROOT / name, root)
            cmd = [sys.executable, "tools/make-site.py", "--readme-only"]
            subprocess.run(cmd, check=True, cwd=root, capture_output=True)
            self.assertEqual((root / "README.md").read_bytes(), (ROOT / "README.md").read_bytes())
            self.assertFalse((root / "docs").exists())
            self.assertFalse((root / ".lake").exists())
            (root / "IlLaw/Index.lean").write_text("-- changed index")
            subprocess.run(cmd, check=True, cwd=root, capture_output=True)
            self.assertIn("No matching proof record", (root / "README.md").read_text(encoding="utf-8"))

    def test_findings_and_status_totals(self):
        counts = json.loads((ROOT / "results/counts.json").read_text(encoding="utf-8"))
        data = json.loads((ROOT / "docs/data/results.json").read_text(encoding="utf-8"))
        self.assertEqual(data["counts"], counts)
        report = (ROOT / "results/build-log.txt").read_text(encoding="utf-8")
        self.assertEqual(data["verified"], record_matches(report))
        self.assertTrue(data["verified"], "Update results/build-log.txt from a complete matching proof run")
        k, e = counts["kernel_proved"], counts["executable"]
        for report, expected in [
            ("internal-faults", k["internal_faults"]),
            ("ambiguous-sections", e["ambiguous_section_refs"]),
            ("internal-unchecked", k["internal_refs_in_instruments_without_numbered_sections"]),
            ("external-faults", k["external_faults"]),
            ("cross-faults", e["cross_section_faults"]),
            ("subdivision-faults", e["subdivision_faults"]),
        ]:
            with (ROOT / f"results/{report}.csv").open(encoding="utf-8", newline="") as f:
                self.assertEqual(sum(1 for _ in csv.DictReader(f)), expected, report)
        ambiguous = data["ambiguous"]
        self.assertEqual(len(ambiguous["rows"]), e["ambiguous_section_refs"])
        for row in ambiguous["rows"]:
            ref = dict(zip(ambiguous["head"], row))
            ctx = ref["site"].split(":", 1)[0]
            self.assertTrue(ctx.startswith("sch") and ref["site_heading"])
            self.assertEqual(ref["target_context"], "body|" + ctx)
        laws = json.loads((ROOT / "docs/data/laws.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(row[4] for row in laws), k["internal_refs_checked"] + k["external_refs_checked"])
        with (ROOT / "results/not-in-force-refs.csv").open(encoding="utf-8", newline="") as f:
            total = sum(int(row["references"]) for row in csv.DictReader(f))
        self.assertEqual(total, sum(e["refs_to_laws_not_in_force_by_source"].values()))
        self.assertEqual(total, e["refs_to_laws_not_in_force"])
