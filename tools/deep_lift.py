"""Item 8.60: separate the route, equipment, and conditional substitution tests."""
import z3

from validation import require


def append_checks(parsed, code):
    # One internal level change, no doorway, special use, alternative ramp or
    # relief. The route duty and the platform standard are distinct questions.
    fields, domain, defect = parsed["R3098661L6024"]
    route, route_domain, needed = parsed["R3098661L6016"]
    device, device_domain, fault = parsed["R3098661L6237"]
    mm = fields["differenceMm"]
    lift, platform = fields["liftInstalled"], fields["platformInstalled"]
    standard = device["meetsStandard1918"]
    solver = z3.Solver()
    solver.add(*domain, *route_domain, *device_domain)
    solver.add(*(v == (name == "newPublicBuildingInternalRoute") for name, v in fields.items()
                 if name not in {"differenceMm", "liftInstalled", "platformInstalled"}))
    solver.add(*(v == value for v, value in zip(route.values(), [
        True, False, True, False, False, False, 0, False, False, False, False], strict=True)))
    solver.add(device["verticalPlatformLift"] == platform)
    require(solver.check(mm == 2500, platform, z3.Not(lift), standard) == z3.sat and
            solver.check(mm == 2500, z3.Not(platform), z3.Not(lift)) == z3.sat and
            solver.check(mm == 2500, z3.Or(z3.Not(needed), defect,
                         fault != z3.And(platform, z3.Not(standard)))) == z3.unsat,
            "Independent route or platform control changed")

    # Item 8.131(b), conditional on the 2023 edition of SI 1918 part 3.1,
    # section 2.10. The equipment connects the same two levels. This is a
    # separate premise for 8.131(a), not a gloss on the language of 8.60.
    equipment, eq_domain, missing = parsed["R3098661L6246"]
    applies, installed = z3.Bools("si2023Applies movingBetweenLevels")
    due = z3.And(applies, installed)
    solver.push()
    solver.add(*eq_domain, mm == 2500,
               equipment["newPublicBuilding"], z3.Not(equipment["exemptOrExcluded"]),
               equipment["escalatorOrMovingWalkwayThere"] == installed,
               equipment["liftPlatformOrRampRequiredThere"] == due,
               equipment["requiredMeansInstalled"] == lift)
    require(solver.check(due, platform, z3.Not(lift), missing) == z3.sat
            and solver.check(due, lift, z3.Not(missing)) == z3.sat
            and solver.check(z3.Or(defect, missing != z3.And(due, z3.Not(lift)))) == z3.unsat,
            "SI 1918 part 3.1 inter-level equipment control changed")
    solver.pop()

    # Two hypothetical ways of closing only the equality case. Both must
    # reproduce the literal defect predicate away from equality in this band.
    alternative = z3.And(z3.Not(lift), z3.Or(z3.Not(platform), mm > 2500))
    mandatory = z3.And(z3.Not(lift), z3.Or(z3.Not(platform), mm >= 2500))
    solver.add(mm > 1500)
    disputed = z3.And(mm == 2500, platform, z3.Not(lift))
    require(solver.check(mm != 2500, z3.Or(alternative != defect, mandatory != defect)) == z3.unsat
            and solver.check((alternative != mandatory) != disputed) == z3.unsat
            and solver.check(disputed) == z3.sat, "Platform substitution comparison changed")

    # Additional constraints for a proposed platform in a new education
    # institution only. Passing does not grant permission to install one.
    closed, extra = z3.Bools("schoolClosedShaft schoolExtraOpening")
    wall = z3.Int("schoolTopWallMm")
    screened = z3.And(mm <= 2500, closed, wall >= 2000, z3.Not(extra))
    solver.add(wall >= 0, platform, z3.Not(lift))
    require(solver.check(mm == 2500, wall == 2000, screened, standard) == z3.sat and
            solver.check(mm == 2500, screened, defect) == z3.unsat and
            solver.check(mm > 2500, screened) == z3.unsat and
            solver.check(mm == 2500, screened != z3.And(closed, wall >= 2000,
                                                        z3.Not(extra))) == z3.unsat,
            "Education regulations 18(a) and (b) dimensional controls changed")
    code.append("""
-- A public destination under 8.58(2), no relief. The separate equipment
-- check under 8.126 takes standards compliance as an external fact.
theorem liftRouteAtEquality (lift platform standard : Bool) :
    Draft.R3098661L6016.supports true false true false false false 0 false false false false = true ∧
    Draft.R3098661L6024.supports true 2500 lift platform false false false false false false false false = false ∧
    Draft.R3098661L6237.supports platform standard = (platform && !standard) := by
  cases lift <;> cases platform <;> cases standard <;> decide +kernel

-- Only the independent duty under 8.131(b) and SI 1918-3.1 (2023) 2.10.
-- No relief. A lift connects the two levels iff lift is true in this case.
def interLevelLiftDue (editionApplies betweenLevels : Bool) : Bool :=
  editionApplies && betweenLevels

theorem liftWithMovingEquipment (editionApplies betweenLevels lift platform : Bool) :
    Draft.R3098661L6024.supports true 2500 lift platform false false false false false false false false = false ∧
    Draft.R3098661L6246.supports true (interLevelLiftDue editionApplies betweenLevels)
      false betweenLevels lift = (editionApplies && betweenLevels && !lift) := by
  cases editionApplies <;> cases betweenLevels <;> cases lift <;> cases platform <;> decide +kernel

-- Hypotheses only. In the band over 150 cm, vary the single disputed
-- endpoint while keeping the no-relief scenario and other facts fixed.
def liftHypothesis (mm : Nat) (lift platform inclusive : Bool) : Bool :=
  !lift && (!platform || if inclusive then decide (mm > 2500) else decide (mm ≥ 2500))

theorem liftMatchesOutsideEquality (mm : Nat) (h : mm > 1500) (k : mm ≠ 2500)
    (lift platform inclusive : Bool) :
    liftHypothesis mm lift platform inclusive =
    Draft.R3098661L6024.supports true mm lift platform false false false false false false false false := by
  have above : 15 < mm := by omega
  cases lift <;> cases platform <;> cases inclusive <;>
    simp [liftHypothesis, Draft.R3098661L6024.supports, above, k] <;> omega

theorem liftDisagreement (mm : Nat) (h : mm > 1500) (lift platform : Bool) :
    liftHypothesis mm lift platform true ≠ liftHypothesis mm lift platform false ↔
      mm = 2500 ∧ lift = false ∧ platform = true := by
  cases lift <;> cases platform <;> simp [liftHypothesis] <;> omega

-- Selected necessary conditions from new education institution regulations
-- 18(a) and (b). No conclusion on other requirements or device permission.
def schoolPlatformDimensions (mm wall : Nat) (closed extraOpening : Bool) : Bool :=
  decide (mm ≤ 2500) && closed && decide (wall ≥ 2000) && !extraOpening

theorem schoolPlatformAtEquality (wall : Nat) (closed extraOpening : Bool) :
    schoolPlatformDimensions 2500 wall closed extraOpening = true ↔
      closed = true ∧ wall ≥ 2000 ∧ extraOpening = false := by
  simp [schoolPlatformDimensions, and_assoc]

theorem schoolPlatformOverLimit (mm wall : Nat) (closed extraOpening : Bool)
    (h : 2500 < mm) : schoolPlatformDimensions mm wall closed extraOpening = false := by
  simp [schoolPlatformDimensions, Nat.not_le.mpr h]
""")
    return {"gap_R3098661L6024_1": [
        "liftRouteAtEquality", "liftWithMovingEquipment", "liftMatchesOutsideEquality", "liftDisagreement",
        "schoolPlatformAtEquality", "schoolPlatformOverLimit"]}
