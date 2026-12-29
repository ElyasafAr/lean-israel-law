"""Check the 671 joint triggers from the second screen independently of legal adjudication."""
from collections import Counter
import hashlib
import json
import subprocess

import z3

from consequence_audit import DIRECTORY, BITS
from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require


def select(search):
    rows = [r for r in search["pairs"] if r["links"] and r["opposing"] and r["models"]["11"] is not None]
    require(len(rows) == search["summary"]["opposingOverlap"] == 671, "Joint trigger cohort changed")
    frozen = [(r["proof"],r["keys"],r["links"],r["opposing"]) for r in rows]
    require(hashlib.sha256(json.dumps(frozen).encode()).hexdigest() ==
            "e6385251cc2437d6507ca918055bcea9d9f88cc91b0e2ae52d95ace50f357094",
            "Review IDs, proposed matches or modes changed")
    return rows


def mismatch(row, parsed, code):
    """Keep both triggers true, but require at least one proposed input equality to fail."""
    left, right = row["keys"]
    i = row["proof"]
    a, da, p = parsed[left]
    b, db, q = parsed[right]
    s = z3.Solver()
    s.set(timeout=10000)
    s.add(*da, *db, p, q)
    eqs = [a[x] == b[y] for x,y in row["links"]]
    require(s.check(*eqs) == z3.sat, f"Missing joint trigger {i}")
    status = s.check(z3.Not(z3.And(*eqs)))
    require(status != z3.unknown, f"Unresolved control {i}")
    if status == z3.sat:
        m = s.model()
        vals = {}
        for key in (left,right):
            vals[key] = {}
            for name,v in parsed[key][0].items():
                n = m.eval(v,model_completion=True)
                vals[key][name] = z3.is_true(n) if z3.is_bool(v) else n.as_long()
        x,y = next((x,y) for x,y in row["links"] if vals[left][x] != vals[right][y])
        args = {k:" ".join(str(v).lower() for v in vs.values()) for k,vs in vals.items()}
        code.append(f"""theorem different{i} :
    Draft.{left}.supports {args[left]} = true ∧
    Draft.{right}.supports {args[right]} = true ∧
    {str(vals[left][x]).lower()} ≠ {str(vals[right][y]).lower()} := by decide +kernel""")
        return vals
    params = " ".join(f'({v} : {"Bool" if z3.is_bool(v) else "Nat"})' for v in [*a.values(), *b.values()])
    call = lambda k: "Draft."+k+".supports "+" ".join(str(v) for v in parsed[k][0].values())
    equal = " ∧ ".join(f"{a[x]} = {b[y]}" for x,y in row["links"])
    code.append(f"""theorem forced{i} {params} :
    {call(left)} = true → {call(right)} = true → {equal} := by
  unfold Draft.{left}.supports Draft.{right}.supports
  grind""")
    return None


def decision_control(row, code):
    """Contrast one shared outcome with two decisions for the same joint trigger.

    The legal classification is an input. These tests cannot infer it from a mode.
    """
    proof = row["proof"]
    results = []
    for index, (a,b) in enumerate(row["opposing"]):
        x,y = z3.Ints("leftDecision rightDecision")
        s = z3.Solver()
        s.add(z3.Or(*(x == n for n in sorted(BITS[a]))), z3.Or(*(y == n for n in sorted(BITS[b]))))
        require(s.check(x == y) == z3.unsat and s.check() == z3.sat, f"Mode control failed {proof}")
        l,r = (s.model().eval(v).as_long() for v in (x,y))
        name = f"decisions{proof}_{index}"
        code.append(f"""theorem {name} :
    accepts .{a} {l} = true ∧ accepts .{b} {r} = true ∧
    (∀ n, ¬ (accepts .{a} n = true ∧ accepts .{b} n = true)) := by
  exact ⟨rfl, rfl, noJointDecision .{a} .{b} (by decide +kernel)⟩""")
        results.append(dict(proof=name,values=[l,r]))
    return results


