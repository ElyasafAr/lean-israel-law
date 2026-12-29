"""Mechanical split tests and source-specific controls, not legal permission to split.

For every natural-number input, test two positive parts in place of the total.
All other inputs have to be identical across the three calls. This is a stress
test of an input contract. Even a date or an age is a Nat and is tested, so
nothing in the automatic counts estimates how many legal loopholes exist.
"""
import z3

from validation import require


def _literal(value):
    return str(value).lower()


def _screen(key, expr, code):
    variables, domain, total = expr
    names = list(variables)
    numeric = [field for field, v in variables.items() if z3.is_int(v)]
    row = dict(fields=len(numeric), witnesses=[])
    if not numeric:
        return row
    solver = z3.Solver()
    solver.set(timeout=5000)
    a, b = z3.Ints("partA partB")
    solver.add(*domain, a > 0, b >= a)
    for field in numeric:
        index = names.index(field)
        v = variables[field]
        left = z3.substitute(total, (v, a))
        right = z3.substitute(total, (v, b))
        # Both directions are necessary. A positive draft may be a prohibition,
        # a permission, an entitlement, a factual finding or an exemption.
        for fires in (True, False):
            status = solver.check(v == a + b, total == fires, left != fires, right != fires)
            require(status != z3.unknown, f"Unknown split result for {key} {field}")
            if status == z3.unsat:
                continue
            model = solver.model()
            inputs = {n:z3.is_true(model.eval(x, model_completion=True)) if z3.is_bool(x)
                      else model.eval(x, model_completion=True).as_long() for n,x in variables.items()}
            parts = [model.eval(x).as_long() for x in (a, b)]
            require(0 < parts[0] <= parts[1] and sum(parts)==inputs[field], "Invalid partition")
            proof = f"split{key}_{index}_{int(fires)}"
            clauses = [f"0 < {parts[0]}", f"{parts[0]} ≤ {parts[1]}",
                       f"{parts[0]} + {parts[1]} = {inputs[field]}"]
            for amount, flag in ((inputs[field], fires), (parts[0], not fires), (parts[1], not fires)):
                args = " ".join(_literal(amount if n==field else x) for n,x in inputs.items())
                clauses.append(f"Draft.{key}.supports {args} = {_literal(flag)}")
            statement = " ∧\n    ".join(clauses)
            code.append(f"theorem {proof} :\n    {statement} := by decide +kernel")
            row["witnesses"].append(dict(field=field, totalFires=fires, parts=parts, inputs=inputs, proof=proof))
    return row


def run(drafts, packets, parsed, payload, code):
    rows = {key:_screen(key, parsed[key], code) for key in sorted(drafts)}
    findings = _review(parsed, code)
    for key,field,policy in (
        ("R3085755L193","aggregateSecurityAmount","aggregate"),
        ("R3024042L113","faultMinutesIn8To17","aggregate"),
        ("R2935343L38","claimedDays","carry"),
        ("R3087122L15","processingHours","unit"),
    ):
        require(any(case["field"] == field for case in rows[key]["witnesses"]),
                f"Reviewed split missing for {key}")
        rows[key].update(reviewedField=field, treatment=policy)
    all_cases = [case for row in rows.values() for case in row["witnesses"]]
    summary = dict(drafts=len(rows), numeric=sum(row["fields"] > 0 for row in rows.values()),
                   fields=sum(row["fields"] for row in rows.values()),
                   sensitive=sum(bool(row["witnesses"]) for row in rows.values()),
                   totalOnly=sum(case["totalFires"] for case in all_cases),
                   partsOnly=sum(not case["totalFires"] for case in all_cases))
    return dict(rows=rows, findings=findings, summary=summary)


