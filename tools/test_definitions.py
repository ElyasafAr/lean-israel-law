"""Definitions as they appear in the statutes kept under contributions/sources/."""
import json
from pathlib import Path
import tempfile
import unittest

import definitions as D
from parse import parse_page

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/data"


def corpus():
    """Real texts of 22 laws. The other catalog titles can still be cited."""
    laws = json.loads((DATA / "laws.json").read_text(encoding="utf-8"))
    revisions = json.loads((DATA / "search/manifest.json").read_text(encoding="utf-8"))["revisions"]
    texts = {}
    insts = [dict(pageid=k, page="מקור:" + r[0], title=r[1], knesset_id=None, former=[],
                  headings=[], sections=[], links=[]) for k, r in enumerate(laws)]
    for path in (ROOT / "contributions/sources").glob("*.txt"):
        k = revisions.index(int(path.stem))
        texts[k] = path.read_text(encoding="utf-8")
        insts[k] = parse_page(k, "מקור:" + laws[k][0], texts[k])
    pairs = json.loads((DATA / "search/spelling.json").read_text(encoding="utf-8"))["pairs"]
    return laws, insts, texts, pairs


class RealStatutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.laws, cls.insts, cls.texts, pairs = corpus()
        cls.found, cls.skipped = D.collect(cls.insts, cls.texts, {}, pairs)

    def get(self, law, term, section=None):
        hits = [d for d in self.found if self.laws[d["law"]][0] == law and term in d["terms"]
                and (section is None or d["section"] == section)]
        self.assertEqual(len(hits), 1, (law, term, len(hits)))
        return hits[0]

    def test_a_reference_with_target_law_and_section(self):
        d = self.get("חוק שכר מינימום", "מעסיק בפועל")
        self.assertEqual(d["terms"], ["מעסיק בפועל", "קבלן כוח אדם"])
        self.assertEqual(d["role"], "whole")
        ref, = d["refs"]
        self.assertEqual((ref["status"], ref["labels"]), ("resolved", ["1"]))
        self.assertEqual(self.laws[ref["to"]][0], "חוק העסקת עובדים על ידי קבלני כוח אדם")

    def test_b_same_text_in_another_law(self):
        first = self.get("חוק הגנת השכר", "מדד")
        second = self.get("חוק שוויון ההזדמנויות בעבודה", "מדד")
        self.assertEqual(first["keys"][0], second["keys"][0])
        self.assertIsNone(first["role"])

    def test_b_comma_is_reported_as_punctuation_only(self):
        sick = self.get("חוק דמי מחלה", "עובד במשכורת")
        severance = self.get("חוק פיצויי פיטורים", "עובד במשכורת")
        self.assertNotEqual(sick["keys"][0], severance["keys"][0])
        self.assertEqual(sick["keys"][1], severance["keys"][1])

    def test_c_one_changed_word_is_a_different_text(self):
        youth = self.get("חוק עבודת הנוער", "מזמין שירות")
        enforcement = self.get("חוק להגברת האכיפה של דיני העבודה", "מזמין שירות")
        for level in range(3):
            self.assertNotEqual(youth["keys"][level], enforcement["keys"][level])

    def test_combination_reference_whose_target_matches_a_third_law(self):
        notice = self.get("חוק הודעה מוקדמת לפיטורים ולהתפטרות", "עובד במשכורת")
        self.assertEqual(notice["role"], "whole")
        targets = [self.found[j] for j in notice["refs"][0]["target"] if "עובד במשכורת" in self.found[j]["terms"]]
        self.assertEqual([(self.laws[t["law"]][0], t["section"]) for t in targets], [("חוק פיצויי פיטורים", "12")])
        self.assertEqual(targets[0]["keys"][1], self.get("חוק דמי מחלה", "עובד במשכורת")["keys"][1])

    def test_combination_reference_with_additions(self):
        d = self.get("חוק דמי מחלה", "הסכם קיבוצי")
        self.assertEqual(d["role"], "plus")
        self.assertIn("לרבות צו הרחבה", d["text"])
        self.assertEqual(self.laws[d["refs"][0]["to"]][0], "חוק הסכמים קיבוציים")
        self.assertEqual(self.get("חוק הזכות לעבודה בישיבה ובתנאים הולמים", "הסכם קיבוצי")["role"], "whole")

    def test_text_names_a_repealed_ordinance_but_links_to_its_successor(self):
        ref, = self.get("חוק שעות עבודה ומנוחה", "מפקח עבודה")["refs"]
        self.assertIn("פקודת מחלקת העבודה", ref["editor"])
        self.assertEqual(self.laws[ref["to"]][0], "חוק ארגון הפיקוח על העבודה")

    def test_unlinked_reference_is_not_guessed(self):
        ref, = self.get("חוק הזכות לעבודה בישיבה ובתנאים הולמים", "מעסיק בפועל", "5א")["refs"]
        self.assertEqual((ref["status"], ref["to"]), ("unlinked", None))

    def test_text_that_depends_on_its_own_law_is_marked(self):
        self.assertTrue(self.get("חוק שעות עבודה ומנוחה", "שעות עבודה")["own"])
        self.assertTrue(self.get("חוק הזכות לעבודה בישיבה ובתנאים הולמים", "המדד הבסיסי")["own"])
        self.assertFalse(self.get("חוק הגנת השכר", "מדד")["own"])

    def test_scope_and_repeal_are_kept(self):
        self.assertEqual(self.get("חוק עבודת הנוער", "ילד", "33ד")["scope"], "בסעיף זה")
        self.assertTrue(self.get("חוק שכר מינימום", "היום הקובע")["deleted"])

    def test_one_law_can_contradict_itself_between_sections(self):
        pair = [self.get("חוק עבודת הנוער", "ילד", "1"), self.get("חוק עבודת הנוער", "ילד", "33ד")]
        (kind, members), = D.contradictions(pair)
        self.assertEqual((kind, members), ("age-under", [[0, 16], [1, 15]]))

    def test_older_forms_without_a_dash(self):
        page = "@ 1. הגדרות\n:- \"מנהל המחוז\" כהגדרתם ב[[תקנות חינוך ממלכתי]];\n" \
               ":- \"עובד\" מובנו אדם כל-שהוא, שהתקשר בחוזה - לרבות שוליה;\n" \
               ":- \"מנה\", לענין סעיף זה - כמות;\n"
        manager, worker, portion = D.extract(page)
        starts = [d["parts"][0][2][d["parts"][0][1]:] for d in (manager, worker, portion)]
        self.assertTrue(starts[0].startswith("כהגדרתם"))
        self.assertIn("מובנו אדם", starts[1])
        self.assertEqual([d["qualifier"] for d in (manager, worker, portion)], ["", "", "לענין סעיף זה"])

    def test_different_wording_alone_is_not_a_contradiction(self):
        pair = [self.get("חוק דמי מחלה", "עובד בשכר"), self.get("חוק חופשה שנתית", "עובד בשכר")]
        self.assertEqual(D.contradictions(pair), [])


