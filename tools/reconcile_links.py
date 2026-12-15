"""Compare four pinned link traces without inferring legal intent. See RECONCILE.md."""
import argparse
import json
import os
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from itertools import groupby
from pathlib import Path

RUNS = "ABCD"
PAIRS = ("AB", "AC", "BD", "CD", "AD")
CHECKED = {"matched", "unmatched"}
FLAGS = {"unmatched", "ambiguous"}
OUTCOMES = ("resolved", "still_unresolved", "newly_flagged", "unaffected", "unmatchable")
SOURCE = ("registry_id", "title", "provider", "native_id", "revision", "link_id", "line", "site", "ordinal",
          "text", "raw_target", "before", "after", "heading_path", "section_occurrence",
          "stable_id", "end_line", "source_url", "digest", "occurrence", "context")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def records(path):
    with path.open(encoding="utf-8") as stream:
        for n, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise ValueError(f"{path}:{n} invalid JSON") from exc
            require(isinstance(row, dict), f"{path}:{n} expected a JSON object")
            yield row


def identifier(value):
    return type(value) is int or (isinstance(value, str) and value.strip())


def validate(row, where):
    require(all(isinstance(row.get(k), str) for k in
                ("provider", "link_id", "site", "text", "before", "after", "classification"))
            and all(row[k] for k in ("provider", "link_id", "classification"))
            and all(identifier(row.get(k)) for k in ("native_id", "revision"))
            and type(row.get("line")) is int and row["line"] > 0
            and type(row.get("ordinal")) is int and row["ordinal"] >= 0
            and "raw_target" in row and isinstance(row["raw_target"], (str, type(None)))
            and isinstance(row.get("heading_path"), list)
            and all(isinstance(h, str) for h in row["heading_path"])
            and all(row.get(k) is None or identifier(row[k]) for k in ("stable_id", "section_occurrence"))
            and isinstance(row.get("checks"), list), f"{where} invalid source link")
    for check in row["checks"]:
        require(isinstance(check, dict) and isinstance(check.get("kind"), str) and check["kind"]
                and isinstance(check.get("result"), str)
                and check["result"] in CHECKED | FLAGS | {"unsupported", "unchecked"}
                and all(k in check for k in ("context", "label", "sub", "target")),
                f"{where} invalid check")


def load(db, key, path):
    trace = records(path)
    meta = next(trace, {})
    require(meta.get("type") == "manifest" and meta.get("schema_version") == 1
            and all(isinstance(meta.get(k), str) and meta[k].strip()
                    for k in ("snapshot", "decoder", "registry", "normalization", "toolchain"))
            and type(meta.get("links")) is int and meta["links"] > 0,
            f"{path} missing or invalid manifest")
    kinds = defaultdict(Counter)
    classes = Counter()
    providers = set()
    total = 0
    for total, row in enumerate(trace, 1):
        validate(row, f"{path}:{total+1}")
        providers.add(row["provider"])
        classes[row["classification"]] += 1
        for check in row["checks"]:
            kinds[check["kind"]][check["result"]] += 1
        db.execute("INSERT INTO links VALUES(?,?,?,?)",
                   (str(row["native_id"]), key, row["link_id"], json.dumps(row, ensure_ascii=False)))
    require(total == meta["links"], f"{path} link count differs from manifest")
    require(len(providers) == 1, f"{path} expected one provider")
    return {"manifest": meta, "provider": providers.pop(), "classes": classes, "checks": kinds}


def controls(runs):
    m = {k: runs[k]["manifest"] for k in RUNS}
    require(len({r["provider"] for r in runs.values()}) == 1, "providers differ")
    for k in ("registry", "normalization", "toolchain"):
        require(len({v[k] for v in m.values()}) == 1, f"{k} differs between runs")
    for field, pairs in (("snapshot", ("AC", "BD")), ("decoder", ("AB", "CD"))):
        for x, y in pairs:
            require(m[x][field] == m[y][field], f"{field} must match in {x} and {y}")
    return {"same_snapshot": m["A"]["snapshot"] == m["B"]["snapshot"],
            "same_decoder": m["A"]["decoder"] == m["C"]["decoder"]}


def source(link):
    return {k: link[k] for k in SOURCE if k in link}


def results(link):
    return {"classification": link["classification"], "checks": link["checks"]}


