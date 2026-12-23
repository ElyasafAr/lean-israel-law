"""Structural screen over all unordered pairs of contribution drafts.

Same spelling and type is a screening hypothesis only. It is not a legal
identity. Disjoint signatures are independent by construction. Reviewed
scenarios separately bind facts that may have different names.
"""
from collections import defaultdict, Counter
from itertools import combinations
import csv
import json
import subprocess

import z3
from contribute import ROOT, DRAFTS, inventory
from rule_drafts import compile_rule, read_draft
from discovery_solver import translate
from validation import require


def read_all():
    packets = inventory()
    drafts = {}
    for path in sorted(DRAFTS.glob("*.json")):
        draft = read_draft(path)
        compile_rule(path.stem, packets[path.stem], draft)
        drafts[path.stem] = draft
    return drafts, packets


def terms(key, draft):
    # Use separate namespaces locally, even for similarly named unlinked inputs.
    variables = {name: (z3.Bool if kind == "Bool" else z3.Int)(f"{key}_{name}")
                 for name, kind in draft["facts"].items()}
    domain = [v >= 0 for v in variables.values() if z3.is_int(v)]
    return variables, domain, translate(draft["when"], draft["facts"], variables)


def run(dest, revision=None):
    dest.mkdir(parents=True, exist_ok=True)
    drafts, packets = read_all()
    index = defaultdict(list)
    formulas = {}
    for key, d in drafts.items():
        variables, domain, when = terms(key, d)
        s = z3.Solver()
        s.set(timeout=5000)
        s.add(*domain)
        require(s.check(when) == z3.sat and s.check(z3.Not(when)) == z3.sat,
                f"{key} lacks both outcomes or query unresolved")
        formulas[key] = variables, domain, when
        for item in d["facts"].items():
            index[item].append(key)
    edges = defaultdict(list)
    for (field, _), keys in index.items():
        for pair in combinations(keys, 2):
            edges[pair].append(field)
    count, cross = Counter(), Counter()
    checks = []
    with (dest / "pairs.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["left","right","same_revision","hypothetical_shared_inputs",
                         "both","left_only","right_only","neither","positive_model"])
        for (a,b), shared in sorted(edges.items()):
            left, dl, p = formulas[a]
            right, dr, q = formulas[b]
            s = z3.Solver()
            s.set(timeout=5000)
            s.add(*dl, *dr, *(left[n] == right[n] for n in shared))
            both = s.check(p,q)
            model = {}
            if both == z3.sat:
                m = s.model()
                for k, symbols in ((a,left),(b,right)):
                    model[k] = {n: z3.is_true(m.eval(v, model_completion=True)) if z3.is_bool(v)
                                else m.eval(v, model_completion=True).as_long() for n,v in symbols.items()}
            result = tuple(map(str, [both, s.check(p,z3.Not(q)),s.check(z3.Not(p),q),
                                     s.check(z3.Not(p),z3.Not(q))]))
            require("unknown" not in result, f"Unresolved Z3 query for {a} and {b}")
            same = a.split("L")[0] == b.split("L")[0]
            writer.writerow([a,b,int(same)," ".join(sorted(shared)),*result,json.dumps(model)])
            pattern = "/".join(result)
            count[pattern] += 1
            if not same:
                cross[pattern] += 1
            if "unsat" in result:
                checks.append(dict(keys=[a,b], shared=sorted(shared), outcomes=result))
    n = len(drafts)
    total = n*(n-1)//2
    report = dict(revision=revision or subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                  z3=z3.get_version_string(),drafts=n,source_revisions=len({k.split("L")[0] for k in drafts}),
                  total_pairs=total,independent_by_name=total-len(edges),shared_pairs=len(edges),
                  cross_revision_shared=sum(cross.values()),patterns=count,cross_patterns=cross)
    (dest / "screen.json").write_text(json.dumps(report,indent=2)+"\n")
    (dest / "restrictions.json").write_text(json.dumps(checks,indent=2)+"\n")
    print(json.dumps(report,indent=2))


def replay_pairs(dest):
    """Replay each positive intersection and prove every excluded combination."""
    drafts, packets = read_all()
    with (dest / "pairs.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    used = sorted({r[k] for r in rows for k in ("left","right")})
    code = ["import Std", "namespace Screen"]
    for key in used:
        code.extend(compile_rule(key, packets[key], drafts[key]).splitlines()[:2])
        code.append(f"end Draft.{key}")
    for i, row in enumerate(rows):
        keys = [row["left"],row["right"]]
        fields = [list(drafts[k]["facts"].items()) for k in keys]
        symbols = list(dict.fromkeys(fields[0]+fields[1]))
        params = " ".join(f"(x{j} : {kind})" for j,(_,kind) in enumerate(symbols))
        calls = []
        for k,fs in zip(keys,fields):
            calls.append("Draft."+k+".supports "+" ".join(f"x{symbols.index(field)}" for field in fs))
        if row["both"] == "sat":
            model = json.loads(row["positive_model"])
            require(all(model[keys[0]][f]==model[keys[1]][f] for f in row["hypothetical_shared_inputs"].split()),
                    "Mismatched shared facts")
            tests = []
            for k,fs in zip(keys,fields):
                args = " ".join(str(model[k][n]).lower() for n,_ in fs)
                tests.append(f"Draft.{k}.supports {args} = true")
            code.append(f"theorem overlap{i} : "+" ∧ ".join(tests)+" := by decide +kernel")
        for mode,x,y in (("both","true","true"),("left_only","true","false"),
                         ("right_only","false","true"),("neither","false","false")):
            if row[mode]=="unsat":
                code += [f"theorem excluded{i}_{mode} {params} :",
                         f"    ¬ ({calls[0]} = {x} ∧ {calls[1]} = {y}) := by",
                         f"  unfold Draft.{keys[0]}.supports Draft.{keys[1]}.supports",
                         "  grind"]
    code.append("end Screen")
    path = dest/"Pairs.lean"
    path.write_text("\n".join(code)+"\n",encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True, timeout=420)


if __name__ == "__main__":
    output = ROOT / "build/collision"
    run(output)
    replay_pairs(output)
