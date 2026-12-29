"""Recheck the three first-pass open questions, preserving the original decisions."""
from collections import Counter
import importlib
import json
import re
from urllib.parse import urlparse

from consequence_audit import DIRECTORY
from interaction_screen import read_all, terms
from validation import require

QUESTIONS = {
    "lift": "gap_R3098661L6024_1",
    "rail": "gap_R3082725L569_9",
    "fee": "gap_R2996634L281_2",
}


def read_question(topic, proof):
    entry = json.loads((DIRECTORY / f"deep-{topic}.json").read_bytes())
    require(entry["proof"] == proof and entry["decision"] in {"open", "resolved"}
            and all(entry[k].strip() for k in ("summary", "summaryHe", "reason", "limits")),
            f"Incomplete review for {topic}")
    sources = entry["sources"]
    kinds = {s["kind"] for s in sources}
    require({"history", "regulation", "case"} <= kinds
            <= {"history", "regulation", "case", "statute", "guidance"},
            f"Missing research coverage for {topic}")
    for source in sources:
        url = urlparse(source["url"])
        require(url.scheme in {"http", "https"} and url.hostname and
                source["title"].strip() and source["note"].strip(), f"Bad citation for {topic}")
    return entry


def follow_up(data, dest):
    from gap_review import check_lean

    original = {r["proof"]: r for r in data["rows"] if r["decision"] == "open"}
    require(original.keys() == set(QUESTIONS.values()), "Open cases changed, review scope again")
    drafts, packets = read_all()
    parsed = {key: terms(key, draft) for key, draft in drafts.items()}
    code = []
    notes = {}
    for topic, proof in QUESTIONS.items():
        entry = read_question(topic, proof)
        lines = []
        refs = importlib.import_module("deep_" + topic).append_checks(parsed, lines)
        body = "\n".join(lines)
        names = re.findall(r"(?m)^theorem (\w+)", body)
        require(set(refs) == {proof} and names and sorted(names) == sorted(refs[proof])
                and f"Draft.{original[proof]['key']}.supports" in body,
                f"Missing or unrelated proof for {topic}")
        require(not re.search(r"\b(sorry|admit|axiom|native_decide)\b", body),
                f"Unverified step for {topic}")
        code.extend(lines)
        notes[proof] = dict(entry, topic=topic, checks=names)
    path = check_lean("\n".join(code), dest, "DeepReview", drafts, packets)
    counts = Counter(notes[r["proof"]]["decision"] if r["proof"] in notes else r["decision"]
                     for r in data["rows"])
    result = dict(digest=data["digest"], cases=notes, counts=counts,
                  theorems=sum(len(n["checks"]) for n in notes.values()))
    data["followup"] = result
    report = dest / "deep-review.json"
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    import practice_review
    return [path, report, *practice_review.integrate(data, dest, drafts, packets, parsed)]
