"""Validate human finding decisions without transferring them between editions."""
from datetime import date
import json
from pathlib import Path
import re

STATUS = ("needs_specialist", "confirmed_source_issue", "confirmed_decoder_issue",
          "intentional", "inconclusive")
IDENTITY = {"finding_id", "link_id", "provider", "revision", "digest", "source_manifest_sha256"}
HUMAN = {"kind", "automated", "date", "scope", "evidence"}
CREDIT = {"public_credit", "credit_consent"}


def binding(finding):
    """Copy only the edition and occurrence fields from a generated sidecar row."""
    source = finding["source"]
    return dict(finding_id=finding["finding_id"], link_id=finding["link_id"],
                provider=source["provider"], revision=source["revision"],
                digest=source["digest"],
                source_manifest_sha256=finding["provenance"]["source_manifest_sha256"])


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _identity(item):
    if not isinstance(item, dict) or set(item) != IDENTITY or not _text(item["provider"]):
        raise ValueError("expected a complete finding binding")
    for field in ("finding_id", "link_id", "digest", "source_manifest_sha256"):
        value = item[field]
        if value is None and field != "finding_id":
            continue
        if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
            raise ValueError(f"invalid {field}")
    rev = item["revision"]
    if rev is None:
        if item["digest"] is None:
            raise ValueError("a review needs a pinned revision or a verified source digest")
    elif type(rev) is not int or rev <= 0:
        raise ValueError("invalid revision")
    return item


def _human(item, fields):
    required = fields | HUMAN
    if not isinstance(item, dict) or not (required <= set(item) <= required | CREDIT):
        raise ValueError("unexpected or missing review fields")
    if item["kind"] != "human" or item["automated"] is not False:
        raise ValueError("only human decisions can enter the review record")
    if not all(_text(item[k]) for k in ("date", "scope", "evidence")):
        raise ValueError("review needs a date, scope and evidence")
    if date.fromisoformat(item["date"]).isoformat() != item["date"]:
        raise ValueError("expected YYYY-MM-DD")
    if CREDIT.intersection(item):
        if item.get("credit_consent") is not True or not _text(item.get("public_credit")):
            raise ValueError("public credit requires explicit consent and a display name")


def _decision(row):
    _human(row, IDENTITY | {"status"})
    if row["status"] not in STATUS:
        raise ValueError("unknown review status")
    return _identity({k: row[k] for k in IDENTITY})


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field in review file")
    return obj


def _load(path):
    if path is None:
        return {}, []
    doc = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (not isinstance(doc, dict) or set(doc) - {"schema_version", "reviews", "mappings"}
            or type(doc.get("schema_version")) is not int or doc["schema_version"] != 1
            or not isinstance(doc.get("reviews"), list) or not isinstance(doc.get("mappings", []), list)):
        raise ValueError("expected a version 1 finding review file")
    identities = {}

    def register(identity):
        key = identity["finding_id"]
        if identities.setdefault(key, identity) != identity:
            raise ValueError("conflicting source bindings for one finding")
        return key

    reviews, mappings = {}, {}
    for row in doc["reviews"]:
        key = register(_decision(row))
        if key in reviews:
            raise ValueError("duplicate finding decision")
        reviews[key] = row
    for row in doc.get("mappings", []):
        _human(row, {"before", "after"})
        old, new = _identity(row["before"]), _identity(row["after"])
        pair = register(old), register(new)
        if pair[0] == pair[1] or pair in mappings:
            raise ValueError("repeated or self-referential mapping")
        if old["provider"] == new["provider"]:
            field = "revision" if None not in (old["revision"], new["revision"]) else "digest"
            if old[field] is None or new[field] is None or old[field] == new[field]:
                raise ValueError("mapping requires two distinct source versions")
        mappings[pair] = row
    return reviews, list(mappings.values())


def load_reviews(path_or_none):
    """Read explicit decisions only. A supplied but missing file is an error."""
    return _load(path_or_none)[0]


def load_mappings(path_or_none):
    """Return reviewed correspondences separately. A mapping grants no decision."""
    return _load(path_or_none)[1]


def review_for(finding, reviews):
    """Project the public fields of an exact human review. Never alter a machine result."""
    pending = {"status": "unreviewed"}
    row = reviews.get(finding["finding_id"])
    if row is None:
        return pending
    approved = _decision(row)
    try:
        current = _identity(binding(finding))
    except (KeyError, ValueError, TypeError):
        return pending
    if approved != current or (finding.get("category") == "coverage" and current["revision"] is None):
        return pending
    return {k: row[k] for k in ("status", "date", "scope", "evidence", "public_credit") if k in row}
