"""Offline regressions for the Supreme Court pilot. No DuckDB or archive needed."""

import importlib.util
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).parent / "spikes" / "supreme-court" / "probe.py"
spec = importlib.util.spec_from_file_location("supreme_court_probe", SCRIPT)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class SupremeCourtProbeTests(unittest.TestCase):
    def test_unicode_offsets_and_scope(self):
        phrase = "סעיף 1(א) לחוק־יסוד: הלאום"
        body = f"📄 פתיח {phrase}. סעיף 99 לחוק הלאום. סעיף 1 לחוק הלאומי."
        [hit] = probe.find_hits(body, {"1": "א"})
        start = body.index(phrase)
        self.assertEqual((hit["start"], hit["end"]), (start, start + len(phrase)))
        self.assertEqual(hit["match"], phrase)
        self.assertEqual(hit["subsection"], "(א)")
        self.assertEqual(hit["status"], "needs_review")

    def test_57_hits_in_wrong_sections(self):
        # The old check accepted any 57 mentions including sections 1, 4 and 7.
        body = " ".join(f"סעיף {n} לחוק הלאום" for n in [1] * 55 + [4, 7])
        hits = probe.find_hits(body, {"1": "א", "4": "ד", "7": "ז"})
        self.assertEqual(len(hits), 57)
        with self.assertRaisesRegex(ValueError, "section counts"):
            probe.check_mentions(body, hits)

    def test_correct_counts_do_not_excuse_shifted_spans(self):
        counts = Counter({"1": 18, "3": 1, "4": 18, "6": 4, "7": 14, "10": 1, "11": 1})
        body = " ".join(f"סעיף {n} לחוק הלאום" for n in counts.elements())
        sections = {n: n for n in counts}
        hits = probe.find_hits(body, sections)
        spans = [[h["section"], None, h["start"], h["end"]] for h in hits]
        with patch.object(probe, "SPAN_SHA256", probe.fingerprint(spans)):
            self.assertEqual(probe.check_mentions(body, hits), counts)
            shifted = " " + body
            with self.assertRaisesRegex(ValueError, "locations"):
                probe.check_mentions(shifted, probe.find_hits(shifted, sections))
            with self.assertRaisesRegex(ValueError, "original span"):
                probe.check_mentions("?" + body[1:], hits)

    def test_archive_size_and_lead_docket_split(self):
        types = [{"Type": "החלטה", "records": 24}, {"Type": "פסק-דין", "records": 1}]
        probe.check_archive(probe.EXPECTED_STATS, types)
        with self.assertRaisesRegex(ValueError, "archive counts"):
            probe.check_archive(dict(probe.EXPECTED_STATS, records=39), types)
        with self.assertRaisesRegex(ValueError, "lead docket"):
            probe.check_archive(probe.EXPECTED_STATS, [{"Type": "פסק-דין", "records": 25}])

    def test_15_unrelated_dockets(self):
        with self.assertRaisesRegex(ValueError, "Linked dockets"):
            probe.check_dockets([{"CaseDesc": str(i)} for i in range(15)])


if __name__ == "__main__":
    unittest.main()
