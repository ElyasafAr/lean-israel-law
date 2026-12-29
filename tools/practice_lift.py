"""Separate the 250 cm device question from approval, relief and enforcement."""
import z3

from validation import require


def append_checks(parsed, code):
    names = []

    def trigger(key, *args):
        variables, _, expression = parsed[key]
        pairs = [(v, z3.BoolVal(a) if type(a) is bool else z3.IntVal(a) if type(a) is int else a)
                 for v, a in zip(variables.values(), args, strict=True)]
        return z3.substitute(expression, *pairs)

    def prove(name, conclusion, lean, *witnesses):
        s = z3.Solver()
        require(all(s.check(w) == z3.sat for w in witnesses)
                and s.check(z3.Not(conclusion)) == z3.unsat, "Lift control drift "+name)
        code.append("theorem "+name+lean)
        names.append(name)

    # Item 8.237(4) creates a limited permission for an addition. Exclude
    # individual statutory exemptions, other relief and special uses.
    addition, certified, public, health, main, prior = z3.Bools(
        "addition infeasibilityCertified publicAuthority stateHealth disabilityUse existingDuty")
    barred = trigger("R3098661L6498", public, health, main, False, prior)
    route = z3.And(addition, certified, z3.Not(barred))
    code.append("""def liftAdditionRoute (addition certified authority health main prior : Bool) : Bool :=
  addition && certified && !Draft.R3098661L6498.supports authority health main false prior""")
    prove("liftAdditionScope",
          route == z3.And(addition, certified, z3.Not(z3.Or(public, health, main, prior))), """
    (addition certified authority health main prior : Bool) :
    liftAdditionRoute addition certified authority health main prior = true ↔
      addition = true ∧ certified = true ∧ authority = false ∧ health = false ∧
      main = false ∧ prior = false := by
  simp [liftAdditionRoute, Draft.R3098661L6498.supports, and_assoc]""",
          route, z3.And(addition, certified, public, z3.Not(route)))

    def defect(platform):
        return trigger("R3098661L6024", True, 2500, False, platform, *([False]*8))

    # Consider a covered public destination with one connection, no relief.
    # Effective accessible passage is a separate factual input. If it fails,
    # at least one condition of the Part is unsatisfied.
    platform, other = z3.Bools("platformInstalled allOtherPartConditions")
    duty = trigger("R3098661L6016", True, False, True, False, False, False,
                   0, False, False, False, False)
    gate = trigger("R3098661L5945", True, True, False, z3.And(other, z3.Not(duty)))
    prove("liftCompletionIfNoAccessiblePassage",
          z3.And(z3.Not(defect(platform)), duty, gate), """
    (platform other : Bool) :
    let duty := Draft.R3098661L6016.supports true false true false false false 0 false false false false
    Draft.R3098661L6024.supports true 2500 false platform false false false false false false false false = false ∧
    duty = true ∧ Draft.R3098661L5945.supports true true false (other && !duty) = true := by
  cases platform <;> cases other <;> decide +kernel""", platform, z3.Not(platform))

    # The municipal checklist requires physical installation even when
    # commissioning is deferred. Check only the installation prerequisite.
    installed, deferred = z3.Bools("deviceInstalled deferredActivation")
    code.append("""def liftInstallationScreen (required installed deferred activationReady : Bool) : Bool :=
  !required || (installed && (deferred || activationReady))""")
    ready = z3.Bool("ready")
    gate_ok = z3.And(installed, z3.Or(deferred, ready))
    prove("liftActivationCannotReplaceInstallation",
          z3.Implies(gate_ok, installed), """
    (installed deferred ready : Bool)
    (passes : liftInstallationScreen true installed deferred ready = true) :
    installed = true := by
  simp [liftInstallationScreen] at passes
  exact passes.1""", z3.And(gate_ok, deferred, z3.Not(ready)), z3.And(deferred, z3.Not(installed)))

    # Equal Rights Law, Eighth Schedule C(10). Use only strict interior
    # heights, without choosing how to round a measured level difference.
    failure = z3.Bool("independentBreach")
    code.append("""def heightEnforcementInterior (mm : Nat) (breach : Bool) : Bool :=
  decide (210 < mm ∧ mm < 3000) && breach""")
    schedule = z3.And(z3.IntVal(210) < 2500, z3.IntVal(3000) > 2500, failure)
    prove("liftHeightDoesNotDecideBreach",
          z3.And(z3.Not(defect(platform)), schedule == failure), """
    (platform independentBreach : Bool) :
    Draft.R3098661L6024.supports true 2500 false platform false false false false false false false false = false ∧
    heightEnforcementInterior 2500 independentBreach = independentBreach := by
  cases platform <;> cases independentBreach <;> decide +kernel""", schedule, z3.Not(schedule))

    # One post-November 2023 qualifying permit/completion opinion, no other
    # certificate. The officer's grounds for a first violation are external.
    valid, lists, same, upkeep = z3.Bools("validOpinion listsAdjustment unchanged upkeep")
    warning = trigger("R3098664L1248", True, True, z3.And(valid, lists), same, upkeep)
    # Section 26יח(a)(2) expressly displaces the normal 26ח(a) intention
    # notice for the same duty. Keep other possible arrangements independent.
    intends, alternate = z3.Bools("intendsSanction separateArrangement")
    notice = trigger("R3098664L1197", True, False, True, intends, z3.Or(warning, alternate))
    prove("liftOpinionWarningOnlyForCoveredAdjustment",
          z3.And(warning == z3.And(valid, lists, same, z3.Not(upkeep)),
                 z3.Not(z3.And(warning, notice))), """
    (valid lists same upkeep intends alternate : Bool) :
    let warn := Draft.R3098664L1248.supports true true (valid && lists) same upkeep
    (warn = true ↔ valid = true ∧ lists = true ∧ same = true ∧ upkeep = false) ∧
    (warn = true → Draft.R3098664L1197.supports true false true intends (warn || alternate) = false) := by
  intro warn
  constructor
  · simp [warn, Draft.R3098664L1248.supports, and_assoc]
  · intro h
    simp [Draft.R3098664L1197.supports, h]""",
          z3.And(warning, intends, z3.Not(alternate)), notice,
          z3.And(valid, z3.Not(lists), same, z3.Not(warning)),
          z3.And(valid, lists, same, upkeep, z3.Not(warning)))
    return {"gap_R3098661L6024_1": names}
