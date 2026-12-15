import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from link_trace import export
from trace_evidence import trace_findings


class TraceEvidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.sample = Path(temporary.name) / "sample"
        self.trace = Path(temporary.name) / "trace"

    def generate(self, text, rev=11, experimental=False):
        def page(pid, version, title, content):
            revision = dict(revid=version, timestamp="2026-01-01",
                            slots={"main": {"content": content}})
            return dict(pageid=pid, title="מקור:" + title, revisions=[revision])

        data = [page(1, rev, "חוק דוגמה", text),
                page(2, 20, "חוק אחר", '<שם> חוק אחר, התשנ"ה-1995\n@ 1. Other')]
        self.sample.write_text(json.dumps({"query": {"pages": data}}))
        self.meta = export(self.trace, sample=self.sample, experimental=experimental)
        return list(trace_findings(self.trace))

    def test_range_expands_but_repeated_links_are_distinct(self):
        text = ("@ 2. A\n@ 8. B\n= תוספת ראשונה =\n@ 2. C\n@ 8. D\n"
                "[[תקנות 2 עד 8]] [[סעיף 2]] [[סעיף 2]]")
        a, b, c, d = rows = self.generate(text)
        self.assertEqual(rows, list(trace_findings(self.trace)))
        self.assertEqual(len({f["finding_id"] for f in rows}), 4)
        self.assertEqual(a["link_id"], b["link_id"])
        self.assertNotEqual(c["link_id"], d["link_id"])
        self.assertEqual([r["citation"]["ordinal"] for r in rows], [1, 1, 2, 3])
        self.assertEqual([r["citation"]["check_index"] for r in rows], [0, 1, 0, 0])
        self.assertEqual([r["citation"]["label"] for r in rows], ["2", "8", "2", "2"])
        self.assertEqual(a["citation"]["candidates"], ["body", "sch1"])
        self.assertEqual(a["machine_result"], "ambiguous")
        self.assertEqual(a["source"]["digest"], hashlib.sha256(text.encode()).hexdigest())
        self.assertEqual(a["source"]["line"], 6)
        self.assertTrue(a["source"]["url"].endswith("oldid=11"))
        self.assertEqual(a["provenance"]["trace_snapshot_sha256"], self.meta["snapshot"])
        self.assertEqual(a["provenance"]["decoder_sha256"], self.meta["decoder"])
        for key in ("code_revision", "proof_inputs_sha256", "registry_sha256", "source_manifest_sha256"):
            self.assertIsNone(a["provenance"][key])

    def test_exclusions_candidates_and_historical_year(self):
        text = ('@ 1. A\n[[https://example.org|example]] [[טופס א]]\n'
                '[[חוק אחר, התשכ"ח-1968]]\n[[#7|סעיף 1]]')
        skipped, form, title, section = self.generate(text)
        self.assertEqual((skipped["category"], skipped["machine_result"]), ("skip", "unchecked"))
        self.assertEqual((form["category"], form["machine_result"]), ("struct", "unsupported"))
        self.assertEqual(form["check_method"], "python_classification")
        self.assertEqual(title["explanation"], "year_conflict")
        self.assertIsNone(title["citation"]["target"])
        self.assertEqual(title["citation"]["nearest"], 2)
        self.assertEqual(section["citation"]["raw_target"], "#7")
        self.assertEqual(section["citation"]["label"], "7")
        self.assertEqual(section["machine_result"], "unmatched")
        self.assertEqual(section["check_method"], "python_lookup")

    def test_subdivision_and_revision_binding(self):
        text = "@ 1. A\n: (א) text\n[[סעיף 1(א)(2)]]"
        a, b = self.generate(text)
        self.assertEqual(a["link_id"], b["link_id"])
        self.assertNotEqual(a["finding_id"], b["finding_id"])
        self.assertEqual(b["category"], "subdivision")
        self.assertEqual(b["citation"]["subdivision_path"], ["(א)", "(2)"])
        self.assertEqual(b["citation"]["occurrence"], 1)
        candidate = self.generate(text, experimental=True)[0]
        self.assertEqual(a["link_id"], candidate["link_id"])
        self.assertNotEqual(a["finding_id"], candidate["finding_id"])
        revised = self.generate(text, rev=12)[0]
        self.assertNotEqual(a["finding_id"], revised["finding_id"])
        self.assertNotEqual(a["link_id"], revised["link_id"])

    def test_rejects_partial_repeated_and_invalid_rows(self):
        self.generate("@ 1. A\n[[סעיף 1]] [[סעיף 1]]")
        manifest, a, b = map(json.loads, self.trace.read_text(encoding="utf-8").splitlines())
        for stream in ([manifest, a], [manifest, a, a], [manifest, a, dict(b, revision=12)],
                       [manifest, a, dict(b, checks=[])], [manifest, a, dict(b, digest="bad")],
                       [dict(manifest, schema_version=9), a, b]):
            self.trace.write_text("\n".join(map(json.dumps, stream)))
            with self.assertRaises(ValueError):
                list(trace_findings(self.trace))
