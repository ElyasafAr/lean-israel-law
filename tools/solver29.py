"""Replay the current consequences, priority, change and example certificates.

Run in the discovery environment from the repository root. The two stages
can run in parallel. With no arguments, regenerate and verify everything.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import z3

import consequence_audit as audit
from corpus_interactions import probe
from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require

DEST = ROOT / "build/solver29"
SHARD = 400


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def emit(name, data):
    (DEST / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                             encoding="utf-8")


def lean(path):
    subprocess.run(["lean", "-DwarningAsError=true", str(path)], cwd=ROOT, check=True, timeout=1800)
    print("Lean checked", path.name, flush=True)


def examples(drafts, packets, workers):
    keys = sorted(drafts)
    shards = []
    records = []
    for start in range(0, len(keys), SHARD):
        part = keys[start:start + SHARD]
        path = DEST / f"Rules{len(shards) + 1:02}.lean"
        proof = "\n".join(compile_rule(k, packets[k], drafts[k]) for k in part)
        path.write_text("import Std\n" + proof, encoding="utf-8")
        shards.append(path)
        records.append(dict(file=path.name, first=part[0], last=part[-1], rules=len(part),
                            examples=sum(len(drafts[k]["examples"]) for k in part),
                            sha256=sha256(path.read_bytes()).hexdigest()))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lean, shards))
    emit("rules29.json", dict(digest=digest(drafts), necessary=len(keys),
                              examples=sum(row["examples"] for row in records), shards=records))


def starts():
    return [Path(__file__).with_name("Consequences.lean").read_text(encoding="utf-8"),
            "set_option linter.unusedSimpArgs false"]


def vectors(groups, edges):
    """Compare priority recursion to the unique fixed point for every trigger assignment."""
    from itertools import product

    lines = starts()
    total = 0
    for atom, links in sorted(edges.items()):
        group = sorted(groups[atom])
        above = audit.stronger(group, links)
        keys = list(above)
        choices = [set(k for k, state in zip(keys, bits) if state)
                   for bits in product((False, True), repeat=len(keys))]
        direct = [(e["winner"], e["loser"]) for e in links if e["basis"] != "candidate"]
        lines.append(f"-- {atom}")
        for fired in choices:
            solutions = [s for s in choices if s == fired - {b for a,b in direct if a in s}]
            require(len(solutions) == 1, f"Nonunique priority solution for {atom}")
            wanted, = solutions
            raw = {k:z3.BoolVal(k in fired) for k in keys}
            computed = {k for k in keys if z3.is_true(z3.simplify(audit.live(k, raw, above)))}
            require(wanted == computed, f"Priority mismatch for {atom}")
            names = {k:str(k in fired).lower() for k in keys}
            actual = ", ".join(audit.active(k, names, above) for k in keys)
            expected = ", ".join(str(k in wanted).lower() for k in keys)
            lines.append(f"example : [{actual}] = [{expected}] := by decide +kernel")
            total += 1
    lines.append("end Consequences")
    return total, lines


def historical(groups, drafts, links, bindings, lines):
    """Replay the original challenges and both rounds of review on the current predicates."""
    def scan(reviews=None):
        pairs = []
        for atom, group in sorted(groups.items()):
            if len(group) > 1:
                audit.test_group(group, drafts, [e for e in links if e["atom"] == atom],
                                 bindings.get(atom, {}).get("conditions", []), lines, pairs, reviews)
        return pairs

    lines.append("namespace Original")
    original = scan()
    lines.append("end Original")
    reviews = audit.apply_review(original, links, bindings)
    for e in sorted({audit.Effect(**r["projection"]) for r in reviews.values() if "projection" in r}):
        require(e.atom not in bindings and e.mode in audit.BITS, "Invalid review projection")
        lines.append(audit.constructor(e, drafts[e.key]))
    lines.append("namespace FirstReview")
    first = scan(reviews)
    lines.append("end FirstReview")
    scoped = audit.apply_review(first, links, bindings, "scope.json")
    reviews.update(scoped)
    final = scan(reviews)
    for old, initial, pair in zip(original, first, final, strict=True):
        keys = tuple(pair["keys"])
        require(pair["keys"] == old["keys"] == initial["keys"] and
                pair["atom"] == old["atom"] == initial["atom"], "Historical pairing changed")
        if keys in scoped:
            pair["firstWitness"] = initial["effective"]
        else:
            require(initial["verdict"] == pair["verdict"], "Change outside scoped review")
        if keys in reviews:
            pair["review"] = reviews[keys]
            pair["original"] = old["effective"]
            expected = {"guard": "exclusive", "separate": "separate", "open": "open"}.get(
                reviews[keys]["treatment"], "blocked")
            require(expected == pair["verdict"], f"Review needs revision for {keys}")
        else:
            require(old["verdict"] == pair["verdict"], f"Unreviewed change for {keys}")
    return final, dict(baseline=Counter(p["verdict"] for p in original),
                       firstReview=Counter(p["verdict"] for p in first),
                       reviews=Counter(r["treatment"] for r in reviews.values()))


def comparisons(drafts, groups, links, bindings, lines):
    import expansion29 as wave
    stages = audit.PROJECTIONS + (wave.PREFIX,)
    edges = defaultdict(list)
    for e in links:
        edges[e["atom"]].append(e)
    local = {atom:g for atom,g in groups.items() if not atom.startswith(stages)}
    pairs, prior = historical(local, drafts, links, bindings, lines)
    for stage in stages:
        if stage == wave.PREFIX:
            require(len(pairs) == 1321, "Historical comparison count changed")
        for atom in sorted(a for a in groups if a.startswith(stage)):
            group = sorted(groups[atom])
            edge, = edges[atom]
            require(len(group) == 2, "Expected two-party comparison")
            # A suggested direction is inert. Check both sides' reachability under the joins.
            check = {"winner": edge["winner"]} if edge["basis"] == "express" else {"treatment": "guard"}
            if stage == wave.PREFIX:
                check["treatment"] = "guard"
            controls = {tuple(e.key for e in group): check}
            count = len(pairs)
            audit.test_group(group, drafts, [edge], bindings[atom]["conditions"], lines, pairs, controls)
            require(len(pairs) == count + 1, f"Non-opposing projection {atom}")
            if edge["basis"] == "express":
                # Some enacted carve-outs are already disjoint at trigger level. Distinguish
                # these from priorities which actually suppress a simultaneous conflict.
                require(pairs[-1]["verdict"] in ("exclusive", "blocked"), f"Ineffective priority {atom}")
    require(set(edges) == set(bindings) == {p["atom"] for p in pairs}, "Unscoped issue")
    assessments = {(e["atom"], frozenset((e["winner"], e["loser"]))) for e in links}
    opposed = {frozenset(p["keys"]) for p in pairs}
    require(len(opposed) == len(pairs) == len(links) and
            assessments == {(p["atom"], frozenset(p["keys"])) for p in pairs},
            "Every opposing pair needs a unique assessment")
    return pairs, prior, edges


def run(drafts, packets, workers):
    import expansion29 as wave
    from solver29_revisions import compare

    delta = wave.delta()
    previous = wave.restore(drafts)
    changes = set(delta["added"]) | set(delta["revised"])
    revisions, revision_lines = compare(drafts, packets, previous, delta["revised"])
    print("Revisions", revisions["summary"], flush=True)
    entries, groups, links, bindings = wave.catalog(drafts)
    by_key = defaultdict(list)
    for e in entries:
        by_key[e.key].append(e)
    require(by_key.keys() == drafts.keys() and len({e.name for e in entries}) == len(entries),
            "Incomplete or ambiguous conclusions")

    records = {}
    lines = starts()
    for domain in audit.GROUPS:
        for a in sorted(domain):
            for b in sorted(domain):
                ok = str(bool(audit.BITS[a] & audit.BITS[b])).lower()
                lines.append(f"example : compatible .{a} .{b} = {ok} := by decide +kernel")
    for key, d in drafts.items():
        packet, effects = packets[key], by_key[key]
        lines.extend(audit.definition(key, d, packet, effects))
        record = dict(title=packet["title"], section=packet["label"], effect=d["effect"],
                      when=d["when"], source=d["source"], limits=d["limits"], quote=d["quote"],
                      conclusions=[[e.mode, e.atom] for e in effects])
        if any(e.atom.startswith(key.lower() + ".") for e in effects):
            mode, atom, basis = wave.local(key, d["effect"])
            require(audit.Effect(key, mode, atom) in effects, f"Stale local mapping for {key}")
            record["basis"] = basis
        records[key] = record
    print("All triggers reachable in both states", len(drafts), flush=True)
    pairs, prior, edges = comparisons(drafts, groups, links, bindings, lines)
    audit.transition_check(drafts, lines)
    audit.limit_checks(drafts, by_key, lines)
    lines.append(Path(__file__).with_name("ScopeChecks.lean.in").read_text(encoding="utf-8"))
    lines.append("end Consequences")
    total, vector_lines = vectors(groups, edges)
    earlier = {k for p in pairs[:1321] for k in p["keys"]}
    mapped = {k for p in pairs for k in p["keys"]}
    for key in changes:
        records[key]["change29"] = "revised" if key in delta["revised"] else "added"
        records[key]["priorityAssessment29"] = "compared" if key in mapped else "no_opposing_mapping"
        if key in revisions["rules"]:
            records[key]["revisionTest29"] = {k:v for k,v in revisions["rules"][key].items()
                                               if k not in ("models", "nameOnly")}
    current = pairs[1321:]
    update = dict(previous=delta["previous"], previousDigest=delta["previousDigest"],
                  added=delta["added"], revised=sorted(delta["revised"]),
                  pairs=[p["id"] for p in current],
                  replayed=[p["id"] for p in pairs[:1321] if changes.intersection(p["keys"])],
                  previousCoverage=len(earlier), additional=len(mapped - earlier),
                  mappedAdded=len(mapped.intersection(delta["added"])),
                  mappedRevised=len(mapped.intersection(delta["revised"])),
                  differences=revisions["summary"],
                  results=Counter((p["verdict"] for p in current), open=0, blocked=0, exclusive=0))
    summary = dict(drafts=len(drafts), effects=len(entries), issues=len(groups),
                   revisions=len({k.split("L")[0] for k in drafts}), modes=Counter(e.mode for e in entries),
                   priorities=Counter(e["basis"] for e in links), comparisons=len(pairs),
                   shared_issues=sum(len(g)>1 for g in groups.values()), opposed_issues=len(bindings),
                   opposed_rules=len(mapped), vectors=total, necessary=len(drafts),
                   examples=sum(len(d["examples"]) for d in drafts.values()),
                   cross_revision=sum(p["keys"][0].split("L")[0] != p["keys"][1].split("L")[0]
                                      for p in pairs),
                   results=Counter((p["verdict"] for p in pairs), open=0), **prior)
    print(json.dumps(summary), flush=True)
    certificates = {"Consequences.lean": lines, "Priorities29.lean": vector_lines,
                    "Revisions29.lean": revision_lines}
    for name, code in certificates.items():
        (DEST / name).write_text("\n".join(code) + "\n", encoding="utf-8")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lean, (DEST / name for name in certificates)))
    emit("revisions29.json", revisions)
    emit("audit.json", dict(revision=wave.SOURCE, digest=digest(drafts), summary=summary,
                            wave29=update, rules=records, pairs=pairs, links=links, bindings=bindings,
                            z3=z3.get_version_string(), lean=(ROOT / "lean-toolchain").read_text().strip()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=("examples", "consequences"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    drafts, packets = read_all()
    require(len(drafts) == 15013, "Expected the pinned 15,013-draft snapshot")
    print("Corpus", digest(drafts), "examples", sum(len(d["examples"]) for d in drafts.values()), flush=True)
    if args.only != "consequences":
        examples(drafts, packets, args.workers)
    if args.only != "examples":
        run(drafts, packets, args.workers)


if __name__ == "__main__":
    main()