def align(old, new):
    """Only pair unique anchors within the same provider and instrument."""
    if old and new and next(iter(old.values()))["revision"] == next(iter(new.values()))["revision"]:
        require(old.keys() == new.keys() and all(source(old[k]) == source(new[k]) for k in old),
                "inconsistent links at the same revision")
        for k in old:
            yield k, k, "same_revision"
        return

    def keys(row):
        # Do not use a movable line, encounter order or mutable destination as identity.
        context = (row["site"], tuple(row["heading_path"]), row.get("section_occurrence"),
                   row["before"], row["after"])
        if row.get("stable_id"):
            yield "stable_id", row["stable_id"]
        else:
            if row["text"]:
                yield "context_and_text", context + (row["text"],)
            if row["before"].strip() and row["after"].strip():
                yield "context", context

    sides = []
    for links in (old, new):
        index = defaultdict(list)
        for link_id, row in links.items():
            for key in keys(row):
                index[key].append(link_id)
        sides.append(index)
    used = set()
    for k, row in old.items():
        for key in keys(row):
            left, right = (index.get(key, ()) for index in sides)
            if len(left) == len(right) == 1:
                used.add(right[0])
                yield k, right[0], key[0]
                break
        else:
            yield k, None, "unpaired_old"
    for k in sorted(new.keys() - used):
        yield None, k, "unpaired_new"


def tally(link, states):
    return Counter(c["kind"] for c in link["checks"] if c["result"] in states) if link else Counter()


def failures(link):
    # A range may acquire a new unmatched endpoint while another endpoint resolves.
    return Counter((c["kind"], json.dumps([c[k] for k in ("context", "label", "sub", "target", "result")],
                                          sort_keys=True))
                   for c in link["checks"] if c["result"] in FLAGS) if link else Counter()


def transition(left, right):
    lost = tally(left, CHECKED) - tally(right, CHECKED)
    gained = tally(right, CHECKED) - tally(left, CHECKED)
    was, now = tally(left, FLAGS), tally(right, FLAGS)
    additions = Counter()
    if now:
        for (kind, _), count in (failures(right) - failures(left)).items():
            additions[kind] += count
    if not left or not right:
        status = "unmatchable"
    elif was:
        complete = right["checks"] and all(c["result"] == "matched" for c in right["checks"])
        status = "resolved" if complete and not lost else "still_unresolved"
    elif now:
        status = "newly_flagged"
    elif lost:
        status = "unmatchable"
    else:
        status = "unaffected"
    return {"status": status, "lost_checks": lost, "added_checks": gained,
            "added_flags": additions, "changed": not left or not right or results(left) != results(right)}


def compare(links, alignment):
    old, new = links["A"], links["B"]
    changes = [k for k in ("raw_target", "text") if old and new and old[k] != new[k]]
    edges = {pair: transition(links[pair[0]], links[pair[1]]) for pair in PAIRS
             if links[pair[0]] or links[pair[1]]}
    return {
        "alignment": alignment, "old": source(old) if old else None, "new": source(new) if new else None,
        "upstream_edit": changes if old and new else None,
        "earlier_finding": bool(tally(old, FLAGS)) if old else None,
        "runs": {k: results(row) if row else None for k, row in links.items()},
        "comparisons": edges,
    }


def selector(item, side, row):
    if not row or item.get("provider") != row["provider"]:
        return False
    if side + "_revision" not in item or str(item[side + "_revision"]) != str(row["revision"]):
        return False
    checks = {side + "_link_id": "link_id", side + "_target": "raw_target", "text": "text"}
    if side + "_link_id" not in item and side + "_target" not in item:
        return False
    return all(item[k] == row[field] for k, field in checks.items() if k in item)


def reported(items, observations, seen):
    """A reported item must independently identify both sides of an aligned pair."""
    for item in items:
        hits = [obs for obs in observations if selector(item, "old", obs["old"])
                and selector(item, "new", obs["new"])]
        result = {"item_id": item["item_id"], "provider": item.get("provider"),
                  "native_id": item.get("native_id"), "old_revision": item.get("old_revision"),
                  "new_revision": item.get("new_revision"), "evidence": item.get("evidence"),
                  "manual_disposition": item.get("manual_disposition", "unreviewed")}
        if len(hits) == 1:
            obs = hits[0]
            key = obs["old"]["link_id"]
            result.update(obs, status=obs["comparisons"]["AD"]["status"],
                          repeated_claim=key in seen)
            seen.add(key)
        else:
            result.update(status="unmatchable", alignment="ambiguous" if hits else "unverified",
                          earlier_finding=None, upstream_edit=None, runs=None, old=None, new=None, comparisons=None)
        yield result


