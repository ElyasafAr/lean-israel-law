"""Court and inspection controls. Keep the existing-building table separate from item 8.60."""
import z3

from validation import require


def append_checks(parsed, code):
    names = []

    def draft(key, *args):
        variables, _, trigger = parsed[key]
        return z3.substitute(trigger, *[
            (v, z3.BoolVal(a) if type(a) is bool else z3.IntVal(a) if type(a) is int else a)
            for v, a in zip(variables.values(), args, strict=True)])

    def prove(name, statement, text, *witnesses):
        solver = z3.Solver()
        require(all(solver.check(w) == z3.sat for w in witnesses)
                and solver.check(z3.Not(statement)) == z3.unsat, "Lift record check failed "+name)
        code.append("theorem "+name+text)
        names.append(name)

    # Existing municipal premises. No separate Commission dispensation,
    # heritage issue or need for a separate structural designer's opinion.
    impossible, approved = z3.Bools("infeasible confirmed")
    engineering = draft("R3098664L519", True, impossible, approved)
    authority_bar = draft("R3098664L534", True, True)
    prove("municipalEngineeringGround",
          z3.And(authority_bar, engineering == z3.And(impossible, approved)), """
    (impossible approved : Bool) :
    Draft.R3098664L534.supports true true = true ∧
    (Draft.R3098664L519.supports true impossible approved = true ↔
      impossible = true ∧ approved = true) := by
  cases impossible <;> cases approved <;> decide +kernel""", engineering, z3.Not(engineering))

    # Existing Building Regulations reg. 10(c), First Schedule item 2(8),
    # column E. Assume no device, no escalator, no religious exception and
    # no relief from column E. Restrict to the interior of the height band.
    mm = z3.Int("existingRise")
    old, exempt = z3.Bools("coveredExisting reliefFromD")
    rank_one = z3.And(old, exempt, mm > 1500, mm < 3000)
    code.append("""
def existingFirstRank (old relievedD : Bool) (mm : Nat) : Bool :=
  old && relievedD && decide (1500 < mm ∧ mm < 3000)""")
    at_limit = z3.substitute(rank_one, (mm, z3.IntVal(2500)))
    literal = draft("R3098661L6024", True, 2500, False, True, *([False]*8))
    prove("existingChoiceAtEquality",
          z3.And(at_limit == z3.And(old, exempt), z3.Not(literal)), """
    (old relievedD : Bool) :
    existingFirstRank old relievedD 2500 = (old && relievedD) ∧
    Draft.R3098661L6024.supports true 2500 false true false false false false false false false false = false := by
  cases old <;> cases relievedD <;> decide +kernel""", at_limit, z3.And(old, z3.Not(at_limit)))

    # Independent of the subject's actual device selection or breach.
    device = z3.Int("existingDevice")
    rank = z3.If(z3.Not(rank_one), 0,
                 z3.If(device < 2, 1, z3.If(device == 2, 2, 3)))
    code.append("""
inductive ExistingDevice where
  | lift | vertical | ramp | inclined

-- Rank zero denotes a table outside this model's scope.
def existingRank (old relievedD : Bool) (mm : Nat) (device : ExistingDevice) : Nat :=
  if existingFirstRank old relievedD mm then
    match device with
    | .lift | .vertical => 1
    | .ramp => 2
    | .inclined => 3
  else 0""")
    prove("existingDeviceRanks",
          z3.Implies(z3.And(rank_one, device >= 0, device <= 3),
                     z3.And((rank == 1) == z3.Or(device == 0, device == 1),
                            (rank == 2) == (device == 2), (rank == 3) == (device == 3))), """
    (mm : Nat) (lo : 1500 < mm) (hi : mm < 3000) :
    existingRank true true mm .lift = 1 ∧
    existingRank true true mm .vertical = 1 ∧
    existingRank true true mm .ramp = 2 ∧
    existingRank true true mm .inclined = 3 := by
  simp [existingRank, existingFirstRank, lo, hi]""",
          *(z3.And(rank_one, mm == 2500, device == i) for i in range(4)))

    # The two priority-one options are a lift and a vertical platform.
    # To reach rank three the exemptions cover both higher priorities.
    free_first, free_second, expert = z3.Bools("freeFirst freeSecond opinion")
    rank_two = z3.And(rank_one, free_first)
    rank_three = z3.And(rank_two, free_second, expert)
    code.append("""
def existingInclinedEvidence (mm : Nat) (first second expert : Bool) : Bool :=
  existingFirstRank true true mm && first && second && expert""")
    prove("existingInclinedPriority",
          z3.Implies(rank_one, rank_three == z3.And(free_first, free_second, expert)), """
    (mm : Nat) (lo : 1500 < mm) (hi : mm < 3000) (first second expert : Bool) :
    existingInclinedEvidence mm first second expert = true ↔
      first = true ∧ second = true ∧ expert = true := by
  simp [existingInclinedEvidence, existingFirstRank, lo, hi, and_assoc]""",
          rank_three, z3.And(rank_two, free_second, z3.Not(expert), z3.Not(rank_three)))

    # Selected column D conditions under item 2(10)(b), not a complete
    # certificate. Width and length are measured on the designated axes.
    long_side, short_side = z3.Ints("platformLength platformWidth")
    shaft = z3.Bool("closedShaft")
    dimensions = z3.And(long_side >= 1400, short_side >= 1000)
    screened = z3.And(dimensions, z3.Implies(mm > 2000, shaft))
    code.append("""
def existingPlatformScreen (mm length width : Nat) (closed : Bool) : Bool :=
  decide (1400 ≤ length ∧ 1000 ≤ width) && (decide (mm ≤ 2000) || closed)""")
    prove("existingPlatformAtEquality",
          z3.Implies(mm == 2500, screened == z3.And(dimensions, shaft)), """
    (length width : Nat) (closed : Bool) :
    existingPlatformScreen 2500 length width closed = true ↔
      1400 ≤ length ∧ 1000 ≤ width ∧ closed = true := by
  simp [existingPlatformScreen, and_assoc]""",
          z3.And(mm == 2500, screened), z3.And(mm == 2500, dimensions, z3.Not(shaft), z3.Not(screened)))

    # Ness Ziona order: a stage above 45 cm. No actual measurement is reported.
    # At a hypothetical 250 cm test the incorporated stage-route length limit
    # independently of the short-surface marking and device predicates.
    length = z3.Int("routeLengthCm")
    stripe = draft("R3098661L6050", True, True, 250, 10, True, False)
    outside = z3.Bool("leavesBuilding")
    stage = z3.And(mm > 450, z3.Not(outside), length <= 10000)
    code.append("""
def stageRouteScreen (mm lengthCm : Nat) (outside : Bool) : Bool :=
  decide (450 < mm) && !outside && decide (lengthCm ≤ 10000)""")
    prove("stageRouteAtEquality",
          z3.Implies(mm == 2500, z3.And(z3.Not(stripe), z3.Not(literal),
                     stage == z3.And(z3.Not(outside), length <= 10000))), """
    (lengthCm : Nat) (outside : Bool) :
    Draft.R3098661L6050.supports true true 250 10 true false = false ∧
    Draft.R3098661L6024.supports true 2500 false true false false false false false false false false = false ∧
    (stageRouteScreen 2500 lengthCm outside = true ↔ outside = false ∧ lengthCm ≤ 10000) := by
  refine ⟨by decide +kernel, by decide +kernel, ?_⟩
  simp [stageRouteScreen]""",
          z3.And(mm == 2500, length == 10000, stage),
          z3.And(mm == 2500, length == 10001, z3.Not(outside), z3.Not(stage)))
    return {"gap_R3098661L6024_1": names}
