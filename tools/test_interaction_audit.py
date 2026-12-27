from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

if find_spec("z3"):
    from interaction_cases import check_rows, verify
    from interaction_screen import read_all


@unittest.skipUnless(find_spec("z3"), "Optional z3-solver is not installed")
class AuditTests(unittest.TestCase):
    def test_replay_and_queries(self):
        with tempfile.TemporaryDirectory() as out:
            path = Path(out)
            verify(path)
            data = json.loads((path/"cases.json").read_text(encoding="utf-8"))
            self.assertEqual(len({row["id"] for row in data["cases"]}), len(data["cases"]))
            core, = [row["core"] for row in data["symbolic"] if "core" in row]
            self.assertEqual(set(core), {"buyer_bar_fires", "seller_omission_fires",
                                         "bar_as_final", "permission_as_final"})

    def test_wrong_outcome_is_rejected(self):
        drafts, _ = read_all()
        d = drafts["R2935355L60"]
        row = dict(d["examples"][0], key="R2935355L60")
        row["supports"] = not row["supports"]
        with self.assertRaisesRegex(ValueError, "unexpected output"):
            check_rows([row], drafts)
