"""Small, synthetic link comparisons for the four-run audit."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from reconcile_links import reconcile, RUNS


def link(revision, *outcomes, index=1, target="#7", **kwargs):
    checks = [dict(kind="section", context="sch2", label=str(7 + i), sub="", target=20, result=value)
              for i, value in enumerate(outcomes)]
    row = dict(provider="fixture", native_id=20, revision=revision, site="sch1:3", ordinal=index,
               raw_target=target, text="סעיף 7", heading_path=["תוספת"], line=revision + 10,
               link_id=f"{revision}-{index}", before="ראו ", after=" להלן", classification="internal",
               checks=checks)
    row.update(kwargs)
    return row


class Reconcile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.output = root / "report.json"
        self.paths = {k: root / (k + ".jsonl") for k in RUNS}
        self.meta = {k: dict(type="manifest", schema_version=1, registry="reg", toolchain="v1",
                             normalization="norm", snapshot="pre" if k in "AC" else "post",
                             decoder="existing" if k in "AB" else "candidate") for k in RUNS}
        self.runs = {"A": [link(1, "unmatched", "matched")], "B": [link(2, "matched", "matched", target="#7b")],
                     "C": [link(1, "matched", "matched")], "D": [link(2, "matched", "matched", target="#7b")]}

    def run_report(self, items=None):
        def write(path, lines):
            path.write_text("".join(json.dumps(row) + "\n" for row in lines), encoding="utf-8")
        for k, path in self.paths.items():
            meta = dict(links=len(self.runs[k]))
            meta.update(self.meta[k])
            write(path, [meta] + self.runs[k])
        item_file = None
        if items is not None:
            item_file = self.output.with_suffix(".jsonl")
            write(item_file, items)
        summary = reconcile(self.paths, self.output, item_file)
        report = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(summary, report["summary"])
        return report

    def test_changed_anchor_and_shifted_line_across_both_decoders(self):
        report = self.run_report()
        self.assertIsNone(report["summary"]["reported"])
        self.assertNotIn("reported_items", report)
        row, = report["observations"]
        self.assertEqual(row["upstream_edit"], ["raw_target"])
        self.assertTrue(row["earlier_finding"])
        self.assertEqual(row["old"]["line"] + 1, row["new"]["line"])
        self.assertEqual({p: d["status"] for p, d in row["comparisons"].items()},
                         {"AB": "resolved", "AC": "resolved", "BD": "unaffected",
                          "CD": "unaffected", "AD": "resolved"})
        self.assertFalse(row["comparisons"]["CD"]["changed"])
        self.assertEqual(report["runs"]["D"]["checks"]["section"]["matched"], 2)
        self.assertFalse(report["summary"]["coverage_or_flags_need_review"])

    def test_claims_need_both_revisions_and_do_not_multiply_overlap(self):
        claim = dict(provider="fixture", native_id=20, old_revision=1, new_revision=2)
        ids = dict(claim, old_link_id="1-1", new_link_id="2-1")
        report = self.run_report([dict(ids, item_id="I", manual_disposition="inconclusive", evidence="example"),
                                  dict(claim, item_id="II", text="סעיף 7", old_target="#7", new_target="#7b"),
                                  dict(ids, item_id="III", old_revision=0),
                                  dict(ids, item_id="IV", native_id=404), {"item_id": "V"}])
        claimed = report["summary"]["reported"]
        self.assertEqual(claimed["items"], 5)
        self.assertEqual(claimed["status"]["unmatchable"], 3)
        self.assertEqual(claimed["distinct_edits_with_earlier_findings"], 1)
        self.assertEqual(report["reported_items"][0]["manual_disposition"], "inconclusive")
        self.assertTrue(report["reported_items"][1]["repeated_claim"])
        self.assertIsNone(report["reported_items"][2]["earlier_finding"])

    def test_repeated_anchors_do_not_match_by_ordinal_or_target(self):
        for key in RUNS:
            row = self.runs[key][0]
            self.runs[key].append(dict(row, link_id=row["link_id"]+"b", ordinal=2, raw_target="#8"))
        report = self.run_report()
        self.assertEqual(report["summary"]["alignment"], {"unpaired_old": 2, "unpaired_new": 2})
        self.assertEqual(report["summary"]["comparisons"]["AD"]["status"]["unmatchable"], 4)
        self.assertEqual(report["summary"]["comparisons"]["AC"]["status"]["resolved"], 2)
        for key in RUNS:
            self.runs[key][1]["before"] = "different neighbor"
        report = self.run_report()
        self.assertEqual(report["summary"]["alignment"], {"context_and_text": 2})
        self.assertEqual(report["summary"]["edits"]["changed_links"], 1)

    def test_pooling_across_links_cannot_hide_lost_coverage_or_new_flags(self):
        for k in "AB":
            self.runs[k] = [link(1, "unmatched"), link(1, "matched", index=2)]
        for k in "CD":
            self.runs[k] = [link(1, "unsupported", classification="struct"),
                            link(1, "matched", "unmatched", index=2)]
        for k in RUNS:
            self.meta[k]["snapshot"] = "fixed"
        report = self.run_report()
        self.assertTrue(report["controls"]["same_snapshot"])
        ac = report["summary"]["comparisons"]["AC"]
        self.assertEqual(ac["lost_checks"], {"section": 1})
        self.assertEqual(ac["added_checks"], {"section": 1})
        self.assertEqual(ac["status"]["still_unresolved"], 1)
        self.assertEqual(ac["status"]["newly_flagged"], 1)
        self.assertEqual(report["runs"]["C"]["checks"]["section"]["unsupported"], 1)
        self.assertTrue(report["summary"]["coverage_or_flags_need_review"])

    def test_swapped_range_endpoints_report_new_failure(self):
        self.runs["C"] = [link(1, "matched", "unmatched")]
        ac = self.run_report()["summary"]["comparisons"]["AC"]
        self.assertEqual(ac["added_flags"], {"section": 1})

    def test_no_edits_or_item_list_produce_no_rows(self):
        for k in RUNS:
            self.runs[k] = [link(1, "unchecked")]
            self.meta[k].update(snapshot="fixed", decoder="baseline")
        report = self.run_report()
        self.assertEqual(report["observations"], [])
        self.assertEqual(report["summary"]["unchanged_omitted"], 1)
        self.runs["D"] = [link(1, "ambiguous")]
        with self.assertRaisesRegex(ValueError, "control differs"):
            self.run_report()

    def test_changed_display_text_and_independent_anchor(self):
        for k in "BD":
            self.runs[k][0].update(text="סעיף אחר", raw_target="#7")
        row, = self.run_report()["observations"]
        self.assertEqual(row["alignment"], "context")
        self.assertEqual(row["upstream_edit"], ["text"])
        for k in RUNS:
            self.runs[k][0].update(stable_id="public-anchor", before="before" if k in "AC" else "new")
        row, = self.run_report()["observations"]
        self.assertEqual(row["alignment"], "stable_id")

    def test_missing_provider_malformed_check_and_empty_trace(self):
        self.runs["A"][0]["provider"] = "another"
        with self.assertRaisesRegex(ValueError, "providers differ"):
            self.run_report()
        self.runs["A"] = [link(1, "unexpected_status")]
        with self.assertRaisesRegex(ValueError, "invalid check"):
            self.run_report()
        self.runs["A"] = []
        with self.assertRaisesRegex(ValueError, "invalid manifest"):
            self.run_report()

    def test_cli_writes_report_before_signaling_coverage_loss(self):
        self.runs["D"] = [link(2, "unchecked", target="#7b")]
        self.run_report()
        args = [sys.executable, str(Path(__file__).with_name("reconcile_links.py"))]
        for k, path in self.paths.items():
            args += ["--" + k.lower(), str(path)]
        path = self.output.with_name("check.json")
        args += ["--output", str(path)]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = path.read_text(encoding="utf-8")
        self.assertTrue(json.loads(report)["summary"]["coverage_or_flags_need_review"])
        self.paths["B"].unlink()
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)
        self.assertEqual(path.read_text(encoding="utf-8"), report)

    def test_controls_and_partial_inputs_fail_before_replacing_report(self):
        self.output.write_text("keep")
        for field in ("registry", "toolchain", "normalization", "snapshot", "decoder", "links"):
            old = self.meta["A"].copy()
            self.meta["A"][field] = "other"
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_report()
            self.meta["A"] = old
        self.runs["A"][0]["line"] += 1
        with self.assertRaisesRegex(ValueError, "source differs"):
            self.run_report()
        self.runs["A"].append(self.runs["A"][0])
        with self.assertRaises(sqlite3.IntegrityError):
            self.run_report()
        self.assertEqual(self.output.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
