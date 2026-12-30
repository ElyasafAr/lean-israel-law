"""Exercise the ten-step review without the private discovery database."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import contribute
from intake import opinions, receipts, series
from intake.service import Error, Preview, Service


class TestSeries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.service = Service(Path(cls.folder.name) / "local.sqlite", Preview(),
                              queue=contribute.inventory())
        cls.staff, _ = opinions.invite(cls.service)
        cls.items = json.loads(series.DATA.read_text())
        cls.index = {(i["case"], i["date"]): str(n) for n, i in enumerate(cls.items)}
        cls.service.discovery_index = Path(cls.folder.name) / "archive"
        with patch.object(series, "sources", return_value=cls.index):
            cls.service.series = series.prepare(cls.service)

    def setUp(self):
        self.owner, _ = self.service.invite()
        self.data = dict(digest=self.service.series["digest"], case="580/10",
                         answer="revise", note="טענת השתק", version=0)
        patcher = patch.object(series, "sources", return_value=self.index.copy())
        self.sources = patcher.start()
        self.addCleanup(patcher.stop)

    def test_upgrade_moves_only_reviews_with_matching_sources(self):
        inputs = [self.service.series["source"], self.items, list(self.index.values()),
                  opinions.SOURCE, opinions.DRAFT]
        old = receipts.legacy("series", inputs)
        with self.service.transaction() as db:
            for digest, note in ((old, "original"), ("different", "obsolete")):
                db.execute("INSERT INTO series_reviews VALUES(?,?,?,?,?,?,?)",
                           (self.owner, digest, "580/10", "revise", note, 2, 100))
        upgraded = series.prepare(self.service)
        self.assertEqual(upgraded["digest"], self.data["digest"])
        reviews = series.route(self.service, self.owner)["reviews"]
        self.assertEqual([(r["note"], r["version"]) for r in reviews], [("original", 2)])

    def test_checked_changes(self):
        result = series.route(self.service, self.owner)
        self.assertEqual(result["checks"], 143)
        self.assertEqual(len(result["items"]), 10)
        changed = []
        for item in result["items"]:
            examples = item["examples"]
            self.assertTrue(examples)
            if any(e["before"] != e["after"] for e in examples):
                changed.append(item["case"])
            for e in examples:
                self.assertEqual(e["before"]["priority"], e["after"]["priority"])
                if item["step"] == "estoppel":
                    self.assertEqual(e["before"]["bar"], e["after"]["bar"])
        self.assertEqual(changed, ["3180/05", "1117/06", "580/10"])

    def test_privacy_and_version(self):
        save = lambda **changes: series.route(self.service, self.owner, {**self.data, **changes})
        with self.assertRaises(Error):
            save(note="  ")
        with self.assertRaises(Error):
            save(digest="different")
        reviews = save()["reviews"]
        self.assertEqual(reviews[0]["note"], self.data["note"])
        with self.assertRaises(Error):
            save()
        peer, _ = self.service.invite()
        self.assertEqual(series.route(self.service, peer)["reviews"], [])
        with self.assertRaises(Error):
            series.route(self.service, peer, staff=True)
        self.assertIn(reviews[0], series.route(self.service, self.staff, staff=True)["reviews"])
        with self.assertRaises(Error):
            series.route(self.service, self.staff, self.data, staff=True)
        save(answer="agree", version=1, note="")
        self.assertEqual(save(answer="withdraw", version=2)["reviews"], [])
        with self.service.transaction() as db:
            for name in ("opinions", "jobs", "series_reviews"):
                self.assertEqual(db.execute("SELECT COUNT(*) FROM "+name).fetchone()[0], 0)

    def test_changed_or_missing_source(self):
        self.sources.return_value[("580/10", "2013-07-25")] = "updated"
        with self.assertRaises(Error):
            series.route(self.service, self.owner, self.data)
        with self.assertRaises(Error):
            series.build(self.service, self.items, {})

    def test_chronology(self):
        with self.assertRaises(Error):
            series.build(self.service, list(reversed(self.items)), self.index)
