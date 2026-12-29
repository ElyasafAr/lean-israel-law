"""Replay dated public records and distinguish missing dates from actual findings."""
from datetime import date

import z3

from validation import require


def check_events(topic, entry, parsed, code):
    dates = [date.fromisoformat(item[0]) for item in entry["events"]]
    offsets = [(d - dates[0]).days for d in dates]
    entry["offsets"] = offsets
    solver = z3.Solver()
    if topic == "lift":
        require(offsets == [0, 6, 58, 148], "Recheck municipal chronology")
        notice, service = z3.Ints("notice service")
        heard = z3.Bool("heard")
        v, _, gate = parsed["R3098664L886"]
        gate = z3.substitute(gate, (v["issuerIsCommissioner"], z3.BoolVal(True)),
                             (v["orderIssued"], z3.BoolVal(True)), (v["hearingGiven"], heard))
        # Compare hypothetical committee dates after inspection. No committee
        # objection. Do not infer committee notice from the warning to the city.
        solver.add(notice >= 0, notice <= 58, service >= 58, service <= 148)
        ok = z3.And(z3.Not(gate), notice + 21 < 58)
        require(solver.check(ok) == solver.check(z3.Not(ok)) == z3.sat and
                solver.check(ok != z3.And(heard, notice <= 36)) == z3.unsat and
                solver.check((148 - service == 90) != (service == 58)) == z3.unsat,
                "Order chronology drift")
        code.append("""
-- Existing building audit, day 0 = inspection. No inference about
-- delivery or the hearing. Conditional planning-law path, no objection.
theorem libraryOrderNotice (n : Nat) (heard : Bool) :
    (Draft.R3098664L886.supports true true heard = false ∧ n + 21 < 58) ↔
      heard = true ∧ n ≤ 36 := by
  cases heard <;> simp [Draft.R3098664L886.supports] <;> omega

theorem libraryOrderService (s : Nat) (issued : 58 ≤ s) (byDeadline : s ≤ 148) :
    58 - 6 = 52 ∧ 148 - s ≤ 90 ∧ (148 - s = 90 ↔ s = 58) := by omega
""")
        return ["libraryOrderNotice", "libraryOrderService"]

    require(offsets == [0, 797, 799, 1056] and
            (date.fromisoformat(entry["alternateHearing"])-dates[0]).days == 798, "Recheck CityPass chronology")
    execution, filing = z3.Ints("execution filing")
    v, _, bar = parsed["R3082725L569"]
    values = [True, False, False, 0, True, 0, 30, True, execution, filing]
    bar = z3.substitute(bar, *((x, z3.BoolVal(a) if type(a) is bool else
                               z3.IntVal(a) if type(a) is int else a)
                              for x,a in zip(v.values(), values, strict=True)))
    hearing = z3.Int("hearingDay")
    solver.add(execution > 45, execution < hearing, filing > 30, z3.Or(hearing == 797, hearing == 798))
    require(solver.check(filing <= 45) == z3.sat and
            solver.check(filing <= 45, bar) == z3.unsat and
            all(solver.check(hearing == h, filing == 90, execution == e, bar == (e < 90))
                == z3.sat for h in (797,798) for e in (89,91)),
            "Court record comparison drift")
    code.append("""
-- Civil appeal. The record gives an outer bound, no criminal filing.
-- The hypothetical dates below test the information content of the bound.
def courtRecordBar (execution filing : Nat) : Bool :=
  Draft.R3082725L569.supports true false false 0 true 0 30 true execution filing

theorem laterExecutionNoRetroactivity (e f : Nat) (lawfulWait : 45 < e)
    (beforeHearing : e < 797) (afterPayment : 30 < f) (inWindow : f ≤ 45) :
    courtRecordBar e f = false := by
  simp [courtRecordBar, Draft.R3082725L569.supports] <;> omega

theorem courtRecordMissingDate (h : Nat) (reported : h = 797 ∨ h = 798) :
    45 < 89 ∧ 89 < h ∧ 45 < 91 ∧ 91 < h ∧
    courtRecordBar 89 90 = true ∧ courtRecordBar 91 90 = false := by
  rcases reported with rfl | rfl <;> decide +kernel
""")
    return ["laterExecutionNoRetroactivity", "courtRecordMissingDate"]
