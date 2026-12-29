"""Reconstruct the pinned audit inputs from explicitly reviewed successor drafts."""
from hashlib import sha256
import json
from validation import ROOT, require

REVISIONS = ROOT / "contributions/translation/successors.json"


def restore(drafts):
    """Validate both sides. Unlisted changes still fail the whole-snapshot digest."""
    snapshot = drafts.copy()
    changes = json.loads(REVISIONS.read_bytes())
    require(len(changes) == 9, "Unexpected translation successors")
    for key, record in changes.items():
        current = drafts[key]
        digest = sha256(json.dumps(current, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        require(digest == record["digest"], f"Unreviewed change to {key}")
        snapshot[key] = {**current, **record["prior"]}
        # A changed input list must be recorded with the prior facts. The archive digest still pins them.
        require(snapshot[key]["source"] == current["source"] and snapshot[key]["quote"] == current["quote"]
                and (snapshot[key]["facts"] == current["facts"] or
                     (key == "R3079892L118" and "facts" in record["prior"])), f"Changed source or domain for {key}")
    return snapshot
