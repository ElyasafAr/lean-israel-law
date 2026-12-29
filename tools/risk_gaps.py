"""Screen single-draft predicates for interior holes along one natural input.

Holding the other fields constant does not guarantee a coherent legal scenario.
False may be an intended exception, the absence of a defect, an out-of-domain
date, or a different statutory branch. Only the scoped checks interpret a hit.
"""
import z3

from validation import require


def _hole(solver, key, field, variables, domain, trigger, code):
    x = variables[field]
    lo, hi = z3.Ints("gapLow gapHigh")
    solver.reset()
    solver.set(timeout=10000)
    solver.add(*domain, lo >= 0, lo < x, x < hi, z3.Not(trigger),
               z3.substitute(trigger, (x, lo)), z3.substitute(trigger, (x, hi)))
    result = solver.check()
    require(result != z3.unknown, f"Unresolved gap test {key}/{field}")
    if result == z3.unsat:
        return None
    model = solver.model()
    # Prefer a point whose two immediate neighbours both trigger.
    adjacent = solver.check(lo + 1 == x, x + 1 == hi)
    require(adjacent != z3.unknown, f"Unresolved adjacent gap {key}/{field}")
    if adjacent == z3.sat:
        model = solver.model()

    def decode(v):
        n = model.eval(v, model_completion=True)
        return z3.is_true(n) if z3.is_bool(v) else n.as_long()

    values = [decode(v) for v in (lo, x, hi)]
    inputs = {n:decode(v) for n,v in variables.items() if n != field}
    proof = f"gap_{key}_{list(variables).index(field)}"
    tests = [f"({values[0]} : Nat) < {values[1]}", f"({values[1]} : Nat) < {values[2]}"]
    for value, outcome in zip(values, ("true", "false", "true")):
        args = " ".join(str(value if n == field else inputs[n]).lower() for n in variables)
        tests.append(f"Draft.{key}.supports {args} = {outcome}")
    code.append(f"theorem {proof} : " + " ∧ ".join(tests) + " := by decide +kernel")
    return dict(field=field, values=values, inputs=inputs, proof=proof)


