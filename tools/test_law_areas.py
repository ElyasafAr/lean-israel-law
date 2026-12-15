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