def audit(db, control, items, out):
    summaries = {p: {"status": Counter(dict.fromkeys(OUTCOMES, 0)), "lost_checks": Counter(),
                     "added_checks": Counter(), "added_flags": Counter(), "changed": 0} for p in PAIRS}
    alignment = Counter()
    edits = Counter()
    unchanged = 0
    item_totals = Counter(dict.fromkeys(OUTCOMES, 0))
    claimed, overlap = set(), set()
    reports = []

    def add_reports(group, observations):
        for r in reported(group, observations, claimed):
            item_totals[r["status"]] += 1
            if r["upstream_edit"] and r["earlier_finding"]:
                overlap.add(r["old"]["link_id"])
            reports.append(r)

    out.write('"observations":[')
    printed = 0
    cursor = db.execute("SELECT page,run,id,payload FROM links ORDER BY page,run,id")
    for page, group in groupby(cursor, key=lambda r: r[0]):
        runs = {key: {} for key in RUNS}
        for _, key, link_id, payload in group:
            runs[key][link_id] = json.loads(payload)
        for key, values in runs.items():
            require(len({r["revision"] for r in values.values()}) <= 1,
                    f"multiple revisions of {page} in {key}")
        for x, y in ("AC", "BD"):
            require(runs[x].keys() == runs[y].keys() and
                    all(source(row) == source(runs[y][k]) for k, row in runs[x].items()),
                    f"source differs between {x} and {y} on {page}")
            if control["same_decoder"]:
                require(all(results(row) == results(runs[y][k]) for k, row in runs[x].items()),
                        f"decoder control differs between {x} and {y} on {page}")
        if control["same_snapshot"]:
            require(runs["A"].keys() == runs["B"].keys() and
                    all(source(row) == source(runs["B"][k]) and results(row) == results(runs["B"][k])
                        and results(runs["C"][k]) == results(runs["D"][k]) for k, row in runs["A"].items()),
                    f"snapshot control differs on {page}")
        candidates = []
        for left, right, method in align(runs["A"], runs["B"]):
            links = {k: runs[k].get(left if k in "AC" else right) for k in RUNS}
            row = compare(links, method)
            alignment[method] += 1
            if row["upstream_edit"]:
                edits["changed_links"] += 1
                edits.update(row["upstream_edit"])
                if row["earlier_finding"]:
                    edits["earlier_findings"] += 1
            for pair, delta in row["comparisons"].items():
                totals = summaries[pair]
                totals["status"][delta["status"]] += 1
                totals["changed"] += delta["changed"]
                for field in ("lost_checks", "added_checks", "added_flags"):
                    totals[field].update(delta[field])
            if items and page in items:
                candidates.append(row)
            if not row["upstream_edit"] and not any(d["changed"] for d in row["comparisons"].values()):
                unchanged += 1
                continue
            if printed:
                out.write(",")
            json.dump(row, out, ensure_ascii=False)
            printed += 1
        if items:
            add_reports(items.pop(page, []), candidates)
    out.write("]")
    for group in (items or {}).values():
        add_reports(group, [])
    gate = any(s["lost_checks"] or s["added_flags"] for s in summaries.values())
    summary = {"comparisons": summaries, "alignment": alignment, "edits": edits,
               "observations": printed, "unchanged_omitted": unchanged,
               "coverage_or_flags_need_review": gate, "reported": None}
    if items is not None:
        summary["reported"] = {"items": len(reports), "status": item_totals,
                               "distinct_aligned_links": len(claimed),
                               "distinct_edits_with_earlier_findings": len(overlap)}
        out.write(',"reported_items":')
        json.dump(reports, out, ensure_ascii=False)
    return summary


def reconcile(paths, output, item_path=None):
    sources = list(paths.values()) + ([item_path] if item_path else [])
    require(output.resolve() not in {p.resolve() for p in sources}, "output would replace an input")
    output.parent.mkdir(parents=True, exist_ok=True)
    items = None
    if item_path:
        items = defaultdict(list)
        ids = set()
        for row in records(item_path):
            require(identifier(row.get("item_id")) and str(row["item_id"]) not in ids,
                    "missing or duplicate item_id")
            ids.add(str(row["item_id"]))
            items[str(row.get("native_id", ""))].append(row)

    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        target = Path(tmp) / "report.json"
        with closing(sqlite3.connect(str(Path(tmp) / "rows.sqlite"))) as db:
            db.execute("CREATE TABLE links(page TEXT, run TEXT, id TEXT, payload TEXT, "
                       "PRIMARY KEY(page,run,id), UNIQUE(run,id)) WITHOUT ROWID")
            runs = {k: load(db, k, paths[k]) for k in RUNS}
            control = controls(runs)
            with target.open("w", encoding="utf-8") as out:
                out.write('{"schema_version":1,"runs":')
                json.dump(runs, out, ensure_ascii=False)
                out.write(',"controls":')
                json.dump(control, out)
                out.write(",")
                summary = audit(db, control, items, out)
                out.write(',"summary":')
                json.dump(summary, out, ensure_ascii=False)
                out.write("}\n")
        os.replace(target, output)
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in RUNS:
        parser.add_argument("--" + key.lower(), type=Path, required=True)
    parser.add_argument("--items", type=Path, help="Optional reported changes, one JSON object per line")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        summary = reconcile({k: getattr(args, k.lower()) for k in RUNS}, args.output, args.items)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return int(summary["coverage_or_flags_need_review"])


if __name__ == "__main__":
    sys.exit(main())