def _review(parsed, code):
    """Check the units against the pinned texts before interpreting a split.

    The general screen asks a local arithmetic question. For each reviewed field,
    test the actual examples and controls separately in both Z3 and Lean.
    """
    def call(key, *args):
        xs, _, predicate = parsed[key]
        require(len(xs) == len(args), f"Arity changed for {key}")
        replacements = [(v, z3.BoolVal(a) if type(a) is bool else z3.IntVal(a) if type(a) is int else a)
                        for v,a in zip(xs.values(), args)]
        return z3.substitute(predicate,*replacements)

    def check(label, *facts):
        solver = z3.Solver()
        solver.set(timeout=5000)
        require(solver.check(z3.Not(z3.And(*facts))) == z3.unsat, f"Split controls failed for {label}")

    # Same lease, fixed monthly rent of 3,000, both securities cost money.
    rent = "R3085755L193"
    a,b,third,three_months = z3.Ints("rentA rentB thirdOfTerm threeMonths")
    over = lambda amount, cap: call(rent, True, True, amount, cap, 9000)
    check(rent, over(8000,6000), z3.Not(over(4000,6000)),
          z3.Not(over(6000,6000)), z3.Not(over(8000,12000)),
          z3.Implies(z3.And(a>=0,b>=0,third>=0,three_months>=0),
                     call(rent,True,True,a+b,third,three_months) ==
                     (a+b > z3.If(third <= three_months,third,three_months))))

    # Covered interruptions in the same 08:00 to 17:00 window for one affected request.
    outage = "R3024042L113"
    lost = lambda minutes: call(outage,True,True,True,minutes)
    check(outage, z3.Not(lost(30)), z3.Not(lost(31)), z3.Not(lost(60)), lost(61),
          z3.Not(call(outage,True,True,False,61)),
          z3.Implies(z3.And(a>=0,b>=0), lost(a+b) == (a+b>60)))

    # No new service accrual between the claims. The first period was paid.
    sick = "R2935343L38"
    months,prior,first,second = z3.Ints("months priorPaid firstPaid secondClaim")
    cap = lambda p,c: call(sick,True,True,60,p,c)
    check(sick, cap(0,50), z3.Not(cap(50,50)), cap(50,40), z3.Not(cap(0,100)),
          z3.Implies(z3.And(months>=0,prior>=0,first>=0,second>0),
                     call(sick,True,True,months,prior+first,second) ==
                     call(sick,True,True,months,prior,first+second)))

    # Ministry of Justice fee procedure 11.1, paragraphs 6 and 12.
    # One combined filing is not multiple request fees. No assertion that an
    # authority must treat two related submissions as independent requests.
    filing, fee, delay = "R3087122L12", "R3087122L15", "R3087122L46"
    check(fee, call(filing,True,False), call(fee,4,False), z3.Not(call(fee,2,False)),
          z3.Not(call(fee,3,False)), z3.Not(call(delay,True,True,False,True)),
          call(delay,True,True,False,False),
          z3.Implies(z3.And(a>0,b>0), z3.And(call(fee,a+b,False),z3.Not(call(fee,a,False)),
                     z3.Not(call(fee,b,False))) == z3.And(a<=3,b<=3,a+b>=4)))

    code.append("""
-- A split is not permission. Reconstruct the legally relevant inputs.
theorem leaseSecurityTotal (a b third threeMonths : Nat) :
    Draft.R3085755L193.supports true true (a+b) third threeMonths = true ↔
      min third threeMonths < a+b := by
  simp [Draft.R3085755L193.supports]
  <;> omega

theorem leaseSecurityExamples :
    Draft.R3085755L193.supports true true 4000 6000 9000 = false ∧
    Draft.R3085755L193.supports true true (4000+4000) 6000 9000 = true ∧
    Draft.R3085755L193.supports true true (3000+3000) 6000 9000 = false ∧
    Draft.R3085755L193.supports true true (4000+4000) 12000 9000 = false := by decide +kernel

theorem outageMinutesTotal (a b : Nat) :
    Draft.R3024042L113.supports true true true (a+b) = true ↔ 60 < a+b := by
  simp [Draft.R3024042L113.supports]

theorem outageMinuteExamples :
    Draft.R3024042L113.supports true true true 30 = false ∧
    Draft.R3024042L113.supports true true true 31 = false ∧
    Draft.R3024042L113.supports true true true (30+30) = false ∧
    Draft.R3024042L113.supports true true true (31+30) = true ∧
    Draft.R3024042L113.supports true true false (31+30) = false := by decide +kernel

theorem sickDaysCarry (months prior first second : Nat) (h : 0 < second) :
    Draft.R2935343L38.supports true true months (prior+first) second =
    Draft.R2935343L38.supports true true months prior (first+second) := by
  have h1 : second ≥ 1 := by omega
  have h2 : first + second ≥ 1 := by omega
  have ht : second + (prior + first) = first + second + prior := by omega
  simp [Draft.R2935343L38.supports, h1, h2, ht]

theorem sickDaysExamples :
    Draft.R2935343L38.supports true true 60 0 50 = true ∧
    Draft.R2935343L38.supports true true 60 50 50 = false ∧
    Draft.R2935343L38.supports true true 60 50 40 = true ∧
    Draft.R2935343L38.supports true true 60 0 100 = false := by decide +kernel

theorem requestFeeUnit (a b : Nat) :
    (Draft.R3087122L15.supports (a+b) false = true ∧
     Draft.R3087122L15.supports a false = false ∧
     Draft.R3087122L15.supports b false = false) ↔
      a ≤ 3 ∧ b ≤ 3 ∧ a+b ≥ 4 := by
  simp [Draft.R3087122L15.supports]
  <;> omega

theorem requestFeeExamples :
    Draft.R3087122L12.supports true false = true ∧
    Draft.R3087122L15.supports (2+2) false = true ∧
    Draft.R3087122L15.supports 2 false = false ∧
    Draft.R3087122L15.supports 3 false = false ∧
    Draft.R3087122L46.supports true true false true = false ∧
    Draft.R3087122L46.supports true true false false = true := by decide +kernel
""")
    return [
        dict(keys=[rent], title="Two guarantees share one cap", titleHe="שתי ערובות ותקרה אחת",
             reason="Under §25י(b) of the Rental and Borrowing Law the qualifying securities are added. At ₪3,000 a month on a covered six-month lease, two ₪4,000 securities each appear below the ₪6,000 cap but together exceed it. Over twelve months the cap is ₪9,000. The statute already addresses this split.",
             reasonHe="סעיף 25י(ב) לחוק השכירות והשאילה מחייב לחבר את הערובות הכרוכות בהוצאה כספית. בשכירות מכוסה של 3,000 ש״ח לחודש לחצי שנה, כל אחת משתי ערובות של 4,000 ש״ח נמוכה מהתקרה של 6,000 ש״ח, אך יחד הן חורגות ממנה. בחוזה לשנה התקרה היא 9,000 ש״ח.",
             proofs=["leaseSecurityTotal","leaseSecurityExamples"]),
        dict(keys=[outage], title="Interrupted downtime counts together", titleHe="תקלה לסירוגין נמדדת במצטבר",
             reason="Under licensing regulation 9(a), count covered minutes of the same fault preventing action for the affected request in one day’s 08:00–17:00 window. Two intervals of 30 minutes do not exclude the day on this ground. A 31-minute interval plus 30 minutes does. Counting each interval separately would miss that protection.",
             reasonHe="לפי תקנה 9(א) לתקנות רישוי בנייה סופרים במצטבר את דקות התקלה המונעת פעולה בבקשה שנפגעה, באותו יום בין 8 ל־17. שתי הפסקות של 30 דקות אינן מוציאות את היום מהמניין בעילה זו. 31 דקות ועוד 30 דקות מוציאות אותו. ספירה נפרדת תחמיץ את ההגנה.",
             proofs=["outageMinutesTotal","outageMinuteExamples"]),
        dict(keys=[sick], title="An earlier payment changes the next claim", titleHe="תשלום קודם משנה את הבקשה הבאה",
             reason="In the whole-day model of Sick Pay Law §4(a), 60 full months give a 90-day ceiling. With no new accrual, after 50 paid days only 40 more fit the ceiling. Reusing a zero balance of prior payments would wrongly pass a second 50-day claim. This checks the cap only.",
             reasonHe="במודל הימים השלמים של סעיף 4(א) לחוק דמי מחלה, לאחר 60 חודשי עבודה מלאים התקרה היא 90 יום. ללא צבירה נוספת, אחרי ששולמו 50 יום נותרו 40. איפוס שגוי של התשלומים הקודמים היה מעביר גם בקשה נוספת ל־50 יום. נבדקה התקרה בלבד.",
             proofs=["sickDaysCarry","sickDaysExamples"]),
        dict(keys=[fee,filing,delay], title="Which work belongs to one information request?",
             titleHe="אילו שעות עבודה שייכות לאותה בקשת מידע?",
             reason="For a timely, nonexempt request, four hours reach the processing fee in regulation 2. Two genuinely separate two-hour requests would not, but each can carry a request fee. Justice Ministry procedure 11.1 §§6 and 12 prevents multiplying request fees for one bundled filing. The model cannot decide whether related filings are independent or how much is owed.",
             reasonHe="בבקשה ללא פטור שטופלה במועד, ארבע שעות מגיעות לסף אגרת הטיפול בתקנה 2. שתי בקשות עצמאיות של שעתיים כל אחת אינן מגיעות אליו, אך בכל אחת עשויה לחול אגרת בקשה. לפי נוהל משרד המשפטים 11.1, סעיפים 6 ו־12, אין להרבות באגרות בקשה בגין פנייה אחת שהוגשה כמקשה אחת. המודל אינו מכריע אם פניות קשורות הן עצמאיות או מה הסכום לתשלום.",
             proofs=["requestFeeUnit","requestFeeExamples"]),
    ]
