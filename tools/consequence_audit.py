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

TRANSLATION_COMMIT = "4fd681fe9129f130003c508e6f3f1fe84b4cdbcc"
SOURCE_COMMIT = "6526602137c7c11fd113586c817cd41b3e08dfff"
PAIR_STAGES = ("zfocus.", "zsame.", "zcross.", "zlegal.")
OVERLAP_STAGES = ('zzza.', 'zzzb.', 'zzzc.')
NEW_STAGES = ("zzalpha.", "zzbeta.", "zzgamma.", "zzdelta.") + OVERLAP_STAGES
PROJECTIONS = ("zjoin.", "xlaw.", "xplan.", "ydeep.", "zwave.") + PAIR_STAGES + NEW_STAGES
LATER = {"joins", "extended", "planextra", "deeper", "wave", "zfocus", "zsame", "zcross", "zlegal"} | {x[:-1] for x in NEW_STAGES}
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


def read_catalog(drafts, folder=DIRECTORY, historical=False):
    entries, links = [], []
    for path in sorted(folder.glob("*.tsv")):
        if historical and path.stem in LATER | {"expansion"}:
            continue
        with path.open(encoding="utf-8") as f:
            rows = csv.DictReader(f, delimiter="\t")
            require(rows.fieldnames == ["key","mode","atom"], f"Unexpected columns in {path}")
            entries.extend(Effect(**row) for row in rows)
    for path in sorted(folder.glob("*-links.json")):
        if not historical or path.name.removesuffix("-links.json") not in LATER:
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
        if link["basis"] in ("express", "statutory", "case"):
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


def constructor(e, d):
    key = e.key
    params = " ".join(f"(x{i} : {t})" for i,t in enumerate(d["facts"].values()))
    args = " ".join(f"x{i}" for i in range(len(d["facts"])))
    return f'def {e.name} {params} : Conclusion := ⟨"{e.atom}", .{e.mode}, Draft.{key}.supports {args}⟩'


def definition(key, d, packet, effects):
    lines = compile_rule(key,packet,d).splitlines()[:2] + [f"end Draft.{key}"]
    lines.extend(constructor(e,d) for e in effects)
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


def live(k, raw, above, guards=None):
    """A surviving competitor defeats the target only within the edge's scope."""
    guards = guards or {}
    return z3.And(raw[k], *(z3.Not(z3.And(guards.get((h,k), True), live(h,raw,above,guards)))
                            for h in above[k]))


def active(k, texts, above, guards=None):
    guards = guards or {}
    competitors = []
    for h in above[k]:
        term = active(h, texts, above, guards)
        if (h,k) in guards:
            term = f"({guards[h,k]} && {term})"
        competitors.append(term)
    return f"(survives {texts[k]} [" + ", ".join(competitors) + "])"


def check_scope(index, review, solver, raw, above, lines):
    """Independently vary every external assumption on the two newly reviewed edges."""
    winner = review["winner"]
    loser, = set(review["keys"]) - {winner}
    flags = list(review["scope"])
    require(flags and all(re.fullmatch("[a-z][a-zA-Z0-9]+", f) for f in flags), "Bad scope flags")
    require(not above[winner] and above[loser] == [winner], "Expected one direct competitor")
    bits = [z3.Bool(f) for f in flags]
    scope = z3.And(*bits)
    gates = {(winner,loser):scope}
    both = z3.And(live(winner,raw,above,gates), live(loser,raw,above,gates))
    require(solver.check(both != z3.And(raw[winner],raw[loser],z3.Not(scope))) == z3.unsat,
            "Incorrect conditional priority")
    require(solver.check(scope, both) == z3.unsat, "Priority failed in scope")
    for i in range(len(bits)):
        require(solver.check(both, *(z3.Not(b) if j == i else b for j,b in enumerate(bits))) == z3.sat,
                f"Unreachable counterfactual for {flags[i]}")
    if loser == "R3098661L7956":
        minimum, extra = z3.Ints("minimum extra")
        gross = z3.If(minimum >= extra, minimum, extra)
        payable = z3.If(live(loser,raw,above,gates), gross, 0)
        require(solver.check(scope, raw[loser], minimum > 0, extra >= 0,
                             z3.Or(gross < minimum, gross < extra,
                                   payable != z3.If(raw[winner],0,gross))) == z3.unsat,
                "Gross fee or exemption mismatch")
    args = " ".join(flags)
    lines.append(f"def within{index} ({args} : Bool) : Bool := " + " && ".join(flags))
    gate = f"(within{index} {args})"
    guards = {(winner,loser):gate}
    names = {winner:"strong", loser:"weak"}
    a, b = (active(k,names,above,guards) for k in (winner,loser))
    lines.append(f"theorem scope{index} (strong weak {args} : Bool) : "
                 f"({a} && {b}) = (strong && weak && !{gate}) := by "
                 "cases strong <;> cases weak <;> simp [survives]")