def cross_checks(parsed, code):
    # The same approved overtime agreement, missing hourly value, required records.
    a,da,wage = parsed["R2966242L35"]
    b,db,presumption = parsed["R3079166L82"]
    s = z3.Solver()
    approved = a["agreementApprovedByMinister"]
    missing = b["attendanceRecordNotPresented"]
    s.add(*da,*db,a["hoursLawApplies"],a["wageIncludesOvertimeOrRestPay"],
          a["collectiveAgreementOnOvertimeOrRest"],b["hoursLawApplies"],
          b["proceedingUnderThisLaw"],b["attendanceRecordRequired"],
          z3.Not(b["payslipOrLedgerNotProvided"]),b["payslipAndLedgerRequired"],
          b["hourlyValueNotStated"],b["payslipOrLedgerRequired"],
          b["globalWageUnderApprovedAgreement"] == approved)
    require(s.check(z3.Or(wage != z3.Not(approved), presumption != z3.Or(missing,z3.Not(approved)))) == z3.unsat
            and all(s.check(approved == v,missing == w) == z3.sat for v in (True,False) for w in (True,False)),
            "Wage presumption changed")
    # The regulation uses the latest applicable completion date. Do not infer a
    # date from the public-authority flag. Use two dates away from the endpoint.
    a,da,bar = parsed["R3084941L691"]
    b,db,duty = parsed["R3098664L639"]
    s = z3.Solver()
    day, interim, n = b["checkDateYmd"], a["interimPeriod"], a["attendees"]
    s.add(*da,*db, a["requestedByPerson"],a["publicAuthority"],a["unionMembers"]==0,
          a["employerStaff"]==0,z3.Not(a["requirementsMet"]),a["publicPlace"],
          z3.Not(a["otherArrangement"]),b["postSecondaryInstitution"],z3.Not(b["gradualOrderMade"]),
          b["publicAuthority"],z3.Not(b["otherArrangement"]))
    require(s.check(z3.Or(bar != z3.And(interim,n>100), duty != (day>=20181101))) == z3.unsat
            and s.check(day==20181031,interim,n==101,bar,z3.Not(duty)) == z3.sat
            and s.check(day==20181102,z3.Not(interim),n==101,z3.Not(bar),duty) == z3.sat
            and s.check(day==20181102,interim,n==101,bar,duty) == z3.sat
            and s.check(day==20181102,interim,n==100,z3.Not(bar),duty) == z3.sat,
            "Interim event controls changed")
    code.append("""
-- §5 of the Wage Protection Law and §7ב of the Minimum Wage Law.
-- Only the omitted hourly figure and failure to produce required attendance
-- records on demand are in play. No inference about actual wages paid.
theorem wageAgreement (approved missing : Bool) :
    Draft.R2966242L35.supports true true true approved = (!approved) ∧
    Draft.R3079166L82.supports true missing true false true true true true approved =
      (missing || !approved) := by
  cases approved <;> cases missing <;> decide +kernel

theorem independentAttendance :
    Draft.R2966242L35.supports true true true true = false ∧
    Draft.R3079166L82.supports true true true false true true true true true = true ∧
    Draft.R3079166L82.supports true false true false true true true true true = false := by decide +kernel

-- Public post-secondary institution, no gradual order. Reg. 59 and §19לא(d).
-- Whether the event is still in the interim period is a separate input.
theorem eventAndInstitution (interim : Bool) (n day : Nat) :
    (Draft.R3084941L691.supports interim true n true 0 0 false true false = true ↔
        interim = true ∧ n > 100) ∧
    (Draft.R3098664L639.supports true false true day false = true ↔ day ≥ 20181101) := by
  simp [Draft.R3084941L691.supports, Draft.R3098664L639.supports]

theorem eventDates :
    Draft.R3098664L639.supports true false true 20181031 false = false ∧
    Draft.R3098664L639.supports true false true 20181102 false = true ∧
    Draft.R3084941L691.supports true true 101 true 0 0 false true false = true ∧
    Draft.R3084941L691.supports false true 101 true 0 0 false true false = false ∧
    Draft.R3084941L691.supports true true 100 true 0 0 false true false = false := by decide +kernel
""")
    return {1785:["wageAgreement","independentAttendance"], 4813:["eventAndInstitution","eventDates"]}


