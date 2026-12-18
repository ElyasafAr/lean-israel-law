import json
import unittest

import law_areas


class LawAreas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.laws = json.loads((law_areas.ROOT / "docs/data/laws.json").read_text(encoding="utf-8"))
        cls.data = law_areas.build(cls.laws)
        cls.position = {row[0]: i for i, row in enumerate(cls.laws)}

    def areas(self, title):
        return {self.data["areas"][a][0] for a in self.data["laws"][self.position[title]]}

    def enabling(self, title):
        law = self.data["via"].get(self.position[title])
        return None if law is None else self.laws[law][0]

    def test_published_file(self):
        published = json.loads((law_areas.ROOT / "docs/data/areas.json").read_text(encoding="utf-8"))
        self.assertEqual(published, json.loads(json.dumps(self.data)))

    def test_knesset_tags(self):
        self.assertEqual(self.areas("חוק הגנת השכר"), {"תעסוקה"})
        self.assertNotIn("תעסוקה", self.areas("חוק השכירות והשאילה"))
        self.assertIsNone(self.enabling("חוק הגנת השכר"))

    def test_enabling_laws(self):
        for title, law in {
            "תקנות שעות עבודה בשמירה": "חוק שעות עבודה ומנוחה",  # cited, not named
            "תקנות בריאות הציבור (מזון) (תוספי מזון)": "חוק הגנה על בריאות הציבור (מזון)",
            "תקנות מסחר ברכב משומש": "חוק המסחר ברכב משומש",  # cited after another law
            "תקנות סדר הדין הפלילי (סמכויות אכיפה – חיפוש בגוף ונטילת אמצעי זיהוי) "
            "(הסכמה לעריכת חיפוש בגוף אדם שאינו חשוד ולהשוואה של נתוני זיהוי)":
                "חוק סדר הדין הפלילי (סמכויות אכיפה – חיפוש בגוף ונטילת אמצעי זיהוי)",
            "תקנות שירות המדינה (גימלאות) (המשך העסקתו של עובד מעבר לגיל 67)":
                "חוק שירות המדינה (גמלאות)",  # other spelling and year
        }.items():
            self.assertEqual(self.enabling(title), law, title)

    def test_authority_clause_wins_over_editorial_reference(self):
        # Page 1700749, revision 2931635. The Basic Law appears in a note on line 9.
        title = next(t for t in self.position if "הפסקת חברות בכנסת לפי הוראות סעיף 42ג" in t)
        self.assertEqual(self.enabling(title), "חוק גמלאות לנושאי-משרה ברשויות השלטון")
        self.assertEqual(self.areas(title), {"פנסיה, ביטוח ושוק ההון", "שירות הציבור"})
        self.assertEqual(self.data["method"][self.position[title]], "authority_clause")

    def test_title_only_is_an_inference(self):
        # Page 469572, revision 3018457. No law is cited in the opening text.
        title = "צו הטיס (הגבלות על הטיסה ואכרזת אזור אסור) (אזור הגדה המערבית)"
        self.assertEqual(self.enabling(title), "חוק הטיס")
        self.assertEqual(self.data["method"][self.position[title]], "title")
        self.assertEqual(set(self.data["method"]), set(self.data["via"]))

    def test_only_one_visible_law_in_a_grant_can_break_a_tie(self):
        titles = {1: "חוק בתי המשפט", 2: "חוק הדוגמה"}
        grant = '<מבוא> בתוקף סמכותי לפי [[=החוק|לחוק בתי המשפט [נוסח משולב], התשמ"ד-1984]]'
        for suffix in ("\n----\n(([[חוק הדוגמה]]))", " (([[חוק הדוגמה]]))",
                       " ובאישור ועדה לפי [[חוק הדוגמה]]"):
            self.assertEqual(law_areas.clause_match(grant + suffix, titles), 1)
        self.assertIsNone(law_areas.clause_match(grant + " ולפי [[חוק הדוגמה]]", titles))
        self.assertIsNone(law_areas.clause_match(grant + "\nולפי [[חוק אחר]]", titles))
        self.assertIsNone(law_areas.clause_match("(([[חוק הדוגמה]]))", titles))
        self.assertEqual(self.data["method"][self.position["תקנות בתי המשפט (גישור)"]], "ambiguous")

    def test_stale_clause_evidence_is_rejected(self):
        revisions = json.loads((law_areas.ROOT / "docs/data/search/manifest.json").read_text(encoding="utf-8"))["revisions"]
        revisions[revisions.index(2931635)] += 1
        with self.assertRaisesRegex(ValueError, "Stale area"):
            law_areas.build(self.laws, revisions=revisions)

    def test_general_powers_are_not_subjects(self):
        # These preambles cite only Basic Law: The Government or the 1948 transition laws.
        for title in ("צו סימני המסחר (איסלנד)", "תקנות סימני המסחר"):
            self.assertIsNone(self.enabling(title))
            self.assertEqual(self.areas(title), set())

    def test_statute_kinds_are_not_inherited(self):
        for i in self.data["via"]:
            names = {self.data["areas"][a][0] for a in self.data["laws"][i]}
            self.assertFalse(names & law_areas.NOT_INHERITED)

    def test_refresh_stops_at_a_new_area(self):
        rows = [{"IsraelLawID": 1, "ClassificiationID": 99, "ClassificiationDesc": "חדש"}]
        with self.assertRaises(ValueError):
            law_areas.refresh([], rows, {"areas": {}})


if __name__ == "__main__":
    unittest.main()