def test_group(group, drafts, links, joins, lines, results, reviews=None):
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
    def survives(k):
        return live(k,raw,above)
    def proof(k):
        return active(k,texts,above)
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
        review = (reviews or {}).get((k,l), {})
        index = len(results)
        before = check((k,l),"raw",[raw[k],raw[l]],[texts[k],texts[l]])
        if before is None:
            after = None
            verdict = "exclusive"
        elif "projection" in review:
            # Retain the original challenge and prove compatibility on distinct decisions.
            projected = Effect(**review["projection"])
            require(projected.key == l and projected.atom != a.atom, "Wrong scope projection")
            choices = [z3.Int("decision_" + e.atom) for e in (a, projected)]
            require(solver.check(survives(k), survives(l),
                                 *(z3.Or(*(x == v for v in BITS[e.mode]))
                                   for x,e in zip(choices, (a, projected)))) == z3.sat,
                    "Projected decisions must coexist")
            values = [solver.model().eval(x).as_long() for x in choices]
            new_call = calls[l].replace(b.name, projected.name)
            witness = [before[key][n] for key in keys for n in drafts[key]["facts"]]
            statement = " ∧ ".join(conds + [f"{call}.triggered = true ∧ accepts {call}.mode {v} = true"
                                           for call,v in zip((calls[k], new_call), values)])
            lines.append(f"theorem joint{index} : {instantiate(statement,witness)} := by decide +kernel")
            lines.append(f'theorem effective{index} (x y : Bool) : conflict '
                         f'⟨"{a.atom}", .{a.mode}, x⟩ ⟨"{projected.atom}", .{projected.mode}, y⟩ x y = false '
                         ':= by cases x <;> cases y <;> decide +kernel')
            after, verdict = None, "separate"
        else:
            after = check((k,l),"effective",[survives(k),survives(l)],[proof(k),proof(l)])
            verdict = "open" if after else "blocked"
        if review.get("treatment") == "guard" or (before is None and a.atom.startswith(PAIR_STAGES + NEW_STAGES)):
            for side, key in enumerate((k,l)):
                require(solver.check(raw[key]) == z3.sat, "Unreachable guard control")
                model = solver.model()
                values = [str(model.eval(x,model_completion=True)) for x in variables.values()]
                statement = " ∧ ".join(conds + [f"{texts[key]} = true"])
                lines.append(f"theorem reachable{index}_{side} : {instantiate(statement,values)} := by decide +kernel")
        if "scope" in review:
            check_scope(index,review,solver,raw,above,lines)
        if "winner" in review and before is not None:
            winner = review["winner"]
            loser = l if k == winner else k
            # Exclude vacuous priorities. Both must survive in the appropriate cases.
            for label, args, goals in [
                ("override", [raw[loser],survives(winner)], [texts[loser],proof(winner)]),
                ("control", [survives(loser),z3.Not(raw[winner])], [proof(loser),f"(!{texts[winner]})"])
            ]:
                if "scope" in review:
                    # Fix a meaningful control, e.g. timely notice without actual knowledge.
                    for expr in review[label]:
                        args.append(translate(expr,facts,variables))
                        goals.append("decide (" + expression(expr,facts)[0] + ")")
                require(solver.check(*args) == z3.sat, f"Missing {label} witness {k} {l}")
                model = solver.model()
                inputs = [str(model.eval(x,model_completion=True)) for x in variables.values()]
                statement = " ∧ ".join(conds + [f"{goal} = true" for goal in goals])
                lines.append(f"theorem {label}{index} : {instantiate(statement,inputs)} := by decide +kernel")
        results.append(dict(id=len(results),atom=a.atom,keys=[k,l],modes=[a.mode,b.mode],
                            verdict=verdict,raw=before,effective=after,
                            core=sorted(str(v) for v in consistency.unsat_core())))


