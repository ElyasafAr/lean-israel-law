"""Audit a fixed set of scoped consequences over the validated contribution language."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess

import z3

from discovery_solver import translate
from interaction_screen import read_all, terms
from rule_drafts import compile_rule, expression
from validation import ROOT, require

SOURCE_COMMIT = "c2280811bf07bb966929b778f4c81ce653c7d62a"
DIRECTORY = ROOT / "contributions/consequences"
BITS = dict(duty={2}, forbid={0}, permit={1,2}, exempt={0,1},
            right={1}, deny={0}, holds={1}, excludes={0})
GROUPS = [set("duty forbid permit exempt".split()), {"right","deny"}, {"holds","excludes"}]


@dataclass(frozen=True, order=True)
class Effect:
    key: str
    mode: str
    atom: str

    @property
    def name(self):
        return f"{self.key}_{self.atom.replace('.', '__')}"


def read_catalog(drafts, folder=DIRECTORY):
    entries, links = [], []
    for path in sorted(folder.glob("*.tsv")):
        with path.open(encoding="utf-8") as f:
            rows = csv.DictReader(f, delimiter="\t")
            require(rows.fieldnames == ["key","mode","atom"], f"Unexpected columns in {path}")
            entries.extend(Effect(**row) for row in rows)
    for path in sorted(folder.glob("*-links.json")):
        links.extend(json.loads(path.read_text(encoding="utf-8")))
    by_atom = defaultdict(list)
    for e in sorted(entries):
        require(e.key in drafts and e.mode in BITS, f"Unknown key or mode {e}")
        require(re.fullmatch("[a-z][a-z0-9_]*[.][a-z][a-z0-9_]*", e.atom), f"Bad atom {e}")
        by_atom[e.atom].append(e)
    require(len({e.name for e in entries}) == len(entries), "Repeated rule and atom")
    missing = set(drafts) - {e.key for e in entries}
    require(not missing, f"Unmapped rules: {sorted(missing)[:10]}")
    for atom, group in by_atom.items():
        require(any({e.mode for e in group} <= g for g in GROUPS), f"Mixed domains: {atom}")
    seen = set()
    for edge in links:
        a,b = edge["winner"],edge["loser"]
        require(a in drafts and b in drafts and a!=b and (a,b) not in seen, f"Bad link: {edge}")
        require(edge["basis"] in ("express","candidate") and edge["reason"].strip(), "Explain priority")
        seen.add((a,b))
        matches = [atom for atom,group in by_atom.items() if {a,b} <= {e.key for e in group}]
        require(len(matches)==1, f"Link needs one common issue: {a} {b} {matches}")
        edge["atom"] = matches[0]
    return sorted(entries), by_atom, links


def stronger(group, edges):
    above = {e.key:[] for e in group}
    for link in edges:
        if link["basis"]=="express":
            above[link["loser"]].append(link["winner"])
    done = set()

    def visit(k, path):
        require(k not in path, f"Priority cycle through {k}")
        if k not in done:
            for h in above[k]:
                visit(h,path|{k})
            done.add(k)
    for k in above:
        visit(k,set())
    return above


def definition(key, d, packet, effects):
    lines = compile_rule(key,packet,d).splitlines()[:2] + [f"end Draft.{key}"]
    params = " ".join(f"(x{i} : {t})" for i,t in enumerate(d["facts"].values()))
    args = " ".join(f"x{i}" for i in range(len(d["facts"])))
    for e in effects:
        lines.append(f'def {e.name} {params} : Conclusion := ⟨"{e.atom}", .{e.mode}, Draft.{key}.supports {args}⟩')
    variables, domain, when = terms(key,d)
    solver = z3.Solver()
    solver.set(timeout=5000)
    solver.add(*domain)
    for state in (True, False):
        require(solver.check(when if state else z3.Not(when)) == z3.sat,
                f"Unreachable or unresolved trigger {key} {state}")
        model = solver.model()
        args = " ".join(str(model.eval(x,model_completion=True)).lower() for x in variables.values())
        for e in effects:
            lines.append(f"example : ({e.name} {args}).triggered = {str(state).lower()} := by decide +kernel")
    return lines


def test_group(group, drafts, links, joins, lines, results):
    """Separate input spaces unless a stated equality or condition connects them."""
    above = stronger(group,links)
    keys = [e.key for e in group]
    facts = {k+"_"+n:t for k in keys for n,t in drafts[k]["facts"].items()}
    variables = {n:(z3.Bool if t=="Bool" else z3.Int)(f"f{i}") for i,(n,t) in enumerate(facts.items())}
    solver = z3.Solver()
    solver.set(timeout=10000)
    solver.add(*(x>=0 for x in variables.values() if z3.is_int(x)))
    conds = []
    for expr in joins:
        clause,_ = expression(expr,facts)
        conds.append(clause)
        solver.add(translate(expr,facts,variables))
    require(solver.check()==z3.sat,f"Inconsistent shared facts {keys}")
    raw, texts, calls = {}, {}, {}
    for e in group:
        d = drafts[e.key]
        v = {n:variables[e.key+"_"+n] for n in d["facts"]}
        raw[e.key] = translate(d["when"],d["facts"],v)
        args = " ".join(str(x) for x in v.values())
        calls[e.key] = f"({e.name} {args})"
        texts[e.key] = f"({calls[e.key]}.triggered)"
    for k in keys:
        if any(not BITS[e.mode] & BITS[o.mode] for e in group if e.key==k for o in group):
            require(solver.check(raw[k]) == z3.sat, f"Scope rules out {k} individually")
    def live(k):
        return z3.And(raw[k],*(z3.Not(live(h)) for h in above[k]))
    def active(k):
        return f"(survives {texts[k]} ["+", ".join(active(h) for h in above[k])+"])"
    def instantiate(expr,inputs):
        return re.sub(r"\bf(\d+)\b",lambda m: str(inputs[int(m[1])]).lower(),expr)
    def check(pair, stage, args, bools):
        k,l = pair
        status = solver.check(*args)
        require(status!=z3.unknown, "Unresolved solver query")
        name = f"{stage}{len(results)}"
        if status==z3.sat:
            model = solver.model()
            values = [z3.is_true(model.eval(x,model_completion=True)) if z3.is_bool(x)
                      else model.eval(x,model_completion=True).as_long() for x in variables.values()]
            inputs = dict(zip(facts,values))
            statement = " ∧ ".join(conds+[f"conflict {calls[k]} {calls[l]} {bools[0]} {bools[1]} = true"])
            lines.append(f"theorem {name} : {instantiate(statement,values)} := by decide +kernel")
            return {key:{n:inputs[key+"_"+n] for n in drafts[key]["facts"]} for key in keys}
        out = " ∧ ".join(conds+[f"{b} = true" for b in bools])
        used = set(re.findall(r"\bf[0-9]+\b",out))
        params = " ".join(f"(f{i} : {t})" for i,t in enumerate(facts.values()) if f"f{i}" in used)
        simp = [n for e in group if e.name in out for n in (e.name, f"Draft.{e.key}.supports")]
        lines.append(f"theorem {name} {params} : ¬ ({out}) := by\n  simp only [decide_eq_true_eq, Bool.and_eq_true, Bool.not_eq_true, List.any_cons, List.any_nil, id_eq, {', '.join(simp)}, survives] <;> grind")
        return None

    for a,b in combinations(group,2):
        if BITS[a.mode] & BITS[b.mode]:
            continue
        k,l = a.key,b.key
        # Independently check feasibility of one joint decision under the two modes.
        decision = z3.Int("decision")
        consistency = z3.Solver()
        for e in (a,b):
            consistency.assert_and_track(z3.Or(*(decision==v for v in BITS[e.mode])),e.key)
        require(consistency.check()==z3.unsat,"Incorrect incompatibility classification")
        before = check((k,l),"raw",[raw[k],raw[l]],[texts[k],texts[l]])
        if before is None:
            after = None
            verdict = "exclusive"
        else:
            after = check((k,l),"effective",[live(k),live(l)],[active(k),active(l)])
            verdict = "open" if after else "blocked"
        results.append(dict(id=len(results),atom=a.atom,keys=[k,l],modes=[a.mode,b.mode],
                            verdict=verdict,raw=before,effective=after,
                            core=sorted(str(v) for v in consistency.unsat_core())))


def compare_snapshot(drafts, entries, results):
    """Check the old input and verdict sets, ignoring solver witness choices and pair IDs."""
    previous = json.loads((DIRECTORY / "previous.json").read_text(encoding="utf-8"))
    added = {k for k in drafts if k.split("L")[0] in previous["added_revisions"]}
    original = {k: d for k, d in drafts.items() if k not in added}
    digest = hashlib.sha256(json.dumps(original, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    require(len(original) == previous["drafts"] and digest == previous["digest"],
            "The previous drafts changed. Review the baseline before comparing results.")
    old = sorted([r["atom"], r["keys"], r["modes"], r["verdict"]]
                 for r in results if added.isdisjoint(r["keys"]))
    require(len(old) == previous["comparisons"] and
            hashlib.sha256(json.dumps(old).encode()).hexdigest() == previous["verdict_digest"],
            "A previous comparison changed. Review the result before publication.")
    return dict(previous=previous, rules=sorted(added), effects=sum(e.key in added for e in entries),
                pairs=[r["id"] for r in results if not added.isdisjoint(r["keys"])])


def run(dest):
    drafts,packets = read_all()
    entries, by_atom, links = read_catalog(drafts)
    digest = hashlib.sha256(json.dumps(drafts, sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(digest == (DIRECTORY/"snapshot.sha256").read_text().strip(),
            "Drafts have changed. Review the mappings, bindings and priorities before renewing snapshot.sha256.")
    joins = {}
    for path in sorted(DIRECTORY.glob("*bindings.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for atom, item in data.items():
            require(atom not in joins and item["reason"].strip(), f"Repeated or unexplained binding {atom}")
            joins[atom] = item
    require(joins.keys() <= by_atom.keys(),"Unknown binding target")
    by_key = defaultdict(list)
    for e in entries:
        by_key[e.key].append(e)
    lines = [Path(__file__).with_name("Consequences.lean").read_text(encoding="utf-8")]
    lines.append("set_option linter.unusedSimpArgs false")
    for domain in GROUPS:
        for a in sorted(domain):
            for b in sorted(domain):
                ok = str(bool(BITS[a] & BITS[b])).lower()
                lines.append(f"example : compatible .{a} .{b} = {ok} := by decide +kernel")
    records = {}
    for k,d in drafts.items():
        lines.extend(definition(k,d,packets[k],by_key[k]))
        records[k] = dict(title=packets[k]["title"],section=packets[k]["label"],effect=d["effect"],
                          when=d["when"],source=d["source"],limits=d["limits"],quote=d["quote"],conclusions=[[e.mode,e.atom] for e in by_key[k]])
    results = []
    for atom,group in sorted(by_atom.items()):
        if len(group)>1:
            test_group(group,drafts,[l for l in links if l["atom"]==atom],
                       joins.get(atom,{}).get("conditions",[]),lines,results)
    opposed = {tuple(sorted(r["keys"])) for r in results}
    for link in links:
        require(tuple(sorted([link["winner"],link["loser"]])) in opposed,
                f"Priority without opposing consequences {link}")
    require({r["atom"] for r in results} == set(joins), "Each opposing issue needs explicit scope")
    require({tuple(sorted([edge["winner"],edge["loser"]])) for edge in links} == opposed,
            "Every opposing pair needs an explicit priority assessment")
    update = compare_snapshot(drafts, entries, results)
    lines.append("end Consequences")
    dest.mkdir(parents=True,exist_ok=True)
    path = dest/"Consequences.lean"
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    summary = dict(drafts=len(drafts), effects=len(entries), issues=len(by_atom),
                   revisions=len({k.split("L")[0] for k in drafts}), modes=Counter(e.mode for e in entries),
                   priorities=Counter(x["basis"] for x in links), comparisons=len(results),
                   shared_issues=sum(len(g)>1 for g in by_atom.values()),
                   opposed_issues=len({r["atom"] for r in results}),
                   opposed_rules=len({k for r in results for k in r["keys"]}),
                   cross_revision=sum(r["keys"][0].split("L")[0]!=r["keys"][1].split("L")[0] for r in results),
                   results=Counter(r["verdict"] for r in results))
    print(json.dumps(summary,indent=2),flush=True)
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=480)
    report = dict(revision=SOURCE_COMMIT,digest=digest,summary=summary,update=update,rules=records,pairs=results,links=links,bindings=joins,
                  z3=z3.get_version_string(),lean=(ROOT/"lean-toolchain").read_text().strip())
    (dest/"audit.json").write_text(json.dumps(report,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    run(ROOT/"build/consequences")
