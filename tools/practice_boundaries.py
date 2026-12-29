"""Identify exactly where readings diverge. Neither reading overrides a statute."""
import z3

from validation import require


def check_boundaries(topic, _comparison, parsed, code):
    def draft(key, *args):
        variables, _, trigger = parsed[key]
        return z3.substitute(trigger, *[
            (v, z3.BoolVal(a) if isinstance(a, bool) else z3.IntVal(a) if isinstance(a, int) else a)
            for v, a in zip(variables.values(), args, strict=True)])

    if topic == "rail":
        # No special reasons, challenge, premature execution or extension.
        # Payment is a full settlement including any applicable interest.
        start, payment, filing = z3.Ints("notice_at paid_at filed_at")
        paid = z3.Bool("settled")
        bar = draft("R3082725L569", True, False, paid, payment, True, start,
                    start + 30, False, 0, filing)
        alternative = z3.And(paid, payment < filing)
        solver = z3.Solver()
        solver.add(start >= 0, payment >= start, filing > start + 30, filing <= start + 45)
        diff = bar != alternative
        require(solver.check(diff) == z3.sat and solver.check(z3.Not(diff)) == z3.sat and
                solver.check(diff != z3.And(paid, payment > start + 30, payment < filing)) == z3.unsat,
                "Unexpected change in late-payment cases")
        solver.add(diff)
        first = start + 32
        require(solver.check(filing < first) == z3.unsat and solver.check(filing == first) == z3.sat,
                "Late-payment separation day changed")
        code.append("""
-- Sensitivity only. Full payment, including any interest due, and filing
-- are dated separately. No finding on the legal effect of late settlement.
theorem lateSettlementDifference (s p f : Nat) (paid : Bool)
    (served : s ≤ p) (due : s + 30 < f) (waits : f ≤ s + 45) :
    (Draft.R3082725L569.supports true false paid p true s (s + 30) false 0 f ≠
      (paid && decide (p < f))) ↔ paid = true ∧ s + 30 < p ∧ p < f := by
  rw [ne_eq, Bool.eq_iff_iff]
  cases paid <;> simp [Draft.R3082725L569.supports, due] <;> omega

theorem firstLateDisagreement (s f : Nat) (due : s + 30 < f) (waits : f ≤ s + 45) :
    (∃ p : Nat, s ≤ p ∧ Draft.R3082725L569.supports true false true p true s
        (s + 30) false 0 f ≠ (true && decide (p < f))) ↔ s + 32 ≤ f := by
  constructor
  · rintro ⟨p, hp, h⟩
    have h' := (lateSettlementDifference s p f true hp due waits).mp h
    omega
  · intro h
    exact ⟨s + 31, by omega, (lateSettlementDifference s (s + 31) f true
      (by omega) due waits).mpr ⟨rfl, by omega, by omega⟩⟩
""")
        return ["lateSettlementDifference", "firstLateDisagreement"]

    # A two-level shop with identical service and one proprietor. No other
    # exception. For 8.234(2), separately test unrelated services and access.
    area, mm = z3.Ints("shop_area level_change")
    escalator, authority = z3.Bools("escalator public_authority")
    relief = draft("R3098661L6548", True, False, True, area, 2, True, True,
                   escalator, authority, False, False, False)
    def defect(exempt):
        return draft("R3098661L6024", True, mm, False, False, False, False,
                     False, False, False, authority, False, exempt)
    solver = z3.Solver()
    solver.add(area > 0, mm > 1500)
    changes = defect(False) != defect(relief)
    require(solver.check(changes) == z3.sat and solver.check(relief, mm == 2500) == z3.sat
            and solver.check(changes != z3.And(area <= 500, z3.Not(escalator),
                                              z3.Not(authority), mm > 2500)) == z3.unsat,
            "Lift exception applied outside its triggering paragraph")
    separate, unrelated = z3.Bools("separate_access unrelated_services")
    route_relief = z3.And(separate, unrelated, z3.Not(escalator))
    route = draft("R3098661L6016", True, False, True, False, False, False, 0,
                  route_relief, authority, False, False)
    require(solver.check(route) == z3.sat and solver.check(z3.Not(route)) == z3.sat and
            solver.check(z3.Not(route) != z3.And(route_relief, z3.Not(authority))) == z3.unsat,
            "Route exception did not preserve the escalator or authority exclusions")
    code.append("""
-- Only the specified two-level shop. No other relief and no installed device.
theorem shopExceptionDelta (area mm : Nat) (escalator authority : Bool)
    (positive : 0 < area) (_band : 1500 < mm) :
    let exemption := Draft.R3098661L6548.supports true false true area 2 true true
      escalator authority false false false
    let defect := Draft.R3098661L6024.supports true mm false false false false
      false false false authority false
    (defect false ≠ defect exemption) ↔
      area ≤ 500 ∧ escalator = false ∧ authority = false ∧ 2500 < mm := by
  dsimp only
  rw [ne_eq, Bool.eq_iff_iff]
  cases authority <;> cases escalator <;>
    simp [Draft.R3098661L6548.supports, Draft.R3098661L6024.supports] <;> omega

-- Item 8.234(2) concerns the link between separately accessible levels only.
-- The authority flag represents the one 8.230 exclusion varied in this test.
theorem separateLevelAccess (separate unrelated escalator authority : Bool) :
    Draft.R3098661L6016.supports true false true false false false 0
      (separate && unrelated && !escalator) authority false false = false ↔
      separate = true ∧ unrelated = true ∧ escalator = false ∧ authority = false := by
  cases separate <;> cases unrelated <;> cases escalator <;> cases authority <;> decide +kernel
""")
    # For an in-scope §158א installation in a multi-storey building, use
    # only necessary conditions of 3.7.3.3(a), independently of 8.60.
    available = z3.Int("hallLiftCount")
    nearest = z3.Int("nearestLiftExitOffset")
    clause = z3.And(available >= 2, nearest == 0)
    platform_only = draft("R3098661L6024", True, 2500, False, True, *([False]*8))
    hall = z3.Solver()
    hall.add(available >= 1, nearest >= 0)
    require(hall.check(clause) == z3.sat and hall.check(available == 2, nearest == 2500) == z3.sat
            and hall.check(nearest == 2500, z3.Or(clause, platform_only)) == z3.unsat,
            "Hall lift-exit control changed")
    code.append("""
-- Covered hall, §158א and 3.7.3.1 assumed. Distance is the smallest
-- absolute vertical offset to a lift exit serving this hall, in mm.
def hallNecessary (available offset : Nat) : Bool :=
  decide (2 ≤ available ∧ offset = 0)

theorem hallExitAtEquality (available : Nat) :
    Draft.R3098661L6024.supports true 2500 false true false false false false false false false false = false ∧
    hallNecessary available 2500 = false ∧
    (hallNecessary available 0 = true ↔ 2 ≤ available) := by
  refine ⟨by decide +kernel, ?_, ?_⟩ <;> simp [hallNecessary]
""")
    return ["shopExceptionDelta", "separateLevelAccess", "hallExitAtEquality"]
