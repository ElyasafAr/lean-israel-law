"""Synthetic markup fixtures. No source download or proof rebuild required."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from parse import parse_page
from section_versions import groups, lookup, observe, write_report
from search_index import signature


def records(text, revision=17):
    return observe(parse_page(3, "מקור:חוק דוגמה", text), text, revision)


class Occurrences(unittest.TestCase):
    def test_original_spans_comments_and_display_labels(self):
        text = ("<!--\n@ 9. hidden\n-->\n= פרק א =\n@ 1. חוק\n"
                ": (((החל מיום 20.5.2027):))\n: [[#7|לקריאה]]\n\n= טופס א =\n@ 1. טופס")
        inst = parse_page(3, "מקור:חוק דוגמה", text)
        before = copy.deepcopy(inst)
        a, b = observe(inst, text, 17)
        self.assertEqual(inst, before)
        self.assertEqual((a["line"], a["end_line"], b["line"], b["end_line"]), (5, 8, 10, 10))
        self.assertEqual(a["raw"], text[text.index("@ 1. חוק"):text.index("= טופס א")])
        self.assertIn("לקריאה", a["cleaned"])
        self.assertNotIn("#7", a["cleaned"])
        note, = a["evidence"]
        self.assertEqual(note["raw"], text[note["offset_start"]:note["offset_stop"]])
        self.assertEqual((note["line"], note["start"]), (6, "2027-05-20"))
        self.assertEqual((b["ctx"], b["schedule"], b["path"]), ("sch1", "טופס א", ["טופס א"]))
        self.assertNotEqual(a["occurrence_id"], records(text, 18)[0]["occurrence_id"])

    def test_numbering_note_scoped_to_one_occurrence(self):
        a, b, c = rows = records("@ 7. A\n: (((ספרור שגוי במקור; [[הסבר]]).))\n"
                                 "@ 7. B\n: (24) (((מספור שגוי במקור):)) item\n"
                                 "@ 7. C\n: ordinary")
        self.assertEqual(a["explanation"], ["documented_numbering"])
        self.assertEqual(b["explanation"], ["unknown"])
        self.assertEqual(b["evidence"][0]["scope"], "subdivision")
        self.assertEqual(b["evidence"][0]["labels"], ["(24)"])
        self.assertEqual(c["evidence"], [])
        self.assertEqual(groups(rows)[0]["documented_numbering"], [a["occurrence_id"]])

    def test_prose_hidden_comment_and_preceding_note_cannot_govern_next_row(self):
        a, b = records("@ 1. A\n: (((נוסח עתידי):))\n@ 2. B\n<!--\n: (((מספור שגוי במקור):))\n-->\n"
                       ": quoted (((נוסח עתידי):))\n: [[#1|(((מספור שגוי במקור):))]]")
        self.assertEqual(a["validity"]["status"], "unresolved")
        self.assertFalse(b["evidence"])
        self.assertEqual(b["explanation"], ["unknown"])

    def test_mixed_paths_preserve_heading_collision_and_possible_restart(self):
        rows = records("= תוספת שניה =\n== א ==\n@ 1. A\n@ 1. B\n== ב ==\n@ 1. C\n= תוספת ראשונה =\n@ 1. D")
        self.assertEqual([r["ordinal"] for r in rows], [1, 2, 3, 1])
        group, = groups(rows)
        self.assertEqual(group["schedule"], "תוספת שניה")
        self.assertTrue(group["possible_restart"])
        self.assertEqual([p["same_heading_repeat"] for p in group["paths"]], [True, False])
        filtered = lookup(rows, "sch1", "1", path=["תוספת שניה", "ב"])
        self.assertEqual(filtered["candidates"], [rows[2]["occurrence_id"]])


    def test_observation_requires_a_revision_and_leaves_default_parse_unchanged(self):
        text = "@ 3. Name\n: (((נוסח עתידי):))"
        bare = parse_page(3, "מקור:דוגמה", text)
        full = parse_page(3, "מקור:דוגמה", text, observe_revision=81)
        self.assertEqual(full.pop("occurrences")[0]["explanation"], ["future_version"])
        self.assertEqual(full, bare)
        with self.assertRaises(ValueError):
            parse_page(3, "מקור:דוגמה", text, observe_revision=0)


class Timing(unittest.TestCase):
    def test_inclusive_boundaries_and_full_subdivision_witness(self):
        rows = records("@ Heading\n@ 1. A\n: (((עד יום 19.5.2027):))\n: (א) one\n"
                       "@ 1. A\n: (((החל מיום 20.5.2027):))\n: (א) two\n:: (1) future")
        old = lookup(rows, "body", "1", as_of="2027-05-19", subdivision="(א)(1)")
        new = lookup(rows, "body", "1", as_of="2027-05-20", subdivision="(א)/(1)")
        self.assertEqual((old["witness_index"], new["witness_index"]), (0, 1))
        self.assertFalse(old["subdivision_matched"])
        self.assertTrue(new["subdivision_matched"])
        self.assertFalse(lookup(rows, "body", "1", as_of="2027-05-20", subdivision="(1)")["subdivision_matched"])
        self.assertEqual(lookup(rows, "body", "1")["status"], "pending")
        self.assertEqual(lookup(rows, "sch1", "1", as_of="2027-05-20")["status"], "absent")

    def test_open_conditions_missing_notes_invalid_dates_and_overlap(self):
        for note in ("", "החל מיום פרסומו של חוק התקציב לשנת הכספים 2026",
                     "החל מהיום הקובע ביום 1.1.2029", "החל מיום 31.2.2026", "נוסח עתידי",
                     "החל מיום 1.1.2025", "החל מיום 1.1.2029 אם יתקבל אישור"):
            with self.subTest(note=note):
                rows = records("@ 1. A\n: (((החל מיום 1.1.2024):))\n@ 1. B\n" +
                               (f": ((({note}):))" if note else ""))
                answer = lookup(rows, "body", "1", as_of="2026-01-01")
                self.assertEqual(len(answer["candidates"]), 2)
                self.assertEqual(answer["status"], "pending")
                self.assertIsNone(answer["witness"])

    def test_temporary_interval_and_local_note(self):
        rows = records("@ 1. A\n: (((הוראת שעה מיום 1.1.2026 עד יום 31.12.2026):))\n"
                       ": (א) (((החל מיום 21.12.2026):)) local")
        for day in ("2026-01-01", "2026-12-31"):
            answer = lookup(rows, "body", "1", as_of=day, subdivision="(א)")
            self.assertEqual(answer["status"], "selected")
            self.assertIsNone(answer["subdivision_matched"])
        for day in ("2025-12-31", "2027-01-01"):
            self.assertEqual(lookup(rows, "body", "1", as_of=day)["status"], "outside_bounds")


class OfflineReport(unittest.TestCase):
    def test_publication_check_detects_wrong_revision_and_missing_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs/data/search").mkdir(parents=True)
            (root / "results").mkdir()
            (root / "pages").mkdir()
            laws = [["Example"]]
            (root / "docs/data/laws.json").write_text(json.dumps(laws))
            (root / "docs/data/search/manifest.json").write_text(
                json.dumps({"catalog": signature(laws), "revisions": [17]}))
            (root / "results/duplicates.csv").write_text("instrument,context,section,times\nExample,body,1,2\n")
            page = dict(pageid=3, title="מקור:Example", timestamp="2026-01-01")
            for revision, count in ((17, 2), (18, 2), (17, 1)):
                (root / "manifest.json").write_text(json.dumps([dict(page, revid=revision)]))
                (root / "pages/3.txt").write_text("@ 1. Test\n" * count)
                if (revision, count) == (17, 2):
                    write_report(root / "out", source=root, check_root=root)
                else:
                    with self.assertRaisesRegex(ValueError, "publication"):
                        write_report(root / "out", source=root, check_root=root)

    def test_empty_dump_page_is_skipped_but_a_published_page_cannot_disappear(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs/data/search").mkdir(parents=True)
            (root / "results").mkdir()
            (root / "pages").mkdir()
            (root / "results/duplicates.csv").write_text("instrument,context,section,times\n")
            laws = [["Example"]]
            (root / "docs/data/laws.json").write_text(json.dumps(laws))
            (root / "docs/data/search/manifest.json").write_text(
                json.dumps({"catalog": signature(laws), "revisions": [17]}))
            pages = [dict(pageid=n, revid=rev, title="מקור:" + name, timestamp="2026-01-01")
                     for n, rev, name in [(3, 17, "Example"), (4, 18, "Blank")]]
            (root / "manifest.json").write_text(json.dumps(pages))
            (root / "pages/3.txt").write_text("@ 1. First")
            (root / "pages/4.txt").write_text("")
            out = root / "report.jsonl"
            write_report(out, source=root, check_root=root)
            original = out.read_bytes()
            self.assertEqual(json.loads(original)["source"]["pageid"], 3)
            (root / "pages/3.txt").write_text("  \n")
            with self.assertRaisesRegex(ValueError, "Published source page is empty"):
                write_report(out, source=root, check_root=root)
            self.assertEqual(original, out.read_bytes())
            (root / "manifest.json").write_text(json.dumps(pages[1:]))
            with self.assertRaisesRegex(ValueError, "Empty sample or manifest"):
                write_report(out, source=root, check_root=root)
            self.assertEqual(original, out.read_bytes())
            (root / "manifest.json").write_text(json.dumps(pages))
            (root / "pages/3.txt").write_text("@ 1. First")
            laws.append(["Another published title"])
            (root / "docs/data/laws.json").write_text(json.dumps(laws))
            (root / "docs/data/search/manifest.json").write_text(
                json.dumps({"catalog": signature(laws), "revisions": [17, 20]}))
            with self.assertRaisesRegex(ValueError, "does not cover"):
                write_report(out, source=root, check_root=root)
            self.assertEqual(original, out.read_bytes())

    def test_manifest_and_sample_agree_bad_input_preserves_report(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            sample, out = source / "sample.json", source / "report.jsonl"
            page = dict(pageid=3, revid=17, title="מקור:חוק דוגמה", timestamp="2025-01-01T00:00:00Z")
            text = "@ 1. A\n@ 1. B"
            manifest = source / "manifest.json"
            manifest.write_text(json.dumps([page]))
            (source / "pages").mkdir()
            (source / "pages/3.txt").write_text(text, encoding="utf-8")
            write_report(out, source=source)
            expected = out.read_bytes()
            self.assertEqual(json.loads(expected)["groups"][0]["lookup"]["status"], "pending")
            revision = dict(page, slots={"main": {"content": text}})
            sample.write_text(json.dumps({"query": {"pages": [dict(page, revisions=[revision])]}}))
            write_report(out, sample=sample)
            self.assertEqual(out.read_bytes(), expected)
            manifest.write_text(json.dumps([page, page]))
            with self.assertRaises(ValueError):
                write_report(out, source=source)
            self.assertEqual(out.read_bytes(), expected)
