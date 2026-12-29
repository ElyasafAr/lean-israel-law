"""Local rail. Separate a civil waiting period, an actual submission and an indictment."""
import z3

from validation import require


def append_checks(parsed, code):
    bar_key = "R3082725L569"
    objection_key = "R3082725L684"
    time_key = "R3082725L1110"

    def support(key, *args):
        variables, _, expr = parsed[key]
        return z3.substitute(expr, *[
            (var, z3.BoolVal(val) if isinstance(val, bool) else z3.IntVal(val)
             if isinstance(val, int) else val)
            for var, val in zip(variables.values(), args, strict=True)
        ])

    service, filing, execution, last, receipt = z3.Ints("service filing execution last receipt")
    sent, enough, suitable = z3.Bools("sent enough suitable")
    domain = [v >= 0 for v in (service, filing, execution, last, receipt)]
    names = []

    def prove(name, assumptions, expected, lean):
        solver = z3.Solver()
        solver.add(*domain, *assumptions)
        require(solver.check() == z3.sat and solver.check(z3.Not(expected)) == z3.unsat,
                "Rail timing check failed: "+name)
        code.append("theorem "+name+lean)
        names.append(name)

    # One delivered demand. No payment or challenge, no recorded special reasons.
    def bar(sent, end):
        return support(bar_key, True, False, False, 0, True, service, end, sent, execution, filing)

    payment_end = service + 30
    civil_wait = service + 45
    window = [payment_end < filing, filing <= civil_wait]
    objection = support(objection_key, True, True, True, True, True, service, filing, payment_end)
    expired = support(time_key, True, False, False, service, last, filing)
    prove("railThreeClocks",
          window + [z3.Implies(sent, civil_wait < execution), last >= service + 365],
          z3.And(z3.Not(bar(sent, payment_end)), z3.Not(objection), z3.Not(expired)), """
    (service filing execution last : Nat) (sent : Bool)
    (due : service + 30 < filing) (waits : filing ≤ service + 45)
    (valid : sent = true → service + 45 < execution) (year : service + 365 ≤ last) :
    Draft.R3082725L569.supports true false false 0 true service (service + 30) sent execution filing = false ∧
    Draft.R3082725L684.supports true true true true true service filing (service + 30) = false ∧
    Draft.R3082725L1110.supports true false false service last filing = false := by
  cases sent <;> simp [Draft.R3082725L569.supports, Draft.R3082725L684.supports,
    Draft.R3082725L1110.supports] at * <;> omega""")

    # Eligibility to submit at day 46 does not mean the demand was submitted.
    prove("railSubmissionMatters", [civil_wait < execution, execution < filing],
          z3.And(bar(True, payment_end), z3.Not(bar(False, payment_end))), """
    (service execution filing : Nat)
    (valid : service + 45 < execution) (later : execution < filing) :
    Draft.R3082725L569.supports true false false 0 true service (service + 30) true execution filing = true ∧
    Draft.R3082725L569.supports true false false 0 true service (service + 30) false execution filing = false := by
  simp [Draft.R3082725L569.supports] <;> omega""")

    # The day-only rule abstains at equality. In this restricted setting all
    # other §36(b) grounds are off, and submission under §17 is assumed valid.
    # Use distinct event slots within the day and leave simultaneous acts out.
    submit_slot, file_slot = z3.Ints("submit_slot file_slot")
    prior = z3.Or(execution < filing, z3.And(execution == filing, submit_slot < file_slot))
    code.append("""def railSubmittedBefore (sentDay sentSlot fileDay fileSlot : Nat) : Bool :=
  decide (sentDay < fileDay ∨ (sentDay = fileDay ∧ sentSlot < fileSlot))""")
    prove("railKnownOrder",
          [civil_wait < execution, execution == filing, submit_slot >= 0,
           file_slot >= 0, submit_slot != file_slot],
          z3.And(z3.Not(bar(True, payment_end)),
                 prior == (submit_slot < file_slot), z3.Not(prior) == (file_slot < submit_slot)), """
    (service execution sentSlot fileSlot : Nat) (valid : service + 45 < execution)
    (ordered : sentSlot ≠ fileSlot) :
    Draft.R3082725L569.supports true false false 0 true service (service + 30) true execution execution = false ∧
    (railSubmittedBefore execution sentSlot execution fileSlot = true ↔ sentSlot < fileSlot) ∧
    (railSubmittedBefore execution sentSlot execution fileSlot = false ↔ fileSlot < sentSlot) := by
  simp [Draft.R3082725L569.supports, railSubmittedBefore] <;> omega""")

    # Neither change is presumed. Test a legally supplied deadline extension,
    # and separately a later actual receipt date for an objection under §46ב1.
    later_objection = support(objection_key, True, True, True, True, True, receipt, filing, receipt+30)
    prove("railClockSensitivity", window + [filing <= last,
                                           receipt <= filing, filing <= receipt + 30],
          z3.And(bar(False, last), later_objection), """
    (service filing last receipt execution : Nat)
    (afterDue : service + 30 < filing) (waits : filing ≤ service + 45)
    (extended : filing ≤ last)
    (received : receipt ≤ filing) (inTime : filing ≤ receipt + 30) :
    Draft.R3082725L569.supports true false false 0 true service last false execution filing = true ∧
    Draft.R3082725L684.supports true true true true true receipt filing (receipt + 30) = true := by
  simp [Draft.R3082725L569.supports, Draft.R3082725L684.supports] <;> omega""")

    # A necessary-condition screen only. Neither the screen nor its negation
    # decides criminal liability, the treatment of a late payment or permission.
    code.append("""def railNecessaryChecks (bar stale sufficientEvidence suitableCase : Bool) : Bool :=
  !bar && !stale && sufficientEvidence && suitableCase""")
    passes = z3.And(z3.Not(bar(False, payment_end)), z3.Not(expired), enough, suitable)
    prove("railSeparateProsecutionAssessment", window + [last >= service + 365],
          passes == z3.And(enough, suitable), """
    (service filing last : Nat) (evidence suitable : Bool)
    (due : service + 30 < filing) (waits : filing ≤ service + 45) (year : service + 365 ≤ last) :
    railNecessaryChecks
      (Draft.R3082725L569.supports true false false 0 true service (service + 30) false 0 filing)
      (Draft.R3082725L1110.supports true false false service last filing) evidence suitable =
      (evidence && suitable) := by
  obtain ⟨bar, _, time⟩ := railThreeClocks service filing 0 last false due waits (by simp) year
  simp [railNecessaryChecks, bar, time]""")
    return {"gap_R3082725L569_9": names}