def run(dest, rows):
    drafts, packets = read_all()
    parsed = {}
    code = [(ROOT/"tools/Consequences.lean").read_text(), "namespace OverlapReview"]
    for k in sorted({k for r in rows for k in r["keys"]}):
        parsed[k] = terms(k, drafts[k])
        code.extend(compile_rule(k, packets[k], drafts[k]).splitlines()[:2])
        code.append(f"end Draft.{k}")
    controls = {r["proof"]:mismatch(r,parsed,code) for r in rows}
    decisions = {r["proof"]:decision_control(r,code) for r in rows}
    import overlap_building
    import overlap_civil
    import overlap_cross
    named = cross_checks(parsed, code)
    for module in (overlap_building, overlap_civil, overlap_cross):
        more = module.append_checks(parsed, code)
        require(not (more.keys() & named.keys()) and more.keys() <= controls.keys(), "Unexpected scenario")
        named.update(more)
    code.extend(["end OverlapReview","end Consequences"])
    print("Overlaps with a different-value witness", sum(x is not None for x in controls.values()), flush=True)
    dest.mkdir(parents=True,exist_ok=True)
    path = dest/"OverlapReview.lean"
    path.write_text("\n".join(code)+"\n",encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=600)
    (dest/"overlaps.json").write_text(json.dumps(dict(controls=controls, decisions=decisions, named=named),ensure_ascii=False)+"\n")


def integrate(payload, dest):
    search = json.loads((ROOT/"build/opponents/opponents.json").read_bytes())
    targets = select(search)
    notes = {}
    for part in "abc":
        batch = json.loads((DIRECTORY/f"overlap-{part}.json").read_bytes())
        require(not notes.keys() & batch.keys(), "Duplicate overlap adjudication")
        notes.update(batch)
    require(notes.keys() == {str(r["proof"]) for r in targets}, "Missing overlap adjudication")
    run(dest, targets)
    verified = json.loads((dest/"overlaps.json").read_bytes())
    new = {p["atom"]:p for p in payload["pairs"][1320:]}
    rows = []
    projected = set()
    for r in targets:
        ref = str(r["proof"])
        note = notes[ref]
        decision = note["decision"]
        require(decision in ("priority","exclusive","cumulative","distinct","unresolved") and
                note["reason"].strip(), f"Invalid review {ref}")
        item = {k:r[k] for k in ("proof","keys","links","opposing","citations")}
        item.update(reason=note["reason"], decision=decision,
                    same=len({k.split("L")[0] for k in r["keys"]}) == 1,
                    different=verified["controls"][ref] is not None,
                    outcomes=verified["decisions"][ref],
                    checks=verified["named"].get(ref,[]))
        require(decision!="cumulative" or item["checks"], f"Missing complementary checks {ref}")
        if decision in ("priority","exclusive"):
            p = new[note["atom"]]
            require(set(p["keys"]) == set(item["keys"]) and
                    p["verdict"] == ("blocked" if decision=="priority" else "exclusive"),
                    f"Overlap adjudication disagrees with model {ref}")
            item["pair"] = p["id"]
            projected.add(note["atom"])
        else:
            require("atom" not in note, f"Unexpected comparison on {ref}")
        rows.append(item)
    require(projected == new.keys(), "Unreviewed overlap projection")
    previous = {k for p in payload["pairs"][:1320] for k in p["keys"]}
    additional = {k for p in new.values() for k in p["keys"]} - previous
    payload["overlaps"] = dict(rows=rows, pairs=[p["id"] for p in new.values()],
                               additional=len(additional), counts=Counter(r["decision"] for r in rows),
                               different=sum(r["different"] for r in rows), scenarios=len(verified["named"]))


if __name__=="__main__":
    run(ROOT/"build/overlaps", select(json.loads((ROOT/"build/opponents/opponents.json").read_bytes())))
