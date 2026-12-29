"""Separate local railway collection events and the statutory indictment test."""
import z3

from validation import require


def append_checks(parsed, code):
    def apply(key, *args):
        variables, domain, trigger = parsed[key]
        pairs = [(x, z3.BoolVal(a) if type(a) is bool else z3.IntVal(a) if type(a) is int else a)
                 for x, a in zip(variables.values(), args, strict=True)]
        return z3.substitute(z3.And(*domain, trigger), *pairs)

    service, filed, lag, today, info, letter, order = z3.Ints(
        "sRail fRail delayRail dayRail infoRail letterRail orderRail")
    names = []

    def prove(name, assumptions, claim, lean):
        solver = z3.Solver()
        solver.add(*(n >= 0 for n in (service, filed, lag, today, info, letter, order)))
        solver.add(*assumptions)
        require(solver.check() == z3.sat and solver.check(z3.Not(claim)) == z3.unsat,
                "Rail practice check failed "+name)
        code.append("theorem "+name+lean)
        names.append(name)

    def objection(day):
        return apply("R3082725L684", True, True, True, True, True, service, day, service + 30)

    def bar(submitted, event, deadline):
        return apply("R3082725L569", True, False, False, 0, True, service,
                     deadline, submitted, event, today)

    # Assume a legally timely filing. An arrival can occur later. No assumption
    # that registered-mail dispatch is legally effective in every case.
    prove("railDeliveryBuffer", [objection(filed), lag <= 15], filed + lag <= service + 45, """
    (service filed lag : Nat)
    (valid : Draft.R3082725L684.supports true true true true true service filed (service + 30) = true)
    (delay : lag ≤ 15) : filed + lag ≤ service + 45 := by
  simp [Draft.R3082725L684.supports] at valid
  omega""")
    end = service + 30
    prove("railLastDayReceipt", [lag > 0],
          z3.And(objection(end), z3.Not(objection(end+lag)),
                 (end + lag <= service + 45) == (lag <= 15)), """
    (service lag : Nat) (delay : 0 < lag) :
    Draft.R3082725L684.supports true true true true true service (service+30) (service+30) = true ∧
    Draft.R3082725L684.supports true true true true true service (service+30+lag) (service+30) = false ∧
    (service + 30 + lag ≤ service + 45 ↔ lag ≤ 15) := by
  simp [Draft.R3082725L684.supports] <;> omega""")

    # Objections regulation 5(a), ordinary days. For no information request,
    # set info to zero. A still pending objection blocks the ordinary route.
    code.append("""def railDecisionDeadline (filed info : Nat) : Nat := max filed info + 45

def railOrdinaryExecutionWindow (service today : Nat) (pending : Bool) : Bool :=
  decide (service + 45 < today) && !pending""")
    due = z3.If(info > end, info, end) + 45
    waiting = z3.Bool("objectionPending")
    eligible = z3.And(service + 45 < today, z3.Not(waiting))
    prove("railPendingObjection", [today > service+45, today <= service+75, waiting],
          z3.And(objection(end), due >= today, z3.Not(eligible),
                 z3.Not(bar(False, 0, end))), """
    (service today info : Nat) (elapsed : service + 45 < today) (byDay75 : today ≤ service + 75) :
    Draft.R3082725L684.supports true true true true true service (service+30) (service+30) = true ∧
    today ≤ railDecisionDeadline (service+30) info ∧
    railOrdinaryExecutionWindow service today true = false ∧
    Draft.R3082725L569.supports true false false 0 true service (service+30) false 0 today = false := by
  simp [Draft.R3082725L684.supports, railDecisionDeadline, railOrdinaryExecutionWindow,
        Draft.R3082725L569.supports] <;> omega""")

    # Letter only. The second call deliberately misclassifies a collection
    # letter as a submission to identify the false positive this would create.
    prove("railLetterMisclassification",
          [letter > end, letter < today, today <= service + 45],
          z3.And(z3.Not(bar(False, letter, end)), bar(True, letter, end)), """
    (service letter today : Nat) (late : service + 30 < letter)
    (afterLetter : letter < today) (waiting : today ≤ service + 45) :
    Draft.R3082725L569.supports true false false 0 true service (service+30) false letter today = false ∧
    Draft.R3082725L569.supports true false false 0 true service (service+30) true letter today = true := by
  simp [Draft.R3082725L569.supports] <;> omega""")

    # Committee case 10424, paragraph 11. Two interpretations of an ordered
    # payment period. Its effect on the criminal deadline is left undecided.
    prove("railAppealOrderSensitivity",
          [order >= service + 45, today > order, today <= order + 45],
          z3.And(z3.Not(bar(False, 0, end)), bar(False, 0, order + 45)), """
    (service order today : Nat) (later : service + 45 ≤ order)
    (afterOrder : order < today) (withinOrder : today ≤ order + 45) :
    Draft.R3082725L569.supports true false false 0 true service (service+30) false 0 today = false ∧
    Draft.R3082725L569.supports true false false 0 true service (order+45) false 0 today = true := by
  simp [Draft.R3082725L569.supports] <;> omega""")
    return {"gap_R3082725L569_9": names}
