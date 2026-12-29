"""Check dated records independently of optional local solver dependencies."""
from collections import Counter
from datetime import date
import json
import re
import unittest
from zipfile import ZipFile

from validation import ROOT


class RecordEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT/"site-src/consequences-evidence.zip") as z:
            cls.gaps = json.loads(z.read("gap-review.json"))
            cls.report = json.loads(z.read("record-review.json"))
            cls.cases = cls.report["cases"]
            cls.body = z.read("RecordReview.lean").decode().split("namespace RecordReview\n", 1)[1]
            cls.notes = {}
            for topic in ("rail", "lift", "events"):
                name = f"record-{topic}.json"
                raw = (ROOT/"contributions/consequences"/name).read_bytes()
                if raw != z.read(name):
                    raise AssertionError("Stale court record "+name)
                cls.notes[topic] = json.loads(raw)

    def test_reconciliation(self):
        self.assertEqual(self.report,self.gaps["record"])
        self.assertEqual(self.report["digest"],self.gaps["digest"])
        earlier = self.gaps["practice"]["cases"]
        self.assertEqual(set(self.cases),{k for k,v in earlier.items() if v["decision"] == "open"})
        latest = {**self.gaps["followup"]["cases"], **earlier, **self.cases}
        counts = Counter(latest.get(r["proof"],r)["decision"] for r in self.gaps["rows"])
        self.assertEqual(self.report["counts"],counts)
        self.assertEqual((sum(counts.values()),counts["resolved"],counts["open"]), (146,1,2))

    def test_records(self):
        for record in self.cases.values():
            topic, comparison = record["topic"],record["comparison"]
            self.assertEqual(self.notes[topic],
                             {k:v for k,v in record.items() if k not in ("topic","checks","comparison")})
            self.assertEqual(self.notes["events"][topic],
                             {k:v for k,v in comparison.items() if k not in ("offsets","checks")})
            dates = [date.fromisoformat(row[0]) for row in comparison["events"]]
            self.assertEqual(dates, sorted(dates))
            self.assertEqual(comparison["offsets"],[(d-dates[0]).days for d in dates])
            if topic=="rail":
                appeal = [date.fromisoformat(row[0]) for row in comparison["appeal36"]]
                self.assertEqual([(d-appeal[0]).days for d in appeal],[0,46,62,180,187])
                other = date.fromisoformat(comparison["alternateHearing"])
                self.assertEqual((other-dates[1]).days,1)
            sources = record["sources"]+comparison["sources"]
            self.assertIn("case",{s["kind"] for s in sources})
            for s in sources:
                self.assertRegex(s["url"],r"^https?://[^\s]+$")
                self.assertTrue(s["title"] and s["note"])

    def test_proof_index(self):
        names = re.findall(r"(?m)^theorem (\w+)",self.body)
        refs = [n for c in self.cases.values() for n in c["checks"]+c["comparison"]["checks"]]
        self.assertEqual(len(set(names)),self.report["theorems"])
        self.assertCountEqual(names, refs)
        self.assertLessEqual({"libraryOrderNotice","courtRecordMissingDate","existingDeviceRanks",
                              "railRecord36Pending","railRecordFinality"},set(names))
        self.assertNotRegex(self.body,r"\b(sorry|axiom|admit|native_decide)\b")
