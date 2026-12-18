import json
from pathlib import Path
import tempfile
import unittest

from hebrew_spelling import (SpellingIndex, aligned_pairs, attested_families, ending_forms,
                             parse_families, reviewed_spellings, shorter_forms)
from search_index import ROOT, bucket, build, occurrences, validate


class BodyIndex(unittest.TestCase):
    def test_words_and_provenance(self):
        source = """<שם> חוק לדוגמה
<מאגר 10>
<!-- הערה -->
@ 2א. הַצוואה
: [[מוסתר|צוואה]] בכתב-יד
= תוספת =
: מזונות
"""
        hits = list(occurrences(source))
        self.assertEqual(hits, [('הצוואה','2א'), ('צוואה','2א'), ('בכתב','2א'),
                                ('תוספת',''), ('מזונות','')])
        self.assertEqual(bucket('והצוואה'), bucket('צוואה'))

    def test_catalog_binding(self):
        with tempfile.TemporaryDirectory() as dirname:
            base = Path(dirname)
            out = base / 'search'
            (base / 'pages').mkdir()
            (base / 'manifest.json').write_text(json.dumps([
                dict(pageid=12, title='מקור:חוק הירושה', revid=99, timestamp='2026-12-01')
            ]))
            (base / 'pages/12.txt').write_text('@ 2. צוואה\n: צוואה', encoding='utf-8')
            (base / 'redirects.json').write_text('{}', encoding='utf-8')
            laws = [['חוק הירושה']]
            build(laws, out, base, base)
            validate(laws, out)
            path = out / (bucket('צוואה') + '.json')
            self.assertEqual(json.loads(path.read_text())['צוואה'], [0, 2, '2'])
            with self.assertRaises(ValueError):
                validate([['another law']], out)
            spelling = out / "spelling.json"
            saved = spelling.read_bytes()
            spelling.write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, "Stale Hebrew spelling"):
                validate(laws, out)
            spelling.write_bytes(saved)
            reviewed = out / 'families.json'
            saved = reviewed.read_bytes()
            reviewed.write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '--families'):
                validate(laws, out)
            reviewed.write_bytes(saved)
            path.write_text('{}')
            with self.assertRaises(ValueError):
                validate(laws, out)