class Rules(unittest.TestCase):
    words = D.Words()

    def facts(self, text):
        return dict(facts=D.facts(text, [], self.words), deleted=False)

    def test_gender_and_number_follow_the_interpretation_law(self):
        self.assertEqual(D.term_key("עובדות"), D.term_key("עובד"))
        self.assertEqual(D.term_key("המבקשת"), D.term_key("המבקש"))
        self.assertEqual(self.words.form_key("כהגדרתה בחוק העיקרי"), self.words.form_key("כהגדרתם בחוק העיקרי"))
        self.assertEqual(self.words.form_key("מי שהוא עובד"), self.words.form_key("מי שהיא עובדת").replace("שהיא", "שהוא"))

    def test_distinct_legal_terms_never_merge(self):
        for a, b in (("שכר", "שכיר"), ("שכר", "שוכר"), ("שכיר", "שוכר"), ("מעסיק", "מעביד"), ("חבר", "חברה"),
                     ("חברה", "תאגיד"), ("שכר", "שכר עבודה"), ("אלמן", "אלמנה"), ("נכה", "נכות")):
            self.assertNotEqual(D.term_key(a), D.term_key(b), (a, b))
            self.assertNotEqual(self.words.form_key(a), self.words.form_key(b), (a, b))

    def test_include_against_exclude(self):
        pair = [self.facts("לרבות עובד עצמאי;"), self.facts("מבוטח, למעט עובד עצמאי ולמעט חייל;")]
        (kind, members), = D.contradictions(pair)
        self.assertEqual((kind, members), ("scope", [[0, "לרבות עובד עצמאי"], [1, "למעט עובד עצמאי"]]))

    def test_years_and_section_numbers_are_not_conflicting_values(self):
        self.assertEqual(D.contradictions([self.facts("המדד שפורסם בחודש יולי 2009"),
                                           self.facts("המדד שפורסם בחודש יולי 2011")]), [])
        cited = [dict(facts=D.facts(f"כל מי שחל עליו {s} לחוק זה", [s], self.words), deleted=False)
                 for s in ("סעיף 5", "סעיף 9")]
        self.assertEqual(D.contradictions(cited), [])

    def test_one_time_written_two_ways_is_not_a_contradiction(self):
        # עבודת לילה in two real instruments.
        text = "עבודה ששתי שעות ממנה, לפחות, הן בתחום השעות שבין {} ובין {};"
        short, full, later = (self.facts(text.format(*t)) for t in (("22", "06.00"), ("22:00", "06:00"), ("23:00", "06:00")))
        self.assertEqual(D.contradictions([short, full]), [])
        (kind, members), = D.contradictions([short, full, later])
        self.assertEqual(kind, "value")
        # Printed forms stay as printed. The third item lets a client see that the first two agree.
        self.assertEqual([m[1] for m in members], ["22 · 06.00", "22:00 · 06:00", "23:00 · 06:00"])
        self.assertEqual(members[0][2], members[1][2])
        self.assertNotEqual(members[1][2], members[2][2])

    def test_identifiers_of_cited_sources_are_not_quantities(self):
        for a, b in (("כהגדרתם בתקנת פ.א.ר 117.3;", "כהגדרתם בתקנת פ.א.ר 121.467;"),
                     ('כהגדרתם בת"י 1918 חלק 6;', 'כהגדרתם בת"י 1918 חלק 1;'),
                     ('מוצר שעומד בכל דרישות ת"י 900 לפי העניין', 'מוצר שעומד בכל דרישות ת"י 1220 לפי העניין')):
            self.assertEqual(D.contradictions([self.facts(a), self.facts(b)]), [], a)

    def test_a_changed_threshold_is_still_a_contradiction(self):
        text = "יצרן שמכסתו הקובעת אינה עולה על {} ליטרים;"
        (kind, members), = D.contradictions([self.facts(text.format(n)) for n in ("700,000", "300,000")])
        self.assertEqual((kind, members), ("value", [[0, "700,000"], [1, "300,000"]]))
        self.assertEqual(D.contradictions([self.facts(text.format(n)) for n in ("700,000", "700000")]), [])
        # A quantity that follows a citation, after a new clause, still counts.
        text = "כהגדרתו בתקנות ההתחשבנות, ולעניין בית חולים בפריפריה - מכפלת מספר המיטות ב-{};"
        self.assertEqual(len(D.contradictions([self.facts(text.format(n)) for n in ("1.3", "1.15")])), 1)

    def test_contradictions_come_in_a_fixed_order(self):
        things = ["עובד זר", "חייל", "מתנדב", "קטין", "אסיר"]
        pair = [self.facts("; ".join("לרבות " + t for t in order)) for order in (things, things[::-1])]
        pair.append(self.facts("; ".join("למעט " + t for t in things)))
        keys = [members[0][1].removeprefix("לרבות ") for _, members in D.contradictions(pair)]
        self.assertEqual(len(keys), 5)
        self.assertEqual(keys, sorted(keys))

    def test_only_one_exact_place_confirms_a_target(self):
        found = [dict(section=s, ctx=c) for s, c in (("3", "body"), ("23", "body"), ("3", "sch1"), ("3", "body"))]

        def locate(hits, **changes):
            ref = dict(words="כהגדרתו בחוק", labels=[], ctx="body", status="resolved") | changes
            return D.locate(ref, hits, found)
        self.assertEqual(locate([0], labels=["3"]), ("section", [0], []))
        self.assertEqual(locate([0, 1], labels=["3", "23"]), ("section", [0, 1], []))
        self.assertEqual(locate([0, 1], labels=["7"]), ("elsewhere", [], [0, 1]))
        self.assertEqual(locate([2], labels=["3"]), ("elsewhere", [], [2]))
        self.assertEqual(locate([0, 3], labels=["3"]), ("section", [], [0, 3]))
        self.assertEqual(locate([0]), ("law", [0], []))
        self.assertEqual(locate([0, 1]), ("law", [], [0, 1]))
        self.assertEqual(locate([], labels=["3"]), ("none", [], []))
        for change in (dict(unit=True), dict(status="year"), dict(editor="פקודה אחרת"), dict(words="כהגדרתו בסעיף 6 לחוק")):
            self.assertEqual(locate([0], **change), ("law", [], [0]), change)

    def test_age_as_one_condition_is_not_the_meaning(self):
        text = "יחיד שהוא תושב ישראל, שמלאו לו 21 שנים ושהיתה לו הכנסת עבודה בשנת המס"
        self.assertNotIn("age", D.facts(text, [], self.words))

    def test_rank_comes_from_the_title(self):
        cases = {"חוק־יסוד: הכנסת": 1, "חוק שכר מינימום, התשמ\"ז-1987": 2, "פקודת הנזיקין [נוסח חדש]": 2,
                 "תקנות דמי מחלה, תשל\"ז-1976": 3, "צו הרחבה": 3, "נוהל הטיפול בבקשות": 4, "הנחיות היועץ המשפטי לממשלה": 4,
                 "הסכם בדבר גימלת ניידות": None, "הנחיות מבקר המדינה לפי חוק המפלגות": None,
                 "צו בדבר פרשנות (יהודה והשומרון) (מס' 130)": None}
        for title, rank in cases.items():
            self.assertEqual(D.TYPES[D.instrument_type(title)][0], rank, title)
        self.assertEqual(D.instrument_type("תקנות שעת חירום (דיוני מעצרים)"), "emergency")
        self.assertEqual(D.instrument_type("תקנות ההגנה על הצומח (מניעת הפקלת)"), "regulation")
        self.assertEqual(D.instrument_type("חוק א", "חוק א/תזכיר", {"חוק א"}), "variant")

    def test_commencement_date_or_publication_year(self):
        law = "חוק הפרשנות, התשמ\"א-1981"
        stated = ": תחילתו של חוק זה ביום ג' בתשרי התשמ\"ב (1 באוקטובר 1981)."
        self.assertEqual(D.commencement(stated, law), ["date", "1981-10-01"])
        self.assertEqual(D.commencement(": דבר", law), ["year", 1981])
        self.assertEqual(D.commencement(": תחילתו של חוק זה 30 ימים מיום פרסומו.", law)[:2], ["rule", 1981])
        self.assertEqual(D.commencement(": מי שעבד ערב תחילתו של חוק זה, זכאי ביום 1 במאי 1990", law), ["year", 1981])
        self.assertEqual(D.commencement("<פרסום> נתקבל ביום כ\"ה באדר א' התשמ\"ד (28 בפברואר 1984).", "חוק־יסוד: השפיטה"),
                         ["adopted", 1984])


