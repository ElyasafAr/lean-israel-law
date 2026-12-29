"""Re-test the selected pairs after removing all name-based equalities.

The test asks for *unequal values*, not just unconstrained variables. Equal
values are not evidence that two variables describe the same event.
"""
from collections import Counter
import json
import subprocess

import z3

from consequence_audit import BITS, DIRECTORY
from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require


def cohort(candidates, previous):
    covered = {k for p in previous for k in p["keys"]}
    require(len(previous) == 1156 and len(covered) == 1176, "Review baseline changed")
    return {p["proof"]: p for p in candidates
            if p["links"] and p["opposing"] and p["models"]["11"] is not None
            and set(p["keys"]) - covered}


def literal(v):
    return str(v).lower()


def countercheck(row, drafts, parsed, code):
    a, b = keys = row["keys"]
    number = row["proof"]
    x, dx, p = parsed[a]
    y, dy, q = parsed[b]
    solver = z3.Solver()
    solver.set(timeout=5000)
    solver.add(*dx, *dy)
    links = row["links"]
    same = z3.And(*(x[n] == y[m] for n, m in links))
    require(solver.check(p, q, same) == z3.sat, f"Lost overlap {number}")
    # Every pair has two independent decisions but no single decision
    # satisfying both candidate modes. An actual legal opposition needs more.
    left, right = z3.Ints("leftDecision rightDecision")
    tests = []
    for lmode, rmode in row["opposing"]:
        outcomes = [z3.Or(*(v == i for i in BITS[t])) for v, t in ((left, lmode), (right, rmode))]
        require(solver.check(*outcomes, left == right) == z3.unsat, "Modes no longer oppose")
        require(solver.check(*outcomes) == z3.sat, "Separate decisions impossible")
        model = solver.model()
        tests += [f"compatible .{lmode} .{rmode} = false",
                  f"accepts .{lmode} {model[left]} = true", f"accepts .{rmode} {model[right]} = true"]
    code.append(f"theorem modes{number} : " + " ∧ ".join(tests) + " := by decide +kernel")

    def witness(name, m, outcomes):
        values = {k: {n: literal(m.eval(v, model_completion=True)) for n,v in parsed[k][0].items()}
                  for k in keys}
        tests = []
        for k, state in zip(keys, outcomes):
            args = " ".join(values[k][n] for n in drafts[k]["facts"])
            tests.append(f"Draft.{k}.supports {args} = {literal(state)}")
        changed = [i for i,(n,t) in enumerate(links) if values[a][n] != values[b][t]]
        require(changed, "Expected a changed input")
        for i in changed:
            n,t = links[i]
            tests.append(f"({values[a][n]} : {drafts[a]['facts'][n]}) ≠ {values[b][t]}")
        code.append(f"theorem {name}{number} : " + " ∧ ".join(tests) + " := by decide +kernel")
        return {k:{n:json.loads(v) for n,v in values[k].items()} for k in keys}

    status = solver.check(p, q, z3.Not(same))
    require(status != z3.unknown, f"Unknown value test {number}")
    distinct = None
    if status == z3.sat:
        distinct = witness("different", solver.model(), (True,True))
    else:
        arg, names, calls = [], {}, []
        for k in keys:
            params = []
            for n, kind in drafts[k]["facts"].items():
                v = names[k,n] = f"f{len(names)}"
                arg.append(f"({v} : {kind})")
                params.append(v)
            calls.append(f"Draft.{k}.supports " + " ".join(params) + " = true")
        eq = " ∧ ".join(f"{names[a,n]} = {names[b,m]}" for n,m in links)
        code.append(f"theorem equal{number} {' '.join(arg)} : {calls[0]} → {calls[1]} → {eq} := by\n"
                    f"  unfold Draft.{a}.supports Draft.{b}.supports\n  grind")
    # Audit every implication induced by binding the proposed names.
    independent = {}
    for bits, model in row["models"].items():
        if model is not None:
            continue
        states = [bit == '1' for bit in bits]
        require(solver.check(p == states[0], q == states[1]) == z3.sat, "Control missing")
        independent[bits] = witness("release"+bits+"_", solver.model(), states)
    return dict(different=distinct, released=independent)