class SpellingTests(unittest.TestCase):
    def test_redirects_must_target_the_catalog_and_preserve_the_rest_of_the_title(self):
        title = "תקנות הצלום (הדגמה)"
        redirects = {"תקנות הצילום (הדגמה)": title, "כללי הצילום (הדגמה)": title,
                     "תקנות הצילום (הדגמה) 2020": title, "דין הפיקוח": "דין הפקוח"}
        self.assertEqual(list(aligned_pairs(redirects, {title})), [("הצלום", "הצילום")])
        self.assertEqual(list(aligned_pairs(redirects, {title, *redirects})), [])
        self.assertNotIn("ועדת", shorter_forms("ועדות"))
        self.assertNotIn("בידו", shorter_forms("בידיו"))
        self.assertNotIn("שכר", shorter_forms("שכיר"))

    def test_independent_contexts_learn_a_new_pair_but_repetition_is_insufficient(self):
        index = SpellingIndex()
        for word in ("צלום", "צילום"):
            for _ in range(10):
                index.add(["מקור", word, "מסמך"])
        self.assertEqual(index.data(set(), {}, set())["pairs"], [])
        for word in ("צלום", "צילום"):
            for other in ("תמונה", "עמוד"):
                index.add(["מקור", word, other])
        self.assertEqual(index.data(set(), {}, set())["pairs"], [("צלום", "צילום")])

    def test_rare_word_is_protected_and_clitics_do_not_split_a_stem(self):
        index = SpellingIndex()
        index.add(["משקולות", "משקלות", "שקולות", "קלות", "קולות", "צואה"])
        data = index.data({"המשקולות"}, {"המשקלות": "המשקולות"}, {"צוואה"})
        self.assertIn("צואה", data["protected"].split())
        self.assertEqual(data["pairs"], [("משקלות", "משקולות")])

    def test_families_expand_stems_and_endings_but_keep_only_attested_forms(self):
        text = "# note\nגרס=גירס : ה/א ות\nנזיק : ים/ין # plural\n"
        self.assertEqual(parse_families(text), [{"גרסה", "גרסא", "גירסה", "גירסא"},
                                                {"גרסות", "גירסות"}, {"נזיקים", "נזיקין"}])
        self.assertEqual(attested_families({"גרסה", "גירסא", "גרסות", "נזיקין", "בנזיקים"}, text),
                         ([("גירסא", "גרסה"), ("נזיקים", "נזיקין")],
                          [["גירסה", "גירסא", "גרסה"], ["גירסות", "גרסות"],
                           ["גרסא", "גירסא", "גרסה"]]))
        for bad in ("גרסה", "גרס : ה", "gרס : ה/א", ": ה/א", "נסיון=ניסיון : ים", "=גרס : ה"):
            with self.assertRaises(ValueError):
                parse_families(bad)

    def test_inflected_stems_keep_the_ending_on_both_sides(self):
        families = parse_families("נסיונ=ניסיונ : *")
        for pair in ({"נסיון", "ניסיון"}, {"נסיונם", "ניסיונם"}, {"נסיונותיו", "ניסיונותיו"}):
            self.assertIn(pair, families)
        self.assertTrue(all(len(family) == 2 for family in families))
        reviewed = parse_families((ROOT / "tools/hebrew_families.txt").read_text(encoding="utf-8"))
        for a, b in [("תפקידו", "תפקידיו"), ("מבטח", "מבוטח"), ("שכר", "שכיר"), ("שכר", "שוכר"),
                     ("שעורה", "שיעורה"), ("למוד", "לימוד"), ("יזמות", "יוזמות"), ("תכנות", "תוכנות")]:
            self.assertFalse(any({a, b} <= family for family in reviewed), (a, b))

    def test_ending_changes_never_link_two_observed_words(self):
        self.assertEqual(set(ending_forms("משכנטה")), {"משכנתה", "משכנתא", "משכנטא"})
        self.assertEqual(list(ending_forms("פיטורין")), ["פיטורים"])
        self.assertEqual(list(ending_forms("מיטה")), [])
        data = reviewed_spellings({"הפרטה", "הפרתה"}, {"הפרטה"}, "")
        self.assertEqual(data, {"families": [], "aliases": [], "protected": "הפרתה"})
        linked = [set(family) for family in parse_families(
            (ROOT / "tools/hebrew_families.txt").read_text(encoding="utf-8"))]
        for a, b in [("הפרטה", "הפרתה"), ("מיטה", "מיתה"), ("שליטה", "שליטא"),
                     ("חומרה", "חומרא"), ("טובין", "טובים"), ("בנין", "בנים"),
                     ("יכנס", "ייכנס"), ("יכנסו", "ייכנסו"), ("פטורין", "פיטורין"),
                     ("פטורים", "פיטורים"), ("עצמאות", "עצמות"), ("פירוט", "פירות")]:
            self.assertFalse(any({a, b} <= family for family in linked), (a, b))

    def test_committed_families_match_the_reviewed_list_and_postings(self):
        site = ROOT / "docs/data"
        validate(json.loads((site / "laws.json").read_text(encoding="utf-8")), site / "search")
        learned = json.loads((site / "search/spelling.json").read_text(encoding="utf-8"))
        extra = json.loads((site / "search/families.json").read_text(encoding="utf-8"))
        pairs = {tuple(sorted(pair)) for pair in learned["pairs"]}
        self.assertTrue(pairs.isdisjoint(map(tuple, extra["families"])))
        self.assertIn(["פיטורים", "פיטורין"], extra["families"])
