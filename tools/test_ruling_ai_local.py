"""Optional offline end-to-end checks. All rulings below are fictional test text."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from intake import layers, local_ai, ruling_ai
from intake.validation import lean
import contribute


@unittest.skipUnless(os.getenv("RULING_TEST_LOCAL") == "1", "Requires local MLX weights")
class RulingRoundTrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = SimpleNamespace(queue=contribute.inventory())

    def test_same_model_different_drafts(self):
        self.assertTrue(local_ai.available())
        lease = "אם המשכיר התעלם מדרישה כתובה של השוכר, השוכר רשאי לתקן את הפגם בעצמו."
        for key, passage, expected in (
            ("R2974734L50", "פיצויים בשל ניהול משא ומתן בחוסר תום לב ייפסקו רק אם הצד הנפגע הסתמך באופן סביר על המצג.", "require"),
            ("R2971156L66", "מגבלת שלושים הימים לא תחול אם הבקשה הוגשה בעילום שם.", "exclude"),
            ("R3085755L48", lease, "separate"),
            ("R3099043L44", "האיסור על הטעיה לא יחול אם הצרכן ידע על הטעות או אם העוסק תיקן אותה לפני העסקה.", "exclude"),
            ("R2974734L50", lease, None),
            ("R2974734L50", "האם מספיקה הסתמכות סבירה כדי לקבל פיצויים?", None),
        ):
            with self.subTest(key=key, expected=expected):
                info, draft = layers.read(self.service, key)
                record = dict(info, passage=passage, opinion="", position="infer")
                record["interpretation"] = ruling_ai.infer(info, draft, record)
                if not expected:
                    with self.assertRaises(ruling_ai.Clarify):
                        layers.candidate(self.service, record)
                    continue
                program, model = layers.candidate(self.service, record)
                self.assertEqual(model["plan"]["effect"], expected)
                self.assertEqual(lean(program), [])
                self.assertEqual(len(model["cases"]), 10 if key == "R3099043L44" else 6)
                self.assertNotIn(passage, program)
                out = Path("build/ruling-ai")
                out.mkdir(exist_ok=True, parents=True)
                (out / (key + ".lean")).write_text(program, encoding="utf-8")