def sensitivity(parsed, code):
    """The two readings below are assumptions, never automatic priorities."""
    a, da, p = parsed["R2966242L58"]
    b, db, q = parsed["R2966242L61"]
    s = z3.Solver()
    s.add(*da, *db, a["agreedAdvances"] == b["agreedAdvances"], p, q)
    require(s.check(b["jobDays"] == 15, b["agreedAdvances"] == 2) == z3.sat and
            s.check(z3.Or(a["employedWholeMonth"], z3.Not(a["hourDayWeekOrOutput"]),
                          z3.Not(b["specificJob"]))) == z3.unsat, "Wage sensitivity changed")
    a, da, p = parsed["R3039498L489"]
    b, db, q = parsed["R3099043L289"]
    s = z3.Solver()
    s.add(*da, *db, p, b["noticeSent"], b["consumerTransaction"],
          z3.Not(b["excludedBySec39"]), b["dealerClaimsUnpaid"], z3.Not(b["annualStatement"]))
    test = z3.And(b["collectionAction"], b["actionDay"] <= b["noticeDay"]+14)
    require(s.check(q != test) == z3.unsat and
            s.check(q, b["actionDay"] == b["noticeDay"]+14) == z3.sat and
            s.check(b["collectionAction"], z3.Not(q), b["actionDay"] == b["noticeDay"]+15) == z3.sat,
            "Credit request sensitivity changed")
    code.append("""
theorem wageExample6061 :
    Draft.R2966242L58.supports true false false false 2 = true ∧
    Draft.R2966242L61.supports true 15 2 = true := by decide +kernel

theorem wageScope6061 (basis other stopped whole job : Bool) (days advances : Nat) :
    Draft.R2966242L58.supports basis other stopped whole advances = true →
    Draft.R2966242L61.supports job days advances = true →
    basis = true ∧ job = true ∧ whole = false ∧ advances > 1 := by
  unfold Draft.R2966242L58.supports Draft.R2966242L61.supports
  grind

-- Assume both notices have separately been given and the version of §37 applies.
theorem creditScope30325 (collection : Bool) (sent day : Nat) :
    (Draft.R3039498L489.supports true true true false = true ∧
     Draft.R3099043L289.supports true false true collection false true sent day = true) ↔
    collection = true ∧ day ≤ sent + 14 := by
  simp [Draft.R3039498L489.supports, Draft.R3099043L289.supports]
""")


