"""Check the public evidence against the pinned inputs without requiring Z3."""
from collections import Counter
import doctest
from hashlib import sha256
import json
import unittest
from zipfile import ZipFile

import translation_numbers
from validation import ROOT


class TranslationEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = ZipFile(ROOT / "site-src/translation-evidence.zip")
        cls.addClassCleanup(cls.archive.close)
        cls.data = json.loads(cls.archive.read("translation-data.json"))

    def test_snapshot(self):
        raw = self.archive.read("translation-data.json")
        self.assertEqual(raw, (ROOT / "site-src/translation-data.json").read_bytes())
        for name in ("README.md", "readings.json", "baseline.json", "local.json", "payments.json", "other.json", "regressions.json"):
            self.assertEqual(self.archive.read(name), (ROOT / "contributions/translation" / name).read_bytes())
        drafts = json.loads(self.archive.read("drafts.json"))
        digest = sha256(json.dumps(drafts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(digest, self.data["digest"])
        self.assertEqual(len(drafts), 2148)
        self.assertEqual(drafts.keys(), self.data["rules"].keys())
        from translation_history import restore
        current = {k:json.loads((ROOT / "contributions/drafts" / (k + ".json")).read_bytes())
                   for k in drafts}
        restored = restore(current)
        self.assertEqual(sum(current[k] != drafts[k] for k in drafts), 9)
        sources = {}
        for key, draft in drafts.items():
            self.assertEqual(draft, restored[key], key)
            revision = key[1:].split("L")[0]
            if revision not in sources:
                raw = (ROOT / "contributions/sources" / (revision + ".txt")).read_bytes()
                sources[revision] = sha256(raw).hexdigest(), raw.decode().splitlines()
            digest, lines = sources[revision]
            row = self.data["rules"][key]
            self.assertEqual(draft["source"], key + ":" + digest)
            self.assertIn(draft["quote"], "\n".join(lines[row["first"]-1:row["last"]]))
            for field in ("quote", "when", "requires", "effect", "limits"):
                self.assertEqual(row[field], draft[field], key)
        self.assertEqual(len(sources), 48)

    def test_proofs(self):
        proofs = self.data["proofs"]
        self.assertEqual(len(proofs), 8)
        counts = Counter()
        for name, digest in proofs.items():
            raw = self.archive.read(name)
            self.assertEqual(sha256(raw).hexdigest(), digest)
            self.assertNotRegex(raw, rb"\b(sorry|axiom|admit)\b")
            for prefix in ("reference_when", "reference_requires", "difference", "probe", "map_", "change", "invariant"):
                counts[prefix] += raw.count(b"theorem " + prefix.encode())
        self.assertEqual(counts, dict(reference_when=2148, reference_requires=2148,
                                      difference=2148, probe=4296, map_=2223, change=9449, invariant=2))

    def test_readings(self):
        proofs = self.archive.read("Readings.lean").decode()
        self.assertNotRegex(proofs, r"\b(sorry|axiom|admit)\b")
        readings = self.data["readings"]
        self.assertEqual(len(readings), 48)
        self.assertEqual(sum(r["kind"] == "scope" for r in readings), 42)
        self.assertEqual(sum(r["applied"] for r in readings), 44)
        for row, original in zip(readings, json.loads(self.archive.read("readings.json")), strict=True):
            self.assertEqual({k: row[k] for k in original}, original)
            self.assertEqual(row["refined"] == self.data["rules"][row["key"]]["when"], row["applied"])
            changed = sum(v != row["controls"][0][k] for k, v in row["additional"].items())
            self.assertEqual(changed, 1)
            self.assertNotEqual(row["witness"]["before"], row["witness"]["after"])
            self.assertEqual(row["control1"]["before"], row["control1"]["after"])
            name = "Check." + row["key"]
            block = proofs.split("namespace " + name + "\n")[1].split("end " + name)[0]
            for theorem in ["witness", "control1", "direction"] + (["applied"] if row["applied"] else []):
                self.assertIn("theorem " + theorem + " ", block)

    def test_gaps(self):
        extra = json.loads(self.archive.read("regressions.json"))
        rows = self.data["rules"]
        self.assertEqual(len(extra), 21)
        self.assertEqual(sum(len(r["gaps"]) for r in rows.values()), 0)
        self.assertEqual(sum(r["examples"] for r in rows.values()), 13350)
        self.assertEqual(sum(map(len, extra.values())), 27)
        current = json.loads(self.archive.read("drafts.json"))
        prior = {**current, **json.loads(self.archive.read("baseline.json"))}
        self.assertEqual(sum(len(d["examples"]) for d in prior.values()), 13255)
        self.assertEqual(sum(d["when"] != current[k]["when"] for k, d in prior.items()), 44)
        for key, row in rows.items():
            self.assertEqual(row["mutations"], row["detected"] + row["equivalent"])
            self.assertEqual(len(row["gaps"]), row["missed"])
            for example in extra.get(key, []):
                self.assertNotIn(example, prior[key]["examples"])
                self.assertTrue(any(example["supports"] == e["supports"] and
                                    example["input"].items() <= e["input"].items()
                                    for e in current[key]["examples"]), key)

    def test_semantic_coverage(self):
        drafts = json.loads(self.archive.read("drafts.json"))
        rows = self.data["rules"]
        self.assertEqual(sum(r["review"] for r in rows.values()), 8)
        self.assertEqual(sum(len(r["changes"]) for r in rows.values()), 8942)
        self.assertEqual(sum(r["semantic"]["values"][0]["originalFlags"] for r in rows.values()), 46)
        self.assertEqual(self.data["discovery"]["unknown"], 0)
        for k, row in rows.items():
            self.assertEqual(set(row["semantic"]), {"scope", "logic", "values"})
            self.assertTrue(all(row["semantic"].values()))
            self.assertEqual(row["changes"].keys(), drafts[k]["facts"].keys())
            for name, changes in row["changes"].items():
                for case in changes:
                    self.assertEqual(case["input"].keys(), drafts[k]["facts"].keys())
                    self.assertEqual(case["replacement"], case["input"][name]+1)

    def test_number_screen(self):
        self.assertEqual(doctest.testmod(translation_numbers).failed, 0)
