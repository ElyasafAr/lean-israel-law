"""Only synthetic identifiers, decisions and consent appear in these tests."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from finding_review import binding, load_mappings, load_reviews, review_for


class FindingReview(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "reviews.json"
        self.row = dict(finding_id="a" * 64, link_id="b" * 64, category="internal",
                        machine_result="unmatched",
                        source=dict(provider="example", revision=31, title="Example", digest=None),
                        provenance=dict(source_manifest_sha256="c" * 64))
        self.human = dict(kind="human", automated=False, date="2026-12-14",
                          scope="Example text, section 1", evidence="Line 4 marks the wrong label.")
        self.decision = dict(binding(self.row), **self.human, status="confirmed_source_issue")
        self.pending = {"status": "unreviewed"}

    def write(self, reviews, mappings=()):
        self.path.write_text(json.dumps(dict(schema_version=1, reviews=reviews, mappings=mappings)),
                             encoding="utf-8")
        return load_reviews(self.path)

    def test_optional_file_and_public_projection(self):
        self.assertEqual(review_for(self.row, load_reviews(None)), self.pending)
        self.assertEqual(load_mappings(None), [])
        with self.assertRaises(FileNotFoundError):
            load_reviews(self.path)
        before = deepcopy(self.row)
        actual = review_for(self.row, self.write([self.decision]))
        self.assertEqual(actual, {k: self.decision[k] for k in ("date", "evidence", "scope", "status")})
        self.assertEqual(self.row, before)
        credited = dict(self.decision, public_credit="Example reviewer", credit_consent=True)
        self.assertEqual(review_for(self.row, self.write([credited])),
                         dict(actual, public_credit="Example reviewer"))

    def test_stale_or_partial_records_cannot_carry_a_decision_or_credit(self):
        reviews = self.write([dict(self.decision, public_credit="Example", credit_consent=True)])
        for fields in [dict(finding_id="d" * 64), dict(link_id="e" * 64),
                       dict(provenance={"source_manifest_sha256": "f" * 64}),
                       dict(provenance={}), dict(source={})]:
            self.assertEqual(review_for(dict(self.row, **fields), reviews), self.pending)
        for field, value in [("revision", 32), ("revision", None), ("revision", 31.0),
                             ("digest", "e" * 64), ("provider", "different")]:
            updated = dict(self.row, source=dict(self.row["source"], **{field: value}))
            self.assertEqual(review_for(updated, reviews), self.pending)

    def test_unversioned_coverage_and_pinned_bytes(self):
        candidate = deepcopy(self.row)
        candidate["source"]["revision"] = None
        candidate["category"] = "coverage"
        self.assertEqual(review_for(candidate, self.write([self.decision])), self.pending)
        with self.assertRaises(ValueError):
            self.write([dict(self.decision, revision=None)])
        candidate["source"]["digest"] = "f" * 64
        records = self.write([dict(self.decision, revision=None, digest="f" * 64)])
        self.assertEqual(review_for(candidate, records), self.pending)
        candidate["category"] = "internal"
        self.assertEqual(review_for(candidate, records)["status"], self.decision["status"])

    def test_invalid_decisions_cannot_be_silently_promoted(self):
        for invalid in [dict(automated=True), dict(automated=0), dict(kind="bot"),
                        dict(date="2026-02-30"), dict(scope=" "), dict(evidence=None),
                        dict(status="matched"), dict(public_credit="Example"),
                        dict(public_credit="Example", credit_consent=False), dict(private_note="x"),
                        dict(finding_id="bad"), dict(digest="bad"), dict(revision=True)]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.write([dict(self.decision, **invalid)])
        with self.assertRaises(ValueError):
            self.write([self.decision, self.decision])
        self.path.write_text('{"schema_version":1,"reviews":[],"reviews":[]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            load_reviews(self.path)

    def test_cross_revision_correspondence_never_inherits_a_review(self):
        new = dict(self.row, finding_id="d" * 64, source=dict(self.row["source"], revision=32))
        relation = dict(self.human, before=binding(self.row), after=binding(new))
        decisions = self.write([self.decision], [relation])
        self.assertEqual(load_mappings(self.path), [relation])
        self.assertEqual(review_for(new, decisions), self.pending)
        self.assertEqual(review_for(self.row, decisions)["status"], self.decision["status"])
        for bad in [dict(relation, kind="bot"), dict(relation, status="intentional"),
                    dict(relation, after=binding(self.row)),
                    dict(relation, before=dict(binding(self.row), revision=29)),
                    dict(relation, after=dict(binding(new), revision=31))]:
            with self.assertRaises(ValueError):
                self.write([self.decision], [bad])


if __name__ == "__main__":
    unittest.main()