def legal_checks(parsed, code):
    """Test narrow legal readings separately from the original name-matching screen."""
    a, da, ordinary = parsed["R2966242L58"]
    b, db, completion = parsed["R2966242L61"]
    n = b["agreedAdvances"]
    s = z3.Solver()
    s.add(*da, *db, b["specificJob"], b["jobDays"] > 14, b["jobDays"] < 28,
          a["agreedAdvances"] == n, z3.Not(a["otherDateAgreed"]),
          z3.Not(a["stoppedBeingEmployed"]), z3.Not(a["employedWholeMonth"]))
    # Original consideration is for one job. The only route into §10 in
    # this scenario is the second sentence of §11. One advance is left open.
    basis = a["hourDayWeekOrOutput"] == (n == 0)
    require(s.check(basis, n != 1, z3.Or(ordinary != (n == 0), completion != (n >= 2))) == z3.unsat,
            "Unexpected wage route")
    require(s.check(basis, b["jobDays"] == 15, n == 0, ordinary, z3.Not(completion)) == z3.sat and
            s.check(basis, b["jobDays"] == 15, n == 2, completion, z3.Not(ordinary)) == z3.sat and
            s.check(b["jobDays"] == 15, n == 2, ordinary, completion) == z3.sat,
            "Missing wage branch or unbound control")
    # Interpretation Law §§1,5 are a sensitivity test, not a change to §11.
    x, _, defaults = parsed["R2934042L12"]
    y, _, plural = parsed["R2934042L58"]
    blocked = z3.Or(x["overridingProvision"], x["contextConflict"])
    s.add(n == 1, b["jobDays"] == 15, x["enactment"], z3.Not(x["administrativeDirection"]),
          y["defaultsApply"] == defaults, z3.Not(y["singularWording"]), z3.Not(y["pluralReferent"]))
    require(s.check(completion) == z3.unsat and s.check(plural == blocked) == z3.unsat and
            s.check(plural) == z3.sat and s.check(z3.Not(plural)) == z3.sat,
            "Single-advance interpretation controls failed")
    paid, d10, d11 = z3.Ints("paid d10 d11")
    bound = z3.If(d10 <= d11, d10, d11)
    s = z3.Solver()
    s.add(paid >= 0, d10 >= 0, d11 >= 0)
    require(s.check((paid <= bound) != z3.And(paid <= d10, paid <= d11)) == z3.unsat and
            s.check(paid == bound, z3.Or(paid > d10, paid > d11)) == z3.unsat,
            "Early payment sensitivity failed")

    # Day keys are ordered YYYYMMDD values. Do not use them as elapsed days.
    # §77 gives six calendar months from 26 July 2026. Neither §30 nor §73
    # is among the deferred exceptions. The 2025 order replaces the 2025 date.
    _, da, request = parsed["R3039498L489"]
    notice, db, collection = parsed["R3099043L289"]
    date = z3.Int("requestDate")
    starts, ends = 20270412, 20270126
    s = z3.Solver()
    s.add(*da, *db, date >= 0)
    require(s.check(date >= starts, date < ends) == z3.unsat and
            s.check(request, date >= starts, date < ends) == z3.unsat,
            "Section 37 has a possible in-force day")
    # Vary each date separately. These counterfactuals are not dates of legal operation.
    s.add(notice["noticeSent"], notice["noticeDay"] == 0, notice["actionDay"] == 14)
    require(s.check(request, collection, date == starts, date < 20270413) == z3.sat and
            s.check(request, collection, date == 20270125, date >= 20250412, date < ends) == z3.sat,
            "Missing credit timing controls")
    code.append("""
-- One fixed-price job, entirely within a partial month of employment.
-- The basis flag represents deemed output pay, not a second compensation term.
theorem wageRoutes6061 (days n : Nat) (lo : 14 < days) (_hi : days < 28) (_scope : n ≠ 1) :
    (Draft.R2966242L58.supports (decide (n = 0)) false false false n = true ↔ n = 0) ∧
    (Draft.R2966242L61.supports true days n = true ↔ 2 ≤ n) ∧
    (n = 0 ∨ 2 ≤ n) := by
  simp [Draft.R2966242L58.supports, Draft.R2966242L61.supports, lo]
  omega

theorem wageControls6061 :
    Draft.R2966242L58.supports true false false false 0 = true ∧
    Draft.R2966242L61.supports true 15 0 = false ∧
    Draft.R2966242L58.supports false false false false 2 = false ∧
    Draft.R2966242L61.supports true 15 2 = true := by decide +kernel

-- One advance fails the sufficient draft test. Check the distinct question
-- whether the Interpretation Law allows reading a plural as including one.
theorem singleAdvance6061 (contrary context : Bool) :
    Draft.R2966242L61.supports true 15 1 = false ∧
    (Draft.R2934042L58.supports (Draft.R2934042L12.supports true false contrary context)
      false false = true ↔ contrary = false ∧ context = false) := by
  cases contrary <;> cases context <;> decide +kernel

-- Only if both obligations are upper bounds for the same payable amount.
theorem wageDeadlines6061 (paid d10 d11 : Nat) :
    (paid ≤ min d10 d11 ↔ paid ≤ d10 ∧ paid ≤ d11) ∧
    (min d10 d11 ≤ d10 ∧ min d10 d11 ≤ d11) := by omega

def datedRequest30325 (startDate repealDate day : Nat) (company late notice exempt : Bool) : Bool :=
  decide (startDate ≤ day ∧ day < repealDate) &&
  Draft.R3039498L489.supports company late notice exempt

theorem creditWindow30325 (day : Nat) : ¬ (20270412 ≤ day ∧ day < 20270126) := by omega

theorem creditUnavailable30325 (day : Nat) (company late notice exempt : Bool) :
    datedRequest30325 20270412 20270126 day company late notice exempt = false := by
  simp [datedRequest30325, creditWindow30325]

-- Both original predicates can hold if the date restrictions are relaxed.
-- Consumer notice and credit notice are independent. The consumer clock uses
-- relative days, with notice at day 0 and the hypothetical action on day 14.
theorem creditControls30325 :
    Draft.R3099043L289.supports true false true true false true 0 14 = true ∧
    datedRequest30325 20250412 20270126 20270125 true true true false = true ∧
    datedRequest30325 20270412 20270413 20270412 true true true false = true ∧
    datedRequest30325 20270412 20270126 20270125 true true true false = false ∧
    datedRequest30325 20270412 20270126 20270126 true true true false = false ∧
    datedRequest30325 20270412 20270126 20270412 true true true false = false := by decide +kernel
""")