class PublishedFiles(unittest.TestCase):
    def test_every_printed_term_leads_to_its_own_entry(self):
        missed = [(d["t"], key) for path in D.OUT.glob("[0-9a-f][0-9a-f].json")
                  for key, entry in json.loads(path.read_text(encoding="utf-8")).items()
                  for d in entry["d"] if D.term_key(d["t"]) != key or D.bucket(key) != path.stem]
        self.assertEqual(missed, [])

    def test_a_changed_file_is_reported_by_name(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for name, texts in {"00.json": "xx", "01.json": "xy", "02.json": "x"}.items():
                for folder, text in zip((a, b), texts):
                    (Path(folder) / name).write_text(text, encoding="utf-8")
            self.assertEqual(D.stale(Path(a), Path(b)), ["01.json", "02.json"])

    def test_files_match_the_catalog_and_detect_changes(self):
        laws = json.loads((DATA / "laws.json").read_text(encoding="utf-8"))
        revisions = json.loads((DATA / "search/manifest.json").read_text(encoding="utf-8"))["revisions"]
        manifest = D.validate(laws, revisions, D.OUT)
        self.assertEqual(manifest["instruments_read"], len(laws))
        with self.assertRaisesRegex(ValueError, "Rebuild"):
            D.validate(laws, revisions[1:], D.OUT)
        with tempfile.TemporaryDirectory() as dirname:
            copy = Path(dirname)
            for path in D.OUT.glob("*.json"):
                (copy / path.name).write_bytes(path.read_bytes())
            (copy / "00.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Stale definition file"):
                D.validate(laws, revisions, copy)


if __name__ == "__main__":
    unittest.main()
