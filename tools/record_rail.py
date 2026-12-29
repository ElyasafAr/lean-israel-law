"""Local rail records. Dates in committee decisions are not indictment dates."""
from datetime import date

import z3

from validation import require


def append_checks(parsed, code):
    def elapsed(start, end):
        return (date.fromisoformat(end)-date.fromisoformat(start)).days

    # Check the day offsets printed in the Lean statements against the records.
    require(elapsed("2013-11-22","2014-01-07") == 46 and
            elapsed("2013-11-22","2014-05-28") == 187 and
            elapsed("2018-01-07","2020-10-28") == 1025 and
            elapsed("2020-10-28","2020-11-09") == 12, "Rail date transcription")

    def trigger(key, *args):
        variables, domain, test = parsed[key]
        pairs = [(v, z3.BoolVal(a) if type(a) is bool else z3.IntVal(a) if type(a) is int else a)
                 for v,a in zip(variables.values(), args, strict=True)]
        return z3.substitute(z3.And(*domain, test), *pairs)

    s, o, f, e, last = z3.Ints("rc_service rc_objection rc_filing rc_execution rc_last")
    live, debt, final = z3.Bools("rc_stillAppealable rc_balance rc_finalJudgment")
    names = []

    def prove(name, domain, conclusion, lean):
        solver = z3.Solver()
        solver.add(*(i >= 0 for i in (s, o, f, e, last)), *domain)
        require(solver.check() == z3.sat and solver.check(z3.Not(conclusion)) == z3.unsat,
                "Rail record check "+name)
        code.append("theorem "+name+lean)
        names.append(name)

    def barred(sent):
        return trigger("R3082725L569", True, False, False, 0, True, s, s+30, sent, e, f)

    # Decision 36, paragraphs 1–3. Service date unreported. Assume a timely
    # ordinary objection and a single service/receipt date. No extension.
    timely = trigger("R3082725L684", True, True, True, True, True, s, o, s+30)
    prove("railRecord36Pending", [timely, s+30 < f, f <= s+45],
          z3.And(o < f, f < o+46, z3.Not(barred(False))), """
    (s o f : Nat)
    (timely : Draft.R3082725L684.supports true true true true true s o (s+30) = true)
    (afterDue : s+30 < f) (withinWait : f ≤ s+45) :
    o < f ∧ f < o+46 ∧
    Draft.R3082725L569.supports true false false 0 true s (s+30) false 0 f = false := by
  simp [Draft.R3082725L684.supports] at timely
  simp [Draft.R3082725L569.supports] <;> omega""")

    # A rejected committee appeal. Only the finality and remaining-balance
    # prerequisites for execution are modeled, never a right to execute.
    code.append("""def railAfterRejection (balance reviewAvailable finalJudgment : Bool) : Bool :=
  balance && (!reviewAvailable || finalJudgment)""")
    gate = z3.And(debt, z3.Or(z3.Not(live), final))
    prove("railRecordFinality", [], z3.And(
        z3.Implies(z3.And(live, z3.Not(final)), z3.Not(gate)),
        z3.Implies(z3.Not(debt), z3.Not(gate)),
        z3.Implies(z3.And(debt, z3.Not(live)), gate)), """
    (balance reviewAvailable finalJudgment : Bool) :
    railAfterRejection balance true false = false ∧
    railAfterRejection false reviewAvailable finalJudgment = false ∧
    railAfterRejection true false finalJudgment = true := by
  cases balance <;> cases reviewAvailable <;> cases finalJudgment <;> decide +kernel""")

    # Decision 36, paragraphs 12–13. No execution date is given. This
    # counterfactual tests falsely using the rejection date as submission.
    wrong = trigger("R3082725L569", True, False, False, 0, True, s, s+30, True, o+187, f)
    prove("railRecord36RejectionIsNotFiling", [timely, o+187 < f],
          z3.And(wrong, z3.Not(barred(False))), """
    (s o f : Nat)
    (timely : Draft.R3082725L684.supports true true true true true s o (s+30) = true)
    (later : o+187 < f) :
    Draft.R3082725L569.supports true false false 0 true s (s+30) true (o+187) f = true ∧
    Draft.R3082725L569.supports true false false 0 true s (s+30) false 0 f = false := by
  simp [Draft.R3082725L684.supports] at timely
  simp [Draft.R3082725L569.supports] <;> omega""")

    # Case 7196. Assume the event was the ride, no later than the objection,
    # and a supplied ordinary last day 365–366 days after the event.
    expired = trigger("R3082725L1110", True, False, False, e, last, f)
    prove("railRecord7196RideLimit", [e <= o, e+365 <= last, last <= e+366, o+1025 <= f],
          expired, """
    (event objection last filing : Nat) (ride : event ≤ objection)
    (year : event+365 ≤ last) (ordinary : last ≤ event+366) (later : objection+1025 ≤ filing) :
    Draft.R3082725L1110.supports true false false event last filing = true := by
  simp [Draft.R3082725L1110.supports] <;> omega""")

    # Committee 7196's 45 days for payment run from publication, not decision.
    # Only if this order is treated as a §36(b) payment deadline.
    def from_order(origin):
        return trigger("R3082725L569", True, False, False, 0, True, s, origin+45, False, 0, f)
    prove("railRecord7196Publication", [s <= o, o < f],
          (from_order(o) != from_order(o+12)) == z3.And(o+45 < f, f <= o+57), """
    (s decision filing : Nat) (served : s ≤ decision) (later : decision < filing) :
    (Draft.R3082725L569.supports true false false 0 true s (decision+45) false 0 filing ≠
     Draft.R3082725L569.supports true false false 0 true s (decision+12+45) false 0 filing) ↔
    decision+45 < filing ∧ filing ≤ decision+57 := by
  rw [ne_eq, Bool.eq_iff_iff]
  simp [Draft.R3082725L569.supports] <;> omega""")
    # Regulation 3(b)(6)(b2) distinguishes execution of an adjudicated
    # balance from submission of the initial demand. Keep the linkage to
    # §36(b)(2) as a hypothesis, not a conclusion about criminal procedure.
    extends = z3.Bool("rc_judgment_counts_as_demand")
    prove("railRecordExecutionIdentity", [s+45 < e, e < f, debt, final],
          z3.And(gate, barred(extends) == extends), """
    (service execution filing : Nat) (extendsToJudgment : Bool)
    (elapsed : service+45 < execution) (later : execution < filing) :
    railAfterRejection true false true = true ∧
    Draft.R3082725L569.supports true false false 0 true service (service+30)
      extendsToJudgment execution filing = extendsToJudgment := by
  cases extendsToJudgment <;>
    simp [railAfterRejection, Draft.R3082725L569.supports] <;> omega""")
    return {"gap_R3082725L569_9": names}