def verify(queue, destination):
    drafts, packets = read_all()
    code = [(ROOT/"tools/Consequences.lean").read_text(), "namespace PairReview"]
    parsed = {}
    for key in sorted({k for p in queue.values() for k in p["keys"]} | {"R2934042L12","R2934042L58"}):
        parsed[key] = terms(key, drafts[key])
        code.extend(compile_rule(key, packets[key], drafts[key]).splitlines()[:2])
        code.append(f"end Draft.{key}")
    results = {i:countercheck(row, drafts, parsed, code) for i,row in queue.items()}
    sensitivity(parsed, code)
    legal_checks(parsed, code)
    code.append("end PairReview\nend Consequences")
    destination.mkdir(exist_ok=True, parents=True)
    path = destination/"PairReview.lean"
    path.write_text("\n".join(code)+"\n",encoding="utf-8")
    print("Value controls",Counter(r["different"] is not None for r in results.values()),flush=True)
    subprocess.run(["lean","-DwarningAsError=true",str(path)], cwd=ROOT,check=True,timeout=600)
    return results


def integrate(payload, candidates, refs, destination):
    baseline = payload["pairs"][:1156]
    covered = {k for p in baseline for k in p["keys"]}
    queue = cohort(candidates["pairs"], baseline)
    notes = json.loads((DIRECTORY / "candidate-review.json").read_text(encoding="utf-8"))
    require(len(queue) == 1338 and set(notes) == set(map(str, queue)), "Review cohort drift")
    cited = {tuple(sorted(p["keys"])) for p in refs["pairs"]}
    added = {p["atom"]: p for p in payload["pairs"][1156:]}
    reviewed = set()
    rows, leads = [], set()
    for i, candidate in queue.items():
        note = notes[str(i)]
        keys = candidate["keys"]
        require(note["keys"] == keys and note["depth"] in ("close", "screen")
                and note["reason"].strip(), f"Missing or stale review {i}")
        bucket = ("cited" if tuple(sorted(keys)) in cited else
                  "same" if keys[0].split("L")[0] == keys[1].split("L")[0] else "cross")
        if bucket == "cited":
            leads.update(set(keys) - covered)
            require(note["depth"] == "close", f"Unchecked citation {i}")
        row = dict(note, proof=i, bucket=bucket, links=candidate["links"], opposing=candidate["opposing"],
                   possible=[s for s,v in candidate["models"].items() if v is not None],
                   sharedWitness=candidate["models"]["11"])
        if note.get("atom"):
            p = added[note["atom"]]
            require(set(p["keys"]) == set(keys) and p["atom"] not in reviewed
                    and p["verdict"] == {"guard":"exclusive","priority":"blocked"}[note["decision"]],
                    f"Projection mismatch {i}")
            reviewed.add(p["atom"])
            row["pair"] = p["id"]
        else:
            require(note["decision"] in ("separate","scope","unresolved","timing"), f"Missing projection {i}")
        rows.append(row)
    require(reviewed == added.keys() and len(reviewed) == len(payload["pairs"])-1156,
            "Unreviewed projections")
    buckets = Counter(r["bucket"] for r in rows)
    require(buckets == dict(cited=27, same=584, cross=727) and len(leads) == 44, "Lead cohort drift")
    controls = verify(queue, destination)
    (destination/"pair-controls.json").write_text(json.dumps(controls, separators=(",",":"))+"\n")
    for r in rows:
        control = controls[r["proof"]]
        r.update(different=control["different"] is not None, release=list(control["released"]))
        if control["released"]:
            r["counterexamples"] = control["released"]
        if control["different"] is not None:
            r["independentWitness"] = control["different"]
    rows.sort(key=lambda r: (["cited","same","cross"].index(r["bucket"]), "pair" not in r,
                             r["depth"], r["proof"]))
    payload["investigation"] = dict(
        rows=rows, leadCount=len(leads), buckets=buckets,
        pairs=[p["id"] for p in added.values()],
        additional=len({k for p in added.values() for k in p["keys"]} - covered),
        results=Counter((p["verdict"] for p in added.values()), open=0, exclusive=0, blocked=0),
        depths=Counter(r["depth"] for r in rows), verdicts=Counter(r["decision"] for r in rows),
        different=sum(r["different"] for r in rows), releases=sum(bool(r["release"]) for r in rows))
