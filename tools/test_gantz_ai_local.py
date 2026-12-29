"""Opt-in real-model regression checks with fictional Hebrew opinions only."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from intake import gantz_ai, opinions
from intake.validation import lean
import contribute


@unittest.skipUnless(os.getenv("GANTZ_TEST_LOCAL") == "1", "Requires the local MLX weights")
class HebrewRoundTrip(unittest.TestCase):
    def test_local_inference(self):
        self.assertTrue(gantz_ai.available())
        service = SimpleNamespace(queue=contribute.inventory())
        for text, expected in (
            ("לדעתי יש לבחון את שאלת האכיפה בנפרד מהעדיפות לפי סעיף 9. "
             "תפיסת חזקה על ידי הרוכש השני היא ראיה להסתמכות בלבד ואינה תנאי הכרחי לשלילת האכיפה.",
             "barSupported"),
            ("אין לשלול אכיפה לטובת הרוכש הראשון אלא אם הרוכש השני תפס חזקה בפועל.", "notEstablished"),
            ("אני מתלבט. האם תפיסת החזקה היא תנאי הכרחי?", None),
            ("אני סבור שמספיק שהראשון לא רשם הערת אזהרה.", None),
        ):
            with self.subTest(expected=expected):
                raw = gantz_ai.infer(text)
                if expected is None:
                    self.assertFalse(gantz_ai.extract(text, raw))
                    continue
                record = opinions.validate(dict(track="judgment", position="translate", opinion=text,
                                                target=opinions.QUESTION, pins=[], citation="", language="he"))
                record.update(interpretation=raw, extractor=gantz_ai.REVISION)
                program, model = gantz_ai.candidate(service, record)
                self.assertEqual(lean(program), [])
                cases = {c["id"]: c for c in model["cases"]}
                self.assertEqual(cases["possession"]["result"], expected)
                self.assertFalse(cases["possession"]["priority"])
                self.assertTrue(cases["registered"]["priority"])
                self.assertEqual(cases["uncertain"]["result"], "needsFinding")
                folder = Path("build/gantz-ai")
                folder.mkdir(exist_ok=True, parents=True)
                (folder / (expected + ".lean")).write_text(program, encoding="utf-8")
