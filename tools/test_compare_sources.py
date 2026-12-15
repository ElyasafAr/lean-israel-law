"""Synthetic offline source comparison. Running this module directly exports the CI sample."""
import json
from pathlib import Path
import tempfile
import unittest

from compare_sources import compare, digest, replay
from test_openlaw_source import sample_snapshot


def page(name, kid=None):
    return dict(page=name, title=name, registry_id=kid, revision=1)


def provider(name, kid=None, aliases=(), readable=True):
    return dict(filename=name + ".txt", title=name, wikisource_url=None, registry_id=kid,
                aliases=list(aliases), readable=readable)


def fixture():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snapshot"
        sample_snapshot(path)
        sample = replay(path)
        result = compare([page("חוק לדוגמה", 111), page("תקנות לדוגמה"), page("חוק נוסף")],
                         sample["records"], [dict(knesset_id=222, name="חוק נוסף", status="תקף")])
        result["sample"] = "synthetic"
        result["snapshot_id"] = sample["snapshot_id"]
        result["manifest_sha256"] = digest((path / "manifest.json").read_bytes())
        result["files"] = sample["files"]
        return result


class Crosswalk(unittest.TestCase):
    def test_offline_report(self):
        result = fixture()
        self.assertEqual(result, fixture())
        self.assertEqual(result["counts"], dict(matched=1, ambiguous=0, conflicting=0, unreadable=1,
                                                candidate=1, wikisource_only=1, openlaw_only=0))
        gap, = result["registry_gaps"]
        self.assertEqual(gap["ingested_name_candidates"], [2])
        self.assertFalse(gap["public_id_matches"])
        self.assertIsNone(gap["live_page_exists"])

    def test_repeated_ids_are_never_collapsed(self):
        for public, remote in (([page("A", 1), page("B", 1)], [provider("A", 1)]),
                               ([page("A", 1)], [provider("A", 1), provider("B", 1)])):
            self.assertEqual(compare(public, remote, [])["counts"]["ambiguous"], len(remote))

    def test_conflicting_identifier_and_legacy_name(self):
        rows = compare([page("A", 1), page("B", 2)], [provider("A", 2), provider("B", 3)], [])["rows"]
        self.assertEqual([r["status"] for r in rows], ["conflicting", "conflicting"])
        self.assertEqual(rows[0]["registry_hits"], [1])
        self.assertEqual(rows[0]["name_hits"], [0])

    def test_no_automatic_alias_or_title_binding(self):
        result = compare([page("ישן")], [provider("עדכני", aliases=["ישן"]), provider("אחר")], [])
        self.assertEqual(result["counts"]["candidate"], 1)
        self.assertEqual(result["counts"]["openlaw_only"], 1)
        self.assertEqual(result["rows"][0]["openlaw"]["aliases"], ["ישן"])


if __name__ == "__main__":
    report = Path("build/openlaw-sample.json")
    report.parent.mkdir(exist_ok=True)
    report.write_text(json.dumps(fixture(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
