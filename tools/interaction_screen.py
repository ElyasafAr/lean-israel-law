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
    # Thousands of drafts use a generic scope flag. Reuse a pair of witnesses
    # at the same flag value ONLY when no second input is shared.
    flag = ("otherArrangement", "Bool")
    factors = {}
    for key in index[flag]:
        variables, domain, when = formulas[key]
        solver = z3.Solver()
        solver.set(timeout=5000)
        solver.add(*domain, z3.Not(variables[flag[0]]))
        models = []
        for outcome in (True, False):
            if solver.check(when == outcome) != z3.sat:
                break  # Fall back to four full queries for all its pairs.
            model = solver.model()
            models.append({n: z3.is_true(model.eval(v, model_completion=True)) if z3.is_bool(v)
                           else model.eval(v, model_completion=True).as_long() for n,v in variables.items()})
        if len(models) == 2:
            factors[key] = models
    (dest/"factors.json").write_text(json.dumps(dict(shared=flag, witnesses=factors))+"\n")
    edges = defaultdict(list)
    factored = factored_cross = 0
    for (field, kind), keys in index.items():
        if (field, kind) == flag:
            continue
        for pair in combinations(keys, 2):
            edges[pair].append(field)
    for pair in combinations(index[flag], 2):
        a,b = pair
        if pair not in edges and a in factors and b in factors:
            factored += 1
            factored_cross += a.split("L")[0] != b.split("L")[0]
        else:
            edges[pair].append(flag[0])
    count, cross = Counter(), Counter()
    count["sat/sat/sat/sat"] = factored
    cross["sat/sat/sat/sat"] = factored_cross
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
                  total_pairs=total,independent_by_name=total-len(edges)-factored,shared_pairs=len(edges)+factored,
                  factored_pairs=factored, direct_pairs=len(edges),
                  cross_revision_shared=sum(cross.values()),patterns=count,cross_patterns=cross)
    (dest / "screen.json").write_text(json.dumps(report,indent=2)+"\n")
    (dest / "restrictions.json").write_text(json.dumps(checks,indent=2)+"\n")
    print(json.dumps(report,indent=2))


def replay_pairs(dest):
    """Replay each positive intersection and prove every excluded combination."""
    drafts, packets = read_all()
    with (dest / "pairs.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    factors = json.loads((dest/"factors.json").read_text())
    flag, kind = factors["shared"]
    models = factors["witnesses"]
    used = sorted({r[k] for r in rows for k in ("left","right")} | models.keys())
    code = ["import Std", "namespace Screen"]
    for key in used:
        code.extend(compile_rule(key, packets[key], drafts[key]).splitlines()[:2])
        code.append(f"end Draft.{key}")
    # With the common flag fixed false, arbitrary outcomes for the two
    # predicates can be combined. All other variables are independent.
    for key, (positive,negative) in models.items():
        require(drafts[key]["facts"][flag] == kind == "Bool" and
                positive[flag] is negative[flag] is False, "Invalid shared witness")
        for values, outcome in ((positive,"true"), (negative,"false")):
            args = " ".join(str(values[n]).lower() for n in drafts[key]["facts"])
            code.append(f"theorem factor_{key}_{outcome} : Draft.{key}.supports {args} = {outcome} := by decide +kernel")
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
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True, timeout=1800)


if __name__ == "__main__":
    output = ROOT / "build/collision"
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision")
    run(output, revision=parser.parse_args().revision)
    replay_pairs(output)