def compare_snapshot(drafts, entries, results):
    """Check the old input and verdict sets, ignoring solver witness choices and pair IDs."""
    previous = json.loads((DIRECTORY / "previous.json").read_text(encoding="utf-8"))
    added = {k for k in drafts if k.split("L")[0] in previous["added_revisions"]}
    original = {k: d for k, d in drafts.items() if k not in added}
    # Restore only the changed inputs to authenticate the historical snapshot.
    # The comparison below still uses the verdicts from the live, corrected rules.
    baseline = json.loads((ROOT / "contributions/translation/baseline.json").read_text(encoding="utf-8"))
    require(baseline.keys() <= drafts.keys(), "Unknown historical draft")
    original.update({k: d for k, d in baseline.items() if k in original})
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


def apply_review(original, links, joins, filename="review.json"):
    reviews = {}
    pending = {tuple(p["keys"]):p for p in original if p["verdict"] == "open"}
    for item in json.loads((DIRECTORY/filename).read_text(encoding="utf-8")):
        keys = tuple(item["keys"])
        require(keys in pending and keys not in reviews, f"Unexpected review {keys}")
        require(all(item[field].strip() for field in ("title","analysis","case","recommendation","he"))
                and len(item["sources"]) >= 2 and all(s["label"] and s["url"].startswith("https://")
                                                      for s in item["sources"]), "Missing evidence")
        kind = item["treatment"]
        require(kind in ("statutory","case","guard","separate","open")
                and ("winner" in item) == (kind in ("statutory","case"))
                and ("projection" in item) == (kind == "separate")
                and (kind != "guard" or item.get("condition")), "Invalid review action")
        edge = next(e for e in links if {e["winner"],e["loser"]} == set(keys))
        require(edge["basis"] == "candidate", "Already prioritized")
        if "winner" in item:
            require(item["winner"] == edge["winner"], "Reversed priority")
            edge.update(basis=kind, reason=item["recommendation"])
        if filename == "scope.json":
            require(kind in ("case","statutory") and item["scope"] and item["history"]
                    and item["control"] and item["override"], "Incomplete scoped review")
            edge["scope"] = item["scope"]
        if "condition" in item:
            binding = joins[edge["atom"]]
            binding["conditions"].append(item["condition"])
            binding["reason"] += " " + item["recommendation"]
        reviews[keys] = item
    require(reviews.keys() == pending.keys(), "Review all baseline conflicts")
    for keys, review in reviews.items():
        if "projection" in review:
            projection = review["projection"]
            require(all(reviews.get(tuple(pair["keys"]), {}).get("projection") == projection
                        for pair in original if projection["key"] in pair["keys"]
                        and pair["atom"] == pending[keys]["atom"]), "Incomplete projection")
    return reviews


