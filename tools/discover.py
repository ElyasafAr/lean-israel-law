"""Run the optional Z3 discovery pass and replay the findings in Lean."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from contribute import DRAFTS, ROOT, inventory
from discovery_replay import replay, replay_inactive, replay_requirements
from rule_drafts import MAX_EXAMPLES, compile_rule, read_draft
from validation import require


def scan(timeout_ms):
    from discovery_interactions import scan as interactions
    from discovery_solver import analyze
    from discovery_suite import minimize

    queue = inventory()
    drafts, rules = {}, {}
    digest = hashlib.sha256()
    for path in sorted(DRAFTS.glob("*.json")):
        key = path.stem
        require(key in queue, f"Missing source for {key}")
        packet = queue[key]
        try:
            draft = read_draft(path)
            compile_rule(key, packet, draft)
            analysis = analyze(draft, timeout_ms)
            survivors = [m for m in analysis["mutations"] if m.get("necessary") == "unsat"]
            if survivors:
                analysis["suite"] = minimize(draft, survivors, timeout_ms)
        except ValueError as exc:
            raise ValueError(f"{key}: {exc}") from exc
        drafts[key] = draft
        digest.update(json.dumps(draft, ensure_ascii=False).encode() + b"\n")
        rules[key] = dict(title=packet["title"], section=packet["label"],
                          source=draft["source"], effect=draft["effect"], limits=draft["limits"],
                          quote=draft["quote"], when=draft["when"], requires=draft["requires"],
                          examples=len(draft["examples"]), facts=len(draft["facts"]), **analysis)
    require(rules, "No drafts to scan")
    return queue, drafts, dict(draft_digest=digest.hexdigest(), rules=rules,
                              interactions=interactions(drafts, timeout_ms))


def verify(queue, drafts, data, dest):
    from discovery_interactions import lean_code

    cases, inactive = [], []
    for key, rule in data["rules"].items():
        for change in rule["mutations"]:
            if change["status"] == "witness":
                change["case"] = len(cases)
                cases.append((key, queue[key], drafts[key], change))
        inactive.extend((key, queue[key], drafts[key], name) for name in rule["inactive"])
    statuses = replay(cases, dest)
    for (key, _, _, change), status in zip(cases, statuses):
        require(status != "verified" or change["necessary"] != "sat",
                f"{key}: Lean and Z3 disagree on the variant requirement")
        change["lean"] = status
    replay_inactive(inactive, dest)
    replay_requirements([(k, queue[k], drafts[k], r["requirement_kind"])
                         for k, r in data["rules"].items()
                         if r["requirement_kind"] in ("equivalent", "tautology")], dest)
    code = lean_code(queue, DRAFTS, data["interactions"])
    subprocess.run(["lean", "--stdin", "-DwarningAsError=true"], cwd=ROOT, input=code,
                   text=True, check=True, timeout=120)
    (dest / "Interactions.lean").write_text(code, encoding="utf-8")
    data["lean"] = subprocess.check_output(["lean", "--version"], cwd=ROOT, text=True).strip()


def review(data):
    rules = data["rules"]
    mutations = [m for r in rules.values() for m in r["mutations"]]
    tests = {}
    for key, r in rules.items():
        for m in r["mutations"]:
            if m.get("lean") == "verified" and m["necessary"] == "unsat":
                example = dict(input=m["input"], supports=m["original"])
                if example not in tests.setdefault(key, []):
                    tests[key].append(example)
    summary = dict(
        drafts=len(rules), revisions=len({k.split("L")[0] for k in rules}),
        facts=sum(r["facts"] for r in rules.values()), examples=sum(r["examples"] for r in rules.values()),
        requirements=Counter(r["requirement_kind"] for r in rules.values()),
        inactive=sum(len(r["inactive"]) for r in rules.values()),
        inequalities=len(mutations), numeric_drafts=sum(bool(r["mutations"]) for r in rules.values()),
        mutations=Counter(m["status"] for m in mutations),
        replay=Counter(m["lean"] for m in mutations if "lean" in m),
        affected=len(tests), proposed=sum(map(len, tests.values())),
        example_limit=MAX_EXAMPLES,
        over_limit=[k for k, rows in tests.items() if rules[k]["examples"] + len(rows) > MAX_EXAMPLES],
        interactions=Counter(q["status"] for q in data["interactions"]),
        unknown=sum(len(r["unknown_facts"]) + (r["requirement_kind"] == "unknown")
                    + (r.get("suite") == "unknown") for r in rules.values())
        + sum(m["status"] == "unknown" or m.get("necessary") == "unknown" for m in mutations)
        + sum(q["status"] == "unknown" for q in data["interactions"]))
    return summary, tests


def run(output, timeout_ms):
    import z3

    queue, drafts, data = scan(timeout_ms)
    data.update(z3=z3.get_version_string(), timeout_ms=timeout_ms)
    print(f"Scanned {len(drafts)} drafts. Checking results in Lean…", flush=True)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        dest = Path(tmp)
        verify(queue, drafts, data, dest)
        summary, tests = review(data)
        data["summary"] = summary
        for name, obj in (("discovery.json", data), ("examples.json", tests)):
            (dest / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        template = Path(__file__).with_name("discovery.html").read_text(encoding="utf-8")
        payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
        (dest / "index.html").write_text(template.replace("__REPORT__", payload), encoding="utf-8")
        for path in sorted(dest.iterdir()):
            path.replace(output / path.name)
    print(json.dumps(summary, indent=2))
    print(output / "index.html")
    return int(bool(summary["unknown"] or summary["requirements"].get("invalid")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/discovery")
    parser.add_argument("--timeout-ms", type=int, default=5000, help="Per Z3 query")
    args = parser.parse_args()
    if args.timeout_ms <= 0:
        parser.error("Use a positive timeout")
    try:
        raise SystemExit(run(args.output.resolve(), args.timeout_ms))
    except ModuleNotFoundError as exc:
        if exc.name != "z3":
            raise
        parser.error("Install the optional solver with python3 -m pip install -r tools/requirements-discovery.txt")
