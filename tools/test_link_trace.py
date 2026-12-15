"""Exercise the decoder and reconciliation together, including the review gate."""
import json
from pathlib import Path
import tempfile
import unittest

from link_trace import export
from reconcile_links import reconcile


class LinkTrace(unittest.TestCase):
    def test_anchors_and_multiple_checks_keep_source_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            traces = {}
            for key in "ABCD":
                early = key in "AC"
                section = 8 if early else 7
                raw = (f"<!-- hidden\n[[סעיף 1]] -->\n@ 7. Body\nראו [[#{section}|סעיף 7]] כאן\n"
                       "= תוספת ראשונה =\n@ 7. Schedule\n[[סעיף 7]] [[סעיף 7]]\n"
                       "[[סעיפים 7 עד 8 לתוספת הראשונה]]\n[[טופס א]]")
                rev = dict(revid=1 if early else 2, timestamp="2026-01-01",
                           slots={"main": {"content": raw}})
                sample = root / "input"
                sample.write_text(json.dumps({"query": {"pages": [
                    dict(pageid=10, title="מקור:חוק דוגמה", revisions=[rev])]}}))
                traces[key] = root / key
                export(traces[key], sample=sample, experimental=key in "CD")
                meta, first, a, b, span, form = map(json.loads, traces[key].read_text().splitlines())
                self.assertEqual(meta["links"], 5)
                self.assertEqual((first["line"], first["raw_target"], first["text"]),
                                 (4, "#" + str(section), "סעיף 7"))
                self.assertNotEqual(a["link_id"], b["link_id"])
                self.assertEqual((a["ordinal"], b["ordinal"]), (1, 2))
                self.assertEqual(a["checks"][0]["candidates"], ["body", "sch1"])
                self.assertEqual(form["checks"][0]["result"], "unsupported")
                if key in "CD":
                    self.assertEqual([c["label"] for c in span["checks"]], ["7", "8"])
            summary = reconcile(traces, root / "out")
            self.assertEqual(summary["edits"]["raw_target"], 1)
            self.assertEqual(summary["comparisons"]["AB"]["status"]["resolved"], 1)
            self.assertEqual(summary["comparisons"]["AC"]["added_checks"], {"internal": 2})
            self.assertTrue(summary["coverage_or_flags_need_review"])

    def test_rejects_empty_edition_without_replacing_previous_trace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "manifest.json").write_text("[]")
            (root / "redirects.json").write_text("{}")
            output = root.parent / (root.name + ".out")
            self.addCleanup(output.unlink)
            output.write_text("previous")
            with self.assertRaisesRegex(ValueError, "empty trace"):
                export(output, source=root)
            self.assertEqual(output.read_text(), "previous")