def limit_checks(drafts, by_key, lines):
    """The predicate detects an overrun even though the effect text describes the allowance."""
    for key, limit in (("R3099039L1083",120), ("R3102746L2463",6)):
        draft = drafts[key]
        require(any(e.mode=="excludes" and not e.atom.startswith(PROJECTIONS)
                    for e in by_key[key]), "Review overrun classification")
        enabled, n = z3.Bool("enabled"), z3.Int("n")
        trigger = translate(draft["when"], draft["facts"], dict(zip(draft["facts"],[enabled,n])))
        solver = z3.Solver()
        solver.add(n >= 0)
        require(solver.check(trigger, n == limit+1) == z3.sat and
                solver.check(trigger != z3.And(enabled, n > limit)) == z3.unsat,
                "Overrun predicate changed")
        lines.append(f"""theorem overrun_{key} (enabled : Bool) (n : Nat) :
    Draft.{key}.supports enabled n = true ↔ (enabled = true ∧ {limit} < n) := by
  simp [Draft.{key}.supports]""")


def transition_check(drafts, lines):
    a, b = "R3079192L360", "R3079192L369"
    date = z3.Int("date")
    facts = dict(breiratMishpatOffence=True, listedInSchedule1=True,
                 injuryOrDamageAccidentLinked=False, regulation54Violation=False,
                 scheduleFineNis=750, offenceYmd=date)

    def trigger(key):
        draft = drafts[key]
        return translate(draft["when"], draft["facts"], {k:facts[k] for k in draft["facts"]})

    solver = z3.Solver()
    solver.add(20260801 <= date, date <= 20260831, z3.Not(trigger(a)), z3.Not(trigger(b)))
    require(solver.check() == z3.sat and solver.model()[date].as_long() == 20260808,
            "Transition witness changed")
    require(solver.check(date != 20260808) == z3.unsat, "Unexpected second gap")
    lines.append(f"""
theorem transition_gap (date : Nat) :
  (Draft.{a}.supports true false false 750 date = false ∧
   Draft.{b}.supports true true false false 750 date = false) ↔
  date = 20260808 := by
  simp [Draft.{a}.supports, Draft.{b}.supports]
  omega
""")


