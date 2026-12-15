"""Opt-in decoder experiments and per-link observations."""
from collections import Counter
import unittest

from parse import parse_page
from refs import decode


class TraceDecoder(unittest.TestCase):
    def run_sample(self, text, extra=(), *, experimental=True):
        pages = [parse_page(1, "מקור:חוק דוגמה", text)]
        pages.extend(parse_page(i, "מקור:" + name, body) for i, (name, body) in enumerate(extra, 2))
        self.seen = []
        result, stats = decode(pages, {}, experimental=experimental,
                               observe=lambda *event: self.seen.append(event))
        self.assertEqual([(k, n) for k, n, _, _ in self.seen],
                         [(k, n) for k, page in enumerate(pages) for n in range(len(page["links"]))])
        self.assertEqual(Counter(row["cls"] for _, _, row, _ in self.seen),
                         {k: n for k, n in stats.items() if n and not k.startswith("ext:")})
        for k, rec in enumerate(result["refs"]):
            for key in ("internal", "ambiguous", "cross", "external"):
                self.assertEqual(rec[key], [r for i, _, _, rows in self.seen if i == k for r in rows[key]])
        return result["refs"][0]

    def test_legacy_trace_visits_every_anchor_without_borrowing_emissions(self):
        # Three marked links plus a skipped URL and an unsupported form.
        rec = self.run_sample("@ 2. A\n@ 8. B\n= תוספת =\n[[תקנות 2 עד 8]]\n"
                              "[[https://example.org|source]] [[טופס א]]\n"
                              "@ 2. C\n@ 8. D\n[[סעיף 2]] [[סעיף 2]]", experimental=False)
        self.assertEqual([d["cls"] for _, _, d, _ in self.seen],
                         ["ambiguous", "skip", "struct", "ambiguous", "ambiguous"])
        self.assertEqual([len(e["ambiguous"]) for _, _, _, e in self.seen], [2, 0, 0, 1, 1])
        self.assertEqual(len(rec["ambiguous"]), 4)
        self.seen[0][3]["ambiguous"][0]["candidates"].clear()
        self.assertEqual(rec["ambiguous"][0]["candidates"], ["body", "sch1"])

    def test_range_and_reversed_heading_order(self):
        text = ("@ 7. Body\n[[סעיף 7]]\n[[סעיף 7 לתוספת הראשונה]]\n"
                "[[סעיפים 7 עד 9 לתוספת השנייה]]\n= תוספת שניה =\n@ 7. S\n@ 9. S2\n"
                "= תוספת ראשונה =\n@ 7. F\n[[סעיף 7]]\n[[סעיף 7 לחוק זה]]")
        self.assertEqual(self.run_sample(text, experimental=False)["struct"], 1)
        rec = self.run_sample(text)
        self.assertEqual([(r["target_ctx"], r["label"]) for r in rec["internal"]],
                         [("body", "7"), ("sch2", "7"), ("sch1", "7"), ("sch1", "9"), ("body", "7")])
        self.assertEqual(rec["ambiguous"][0]["candidates"], ["body", "sch2"])
        self.assertEqual(len(self.seen[2][3]["internal"]), 2)

    def test_cross_schedule_list_and_missing_endpoint_stay_in_named_target(self):
        rec = self.run_sample("@ 9. Local\n[[סעיפים 2 עד 8 לתוספת הראשונה לחוק אחר]], [[9]]",
                              [("חוק אחר", "@ 8. Body\n= תוספת שניה =\n@ 2. S\n= תוספת ראשונה =\n@ 2. F")])
        self.assertEqual([(r["to"], r["target_ctx"], r["label"]) for r in rec["cross"]],
                         [(1, "sch2", "2"), (1, "sch2", "8"), (1, "sch2", "9")])
        self.assertEqual(len(rec["external"]), 1)
        self.assertEqual([len(e["cross"]) for _, _, _, e in self.seen], [2, 1])

    def test_unsupported_form_ambiguous_headings_and_inconsistent_anchors(self):
        rec = self.run_sample("@ 7. B\n[[סעיף 7 לטופס א שבתוספת הראשונה]]\n"
                              "[[סעיפים 7 עד 8 לתוספת הראשונה]]\n[[#8|סעיף 7 לתוספת השנייה]]\n"
                              "= תוספת ראשונה =\n== טופס א ==\n@ 7. A\n"
                              "= תוספת ראשונה =\n@ 7. B\n= תוספת שניה =\n@ 8. C")
        self.assertEqual(rec["struct"], 3)
        self.assertFalse(rec["internal"])

    def test_unresolved_external_number_never_supplies_a_local_list_item(self):
        for citation in ("#7|סעיף 7 לחוק חסר", "סעיף 7 לחוק", "סעיף 7 לתוספת הראשונה לחוק חסר",
                         "סעיף 7 לטופס א שבתוספת הראשונה לחוק חסר"):
            rec = self.run_sample(f"@ 7. B\n@ 8. C\n[[{citation}]], [[8]]\n= תוספת ראשונה =\n@ 8. S")
            self.assertFalse(rec["internal"])
            self.assertFalse(rec["cross"])
            self.assertEqual(len(self.seen), 2)

    def test_only_prior_unique_definitions_support_maqaf_qualifier(self):
        defined = "[[=חוק היסוד|סעיף 6(ג) לחוק-יסוד: הממשלה]]\n"
        refs = "[[+|בסעיף 22(א) או (ב)]] או [[בסעיף 26 לחוק־היסוד]]\n[[סעיף 40(א1) לחוק־היסוד]]"
        other = [("חוק-יסוד: הממשלה", "@ 6. A\n@ 22. B\n@ 26. C\n@ 40. D")]
        legacy = self.run_sample(defined + refs, other, experimental=False)
        self.assertEqual([r["label"] for r in legacy["internal"]], ["26", "40"])
        observed = self.run_sample(defined + refs, other)
        self.assertEqual([r["label"] for r in observed["cross"]], ["6", "22", "26", "40"])
        self.assertEqual(observed["cross"][-1]["sub"], "(א1)")
        self.assertEqual(observed["cross"][-1]["heur"], "defined-basic-law")
        for text in (refs + "\n" + defined, defined + "[[=חוק היסוד|חוק אחר]]\n" + refs):
            rec = self.run_sample(text, other)
            self.assertFalse(rec["internal"])
            self.assertFalse([r for r in rec["cross"] if r["label"] in ("22", "26", "40")])

    def test_railways_qualifier_preserves_both_labels(self):
        for label in ("64", "46"):
            rec = self.run_sample("= תוספת =\n@ 9. [[+|בסעיפים 1]] [[ו-" + label +
                                  " לפקודת מסילות הברזל]]",
                                  [("פקודת מסילות הברזל", "@ 1. First\n@ 46. Second")])
            self.assertEqual([r["label"] for r in rec["cross"]], ["1", label])
            self.assertTrue(all(r["target_ctx"] == "body" for r in rec["cross"]))