def _cases(parsed, code):
    # Keep device choice distinct from the duty to provide an accessible route.
    # Item 3.1.2.7(3) lies outside the bevel-only draft R3098661L878.
    # The extra premise in 8.123(a) is independent of the failure predicate in 8.60.
    v, domain, defect = parsed["R3098661L6024"]
    n = v["differenceMm"]
    solver = z3.Solver()
    solver.add(*domain)
    require(solver.check(n == 2500, defect) == z3.unsat, "Endpoint is now covered")
    solver.add(v["newPublicBuildingInternalRoute"])
    solver.add(*(z3.Not(flag) for k, flag in v.items()
                 if k not in ("differenceMm","newPublicBuildingInternalRoute")))
    require(solver.check(defect != z3.And(n > 15, n != 2500)) == z3.unsat and
            all(solver.check(n == h) == z3.sat for h in (2499,2500,2501)),
            "Changed lift bands")
    w, limits, shortage = parsed["R3098661L6219"]
    solver.add(*limits, n == 2500, w["paragraphAAreaBasis"], w["accessibleLifts"] == 0,
               w["areaM2"] == 5001)
    need = w["newPublicBuildingNeedingLift"]
    require(solver.check(need != shortage) == z3.unsat and
            all(solver.check(need == b) == z3.sat for b in (True,False)),
            "Unverified two-lift premise")

    # Test distinct filing days only. No intra-day ordering follows from these dates.
    v, domain, barred = parsed["R3082725L569"]
    solver = z3.Solver()
    day = v["filingDay"]
    solver.add(*domain, v["forSection36aOffence"], z3.Not(v["specialReasonsRecorded"]),
               z3.Not(v["chargePaid"]), v["paidDay"] == 0, v["demandDelivered"],
               v["demandDay"] == 0, v["lastPayDay"] == 30, v["sentToExecution"],
               v["executionDay"] == 32, day > 0, day != 32)
    require(solver.check(z3.Not(barred) != (day == 31)) == z3.unsat and
            all(solver.check(day == d) == z3.sat for d in (30,31,33)),
            "Railway intervals changed")

    # The 14-child row is a baseline in the schedule, not an exemption.
    v, domain, scaling = parsed["R2932109L365"]
    solver = z3.Solver()
    count = v["disabledToddlers"]
    solver.add(*domain, v["isRehabDaycare"], count > 0)
    require(solver.check(z3.Not(scaling) != (count == 14)) == z3.unsat and
            all(solver.check(count == k) == z3.sat for k in (13,14,15)),
            "Staffing interval changed")
    code.append("""
-- Pinned Schedule II item 8.60. Silence of the specific defect at exactly 250 cm.
theorem gapLiftEndpoint (building lift platform ramp alternate synagogue excepted
    relief bars rampRelief liftRelief : Bool) :
    Draft.R3098661L6024.supports building 2500 lift platform ramp alternate synagogue
      excepted relief bars rampRelief liftRelief = false := by
  simp [Draft.R3098661L6024.supports]

theorem gapLiftBands (mm : Nat) :
    Draft.R3098661L6024.supports true mm false false false false false false false false false false = true
      ↔ 15 < mm ∧ mm ≠ 2500 := by
  simp [Draft.R3098661L6024.supports]

-- The upstream need for a lift must be supplied, not inferred from an absent defect.
theorem gapTwoLiftPremise (need : Bool) :
    Draft.R3098661L6219.supports need 5001 0 true = need := by
  cases need <;> decide +kernel

-- Separate hypothetical filing dates, not three attempted prosecutions.
theorem gapRailwayDays (d : Nat) (afterDemand : 0 < d) (differentDay : d ≠ 32) :
    Draft.R3082725L569.supports true false false 0 true 0 30 true 32 d = false ↔ d = 31 := by
  simp [Draft.R3082725L569.supports]
  omega

theorem gapStaffingBaseline (n : Nat) (positive : 0 < n) :
    Draft.R2932109L365.supports true n = false ↔ n = 14 := by
  simp [Draft.R2932109L365.supports, positive]
""")
    return [
        dict(keys=["R3098661L6024","R3098661L6219","R3098661L878"],
             title="Exactly 250 cm falls between the lift clauses",
             titleHe="הפרש של 250 ס״מ בדיוק נופל בין הוראות המעלית",
             reason="With no device or relief, the modeled defect in item 8.60 fires at 2,499 and 2,501 mm. Paragraph (2) stops below 250 cm and (3) starts above it. At exactly 250 cm the specific test is silent. Item 3.1.2.7(3) still addresses passage above 15 mm, beyond the bevel-only draft. At 5,001 m² with no lift, item 8.123(a) depends on a separate lift requirement. Neither compliance nor current legal force follows.",
             reasonHe="ללא מתקן או הקלה, הליקוי לפי פרט 8.60 מתקיים במודל ב־2,499 וב־2,501 מ״מ. פסקה (2) מסתיימת מתחת ל־250 ס״מ ופסקה (3) מתחילה מעליהם. בהפרש המדויק אין הכרעה בבדיקה זו. פרט 3.1.2.7(3) עדיין עוסק במעבר מעל 15 מ״מ, מעבר לטיוטה הבודקת קיטום בלבד. בשטח 5,001 מ״ר וללא מעלית, פרט 8.123(א) תלוי בקיום חובה להתקין מעלית. אין בכך אישור לעמידה בדרישות או קביעה בדבר תוקף הדין כיום.",
             proofs=["gapLiftEndpoint","gapLiftBands","gapTwoLiftPremise"]),
        dict(keys=["R3082725L569","R3082725L327"],
             title="A day between a payment deadline and enforcement",
             titleHe="יום בין מועד התשלום להגשה לביצוע",
             reason="Illustration only. Day 32 is too early under the local rail waiting period in the interval review. Assume an unpaid increased railway charge, demand on day 0, deadline on day 30 and submission for enforcement on day 32. Without recorded special reasons, the modeled section 36(b) bar on indictment applies on days 30 and 33 but is silent on day 31. We exclude same-day ordering and infer no permission to prosecute. Section 17(d) supplies the deadline in the text, outside the fare draft.",
             reasonHe="להמחשה בלבד. יום 32 מוקדם מדי לפי תקופת ההמתנה שנבדקה ברכבת המקומית. נניח שחיוב מוגדל ברכבת לא שולם, הדרישה נמסרה ביום 0, המועד האחרון ביום 30 והדרישה הוגשה לביצוע ביום 32. בהיעדר נימוקים מיוחדים שנרשמו, האיסור על הגשת כתב אישום בסעיף 36(ב) חל במודל בימים 30 ו־33 אך אינו מכריע ביום 31. אין הכרעה בסדר פעולות באותו יום ואין להסיק היתר להעמיד לדין. המועד נלקח מנוסח סעיף 17(ד), מחוץ לטיוטת דמי הנסיעה.",
             proofs=["gapRailwayDays"]),
        dict(keys=["R2932109L365"],
             title="Fourteen toddlers is the staffing baseline",
             titleHe="ארבעה עשר פעוטות הם בסיס תקינת כוח האדם",
             reason="The scaling condition in the rehabilitation daycare schedule fires at 13 and 15 toddlers with disabilities. At 14 the table itself sets the baseline, so no proportional adjustment is needed. This is an intentional distinction.",
             reasonHe="התנאי להתאמת כוח האדם במעון יום שיקומי מתקיים כאשר יש 13 או 15 פעוטות עם מוגבלות. ב־14 הטבלה עצמה קובעת את תקן הבסיס ואין צורך בהתאמה יחסית. זוהי הבחנה מכוונת.",
             proofs=["gapStaffingBaseline"])
    ]


def run(drafts, packets, parsed, payload, code):
    rows = {}
    solver = z3.Solver()
    for key in sorted(drafts):
        variables, domain, trigger = parsed[key]
        fields = [n for n,v in variables.items() if z3.is_int(v)]
        hits = []
        for field in fields:
            hit = _hole(solver, key, field, variables, domain, trigger, code)
            if hit:
                hits.append(hit)
        rows[key] = dict(tested=len(fields), hits=hits)
    hits = [h for row in rows.values() for h in row["hits"]]
    summary = dict(drafts=len(rows), numericDrafts=sum(r["tested"] > 0 for r in rows.values()),
                   fields=sum(r["tested"] for r in rows.values()),
                   hitDrafts=sum(bool(r["hits"]) for r in rows.values()), hits=len(hits),
                   isolated=sum(h["values"][2] == h["values"][0] + 2 for h in hits))
    return dict(summary=summary, rows=rows, findings=_cases(parsed,code))