def historical_drafts(drafts):
    import expansion_catalog
    keys = {line.split("\t")[0] for name in expansion_catalog.BASE
            for line in (DIRECTORY / f"{name}.tsv").read_text().splitlines()[1:]}
    from translation_history import restore
    snapshot = restore({k:d for k,d in drafts.items() if k in keys})
    digest = hashlib.sha256(json.dumps(snapshot, sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(digest == (DIRECTORY/"snapshot.sha256").read_text().strip(), "Changed translation snapshot")
    return snapshot


def run(dest):
    drafts,packets = read_all()
    entries, by_atom, links = read_catalog(drafts)
    digest = hashlib.sha256(json.dumps(drafts, sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(digest == (DIRECTORY/"expanded.sha256").read_text().strip(),
            "Review the expanded mappings, bindings and priorities before renewing expanded.sha256.")
    from revision_screen import restore
    changes = json.loads((DIRECTORY/"wave.json").read_bytes())
    prior_corpus = restore(drafts, changes)
    touched = set(changes["added"]).union(changes["revised"])
    previous = historical_drafts(drafts)
    batch = json.loads((DIRECTORY/"batch.json").read_text())
    additions = sorted(drafts.keys() - previous.keys())
    require(set(batch["added"] + batch["modified"] + batch["repairs"]) <= set(additions), "Unknown batch key")
    shared = {atom for atom in by_atom if atom.startswith(PROJECTIONS)}
    require(all(len(by_atom[a]) == 2 for a in shared), "Expected two-party expansion issues")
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
    import expansion_catalog
    records = {}
    for k,d in drafts.items():
        lines.extend(definition(k,d,packets[k],by_key[k]))
        records[k] = dict(title=packets[k]["title"],section=packets[k]["label"],effect=d["effect"],
                          when=d["when"],source=d["source"],limits=d["limits"],quote=d["quote"],conclusions=[[e.mode,e.atom] for e in by_key[k]])
        if k not in previous:
            mode, atom, basis = expansion_catalog.project(k, d["effect"])
            require(Effect(k, mode, atom) in by_key[k], f"Stale local mapping {k}")
            records[k]["basis"] = basis
    def scan(reviews=None):
        pairs = []
        for atom,group in sorted(by_atom.items()):
            if len(group)>1 and atom not in shared:
                test_group(group,drafts,[l for l in links if l["atom"]==atom],
                           joins.get(atom,{}).get("conditions",[]),lines,pairs,reviews)
        return pairs

    lines.append("namespace Original")
    original = scan()
    lines.append("end Original")
    update = compare_snapshot(previous, [e for e in entries if e.key in previous and e.atom not in shared], original)
    reviews = apply_review(original, links, joins)
    projections = {Effect(**r["projection"]) for r in reviews.values() if "projection" in r}
    for e in sorted(projections):
        require(e.atom not in by_atom and e.mode in BITS, "Invalid projection")
        # The draft is already defined. Only emit the revised conclusion constructor.
        lines.append(constructor(e, drafts[e.key]))
    lines.append("namespace FirstReview")
    first = scan(reviews)
    lines.append("end FirstReview")
    scoped = apply_review(first, links, joins, "scope.json")
    reviews.update(scoped)
    results = scan(reviews)
    for old,pair in zip(first,results):
        if tuple(pair["keys"]) in scoped:
            pair["firstWitness"] = old["effective"]
        else:
            require(old["verdict"] == pair["verdict"], "Change outside follow-up review")
    require(len(original) == len(results), "Lost comparison")
    for before, pair in zip(original, results):
        require(before["keys"] == pair["keys"] and before["atom"] == pair["atom"], "Changed pairing")
        review = reviews.get(tuple(pair["keys"]))
        if review:
            pair["review"] = review
            pair["original"] = before["effective"]
            expected = {"guard":"exclusive", "separate":"separate", "open":"open"}.get(review["treatment"],"blocked")
            require(pair["verdict"] == expected, f"Unexpected review result {pair['id']}")
        else:
            require(before["verdict"] == pair["verdict"], f"Unreviewed change {pair['id']}")
    # Append after the historical stages, preserving theorem names and review IDs.
    start = len(results)
    for atom in sorted(shared, key=lambda a:(next(i for i,prefix in enumerate(PROJECTIONS) if a.startswith(prefix)),a)):
        group = sorted(by_atom[atom])
        edge, = [l for l in links if l["atom"] == atom]
        controls = {}
        if edge["basis"] == "express":
            controls[tuple(e.key for e in group)] = {"winner": edge["winner"]}
        test_group(group,drafts,[edge],joins[atom]["conditions"],lines,results,controls)
        require(len(results) > start and results[-1]["atom"] == atom, "Non-opposing expansion")
    prior = [p for p in results[start:] if p["atom"].startswith("zjoin.")]
    expansion = dict(rules=additions, batch=batch, previous=len(previous),
                     pairs=[p["id"] for p in prior],
                     results=Counter(p["verdict"] for p in prior))
    deep = [p for p in results if p["atom"].startswith("ydeep.")]
    latest = [p for p in results if p["atom"].startswith("zwave.")]
    examined = [p for p in results if p["atom"].startswith(PAIR_STAGES + NEW_STAGES)]
    cut = len(results)-len(deep)-len(latest)-len(examined)
    new = results[start+len(prior):cut]
    earlier = {k for p in results[:start+len(prior)] for k in p["keys"]}
    reached = {k for p in new for k in p["keys"]}
    extension = dict(pairs=[p["id"] for p in new],previous=len(earlier),
                     additional=len(reached-earlier), touched=len(reached),
                     results=Counter((p["verdict"] for p in new), open=0))
    previous_keys = {k for p in results[:cut] for k in p["keys"]}
    subjects = prior_corpus.keys() - previous_keys
    require(len(subjects) == 6950 and cut == 606, "Changed follow-up cohort")
    require(all(subjects.intersection(p["keys"]) for p in deep), "Expected a previously unmatched draft")
    reached = subjects.intersection(k for p in deep for k in p["keys"])
    followup = dict(pairs=[p["id"] for p in deep], previous=len(previous_keys),
                    investigated=len(subjects), additional=len(reached), remaining=len(subjects-reached),
                    results=Counter((p["verdict"] for p in deep),open=0))
    for k in subjects:
        records[k]["followup"] = "mapped" if k in reached else "unmatched"
    existing = results[:cut+len(deep)]
    require(len(existing)==869 and all(touched.intersection(p["keys"]) for p in latest),
            "Unexpected comparison scope")
    prior_keys = {k for p in existing for k in p["keys"]}
    wave_keys = {k for p in latest for k in p["keys"]}
    mapped = prior_keys | wave_keys
    wave = dict(previous=changes["previous"], previousDigest=changes["previousDigest"],
                added=changes["added"], revised=sorted(changes["revised"]),
                pairs=[p["id"] for p in latest],
                replayed=[p["id"] for p in existing if touched.intersection(p["keys"])],
                previousCoverage=len(prior_keys), additional=len(wave_keys-prior_keys),
                mappedAdded=len(mapped.intersection(changes["added"])),
                mappedRevised=len(mapped.intersection(changes["revised"])),
                results=Counter((p["verdict"] for p in latest),open=0))
    require(len(existing)+len(latest)==1156 and len(mapped)==1176,"Pre-review baseline drift")
    mapped.update(k for p in examined for k in p["keys"])
    before = {k for p in results[:1179] for k in p["keys"]}
    added_pairs = results[1179:1320]
    second_keys = before | {k for p in added_pairs for k in p["keys"]}
    require(len(second_keys) == 1366 and all(p["atom"].startswith(OVERLAP_STAGES) for p in results[1320:]),
            "Unexpected overlap stage")
    require(len(before)==1214 and len(drafts)-len(before)==9425, "Unmatched cohort drift")
    require(all(p["atom"].startswith(NEW_STAGES) and set(p["keys"])-before for p in added_pairs),
            "All additional comparisons must involve a previously unmatched draft")
    unmatched = dict(pairs=[p["id"] for p in added_pairs], investigated=len(drafts)-len(before),
                     previous=len(before), additional=len(second_keys-before), remaining=len(drafts)-len(second_keys),
                     results=Counter((p["verdict"] for p in added_pairs),open=0,blocked=0,exclusive=0))
    for k in touched:
        records[k]["change"] = "revised" if k in changes["revised"] else "added"
        records[k]["priorityAssessment"] = "compared" if k in mapped else "no_opposing_mapping"
    transition_check(drafts, lines)
    limit_checks(drafts, by_key, lines)
    opposed = {tuple(sorted(r["keys"])) for r in results}
    require(len(opposed) == len(results), "Ambiguous pair permalink")
    for link in links:
        require(tuple(sorted([link["winner"],link["loser"]])) in opposed,
                f"Priority without opposing consequences {link}")
    require({r["atom"] for r in results} == set(joins), "Each opposing issue needs explicit scope")
    require({tuple(sorted([edge["winner"],edge["loser"]])) for edge in links} == opposed,
            "Every opposing pair needs an explicit priority assessment")
    lines.append(Path(__file__).with_name("ScopeChecks.lean.in").read_text(encoding="utf-8"))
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
                   vectors=sum(2**len(by_atom[a]) for a in joins),
                   baseline=Counter(p["verdict"] for p in original),
                   firstReview=Counter(p["verdict"] for p in first),
                   reviews=Counter(r["treatment"] for r in reviews.values()),
                   results=Counter((r["verdict"] for r in results), open=0))
    print(json.dumps(summary,indent=2),flush=True)
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=1800)
    report = dict(revision=SOURCE_COMMIT,digest=digest,summary=summary,unmatched=unmatched,wave=wave,extension=extension,followup=followup,expansion=expansion,update=update,rules=records,pairs=results,links=links,bindings=joins,
                  z3=z3.get_version_string(),lean=(ROOT/"lean-toolchain").read_text().strip())
    (dest/"audit.json").write_text(json.dumps(report,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    run(ROOT/"build/consequences")
