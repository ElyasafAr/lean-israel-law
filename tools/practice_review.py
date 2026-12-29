"""Check the two remaining questions using enforcement and permitting evidence."""
from collections import Counter
import importlib
import json
import re
from urllib.parse import urlparse

from consequence_audit import DIRECTORY
from practice_boundaries import check_boundaries
from record_events import check_events
from validation import require


def integrate(data, dest, drafts, packets, parsed):
    practice = check_layer(data, dest, drafts, packets, parsed,
                           "practice", "PracticeReview", "practice-boundaries.json", check_boundaries)
    records = check_layer(data, dest, drafts, packets, parsed,
                          "record", "RecordReview", "record-events.json", check_events)
    return [*practice, *records]


def check_layer(data, dest, drafts, packets, parsed, layer, namespace, filename, checker):
    from gap_review import check_lean

    prior = data["followup"] if layer == "practice" else data["practice"]
    previous = {k: v for k, v in prior["cases"].items() if v["decision"] == "open"}
    comparisons = json.loads((DIRECTORY/filename).read_bytes())
    require({v["topic"] for v in previous.values()} == comparisons.keys() == {"lift", "rail"},
            "Recheck enforcement review coverage")
    code, cases = [], {}
    for proof, first in previous.items():
        topic = first["topic"]
        entry = json.loads((DIRECTORY/f"{layer}-{topic}.json").read_bytes())
        require(entry["proof"] == proof and entry["decision"] in {"open", "resolved"}
                and all(entry[k].strip() for k in ("summary","summaryHe","reason","limits")),
                "Missing findings for "+topic)
        comparison = comparisons[topic]
        sources = entry["sources"] + comparison["sources"]
        kinds = {s["kind"] for s in sources}
        require(kinds <= {"regulation","statute","history","case","guidance","practice"}
                and kinds & {"practice","guidance","case"}, "Missing enforcement source "+topic)
        for item in sources:
            url = urlparse(item["url"])
            require(url.scheme in {"https","http"} and url.hostname and
                    item["title"].strip() and item["note"].strip(), "Bad reference "+topic)
        lines = []
        refs = importlib.import_module(layer+"_"+topic).append_checks(parsed, lines)
        extra = checker(topic, comparison, parsed, lines)
        body = "\n".join(lines)
        names = re.findall(r"(?m)^theorem (\w+)", body)
        require(set(refs) == {proof} and refs[proof] and sorted(names) == sorted(refs[proof]+extra)
                and f"Draft.{proof.split('_')[1]}.supports" in body
                and not re.search(r"\b(sorry|admit|axiom|native_decide)\b", body),
                "Unverified or unlinked practice check "+topic)
        cases[proof] = dict(entry, topic=topic, checks=refs[proof],
                            comparison=dict(comparison, checks=extra))
        code.extend(lines)
    path = check_lean("\n".join(code), dest, namespace, drafts, packets)
    latest = {**data["followup"]["cases"], **cases}
    counts = Counter(latest.get(r["proof"], r)["decision"] for r in data["rows"])
    result = dict(digest=data["digest"], cases=cases, counts=counts,
                  theorems=sum(len(n["checks"])+len(n["comparison"]["checks"]) for n in cases.values()))
    data[layer] = result
    report = dest/f"{layer}-review.json"
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return [path, report]
