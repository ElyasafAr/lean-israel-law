"""Conditional refinements and controls for the civil-law interval witnesses."""
import json

import z3

from validation import ROOT, require


def append_checks(parsed, code):
    rows = {r["proof"][4:]: r for r in json.loads(
        (ROOT / "contributions/consequences/gap-baseline.json").read_text())}
    proofs = {}

    def check(ref, label, cases):
        row = rows[ref]
        key, field = row["key"], row["field"]
        x, domain, support = parsed[key]
        claims = []
        for value, expected, overrides in cases:
            inputs = {**row["inputs"], field: value, **overrides}
            require(inputs.keys() == x.keys(), "Civil fact name drift " + ref)
            solver = z3.Solver()
            solver.add(*domain, *(v == inputs[n] for n, v in x.items()))
            require(solver.check() == z3.sat and solver.check(support != expected) == z3.unsat,
                    f"Civil control drift {ref} {inputs}")
            args = " ".join(str(inputs[n]).lower() for n in x)
            claims.append(f"Draft.{key}.supports {args} = {str(expected).lower()}")
        name = "civil_" + label
        code.append(f"theorem {name} :\n    " + " ∧\n    ".join(claims) + " := by decide +kernel\n")
        proofs["gap_" + ref] = [name]

    # Deactivate competing endpoints and retest using genuine Gregorian dates.
    adoption = ("adoptionOrderDay", "otherCourtDecisionDay", "countingForeignJudgmentDay")
    for index, field in enumerate(adoption, 4):
        facts = {f: 0 for f in adoption if f != field}
        facts.update(handoverConsentDay=20250201, askedDay=20250210)
        check(f"R2996600L296_{index}", field, [
            (end, end == 0 or end > 20250210, facts)
            for end in (0, 20250209, 20250210, 20250211)])

    # Keep the draft's day-only result available. In each limited timing scenario,
    # the predicate is replayed on positive, ordered event slots WITHIN the same
    # date. Only temporal comparisons are involved. No time unit or extra deadline.
    code.append("-- Civil timing controls use ordered event slots, not additional calendar days.")
    for ref, label, event in [("R3024225L111_9", "assetApproval", "useDay"),
                              ("R3024225L96_10", "actApproval", "actDay")]:
        check(ref, label, [(approval, approval == 0 or approval > event_slot, {event: event_slot})
                           for approval, event_slot in [(1, 2), (2, 1), (0, 2)]])
    # A complete restriction. Project confirmed notice at deposit to the deposit
    # slot. If no such notice exists, project to 0, regardless of stale notices.
    code.append("""-- For the complete limit only, the input here is actual notification
-- in the deposit transaction, not an inference from notice and filing dates.
def civil_depositNotice (notifiedAtDeposit : Bool) : Nat :=
  if notifiedAtDeposit then 1 else 0""")
    check("R3024225L361_10", "noticeAtDeposit", [(1, False, {}), (0, True, {})])
    code.append("""theorem civil_noticeEvent (atDeposit : Bool) :
    Draft.R3024225L361.supports true true false false false 1 1 2 false true
      (civil_depositNotice atDeposit) = !atDeposit := by
  cases atDeposit <;> decide +kernel""")
    proofs["gap_R3024225L361_10"].append("civil_noticeEvent")
    # Filing before request, between request and reply, after unappended reply.
    check("R3099035L2121_5", "positionBeforeFiling", [
        (filing, filing < 2 or filing > 4, {"requestDay": 2, "positionDay": 4})
        for filing in (1, 3, 5)] + [(5, False, {"requestDay": 2, "positionDay": 4,
                                              "positionAttachedAtFiling": True})])
    # Require positive height for a constant slab, avoid shared faces.
    check("R2962156L80_6", "positiveHeight", [
        (level, level < 1 or level > 3, {"parcelFloor": 1, "parcelCeiling": 3})
        for level in (0, 2, 4)])
    x, domain, support = parsed["R2962156L80"]
    solver = z3.Solver()
    solver.add(*domain, x["parcelFloor"] < x["parcelCeiling"], x["pointInParcelFootprint"],
               x["pointLevel"] > x["parcelFloor"], x["pointLevel"] < x["parcelCeiling"])
    require(solver.check() == z3.sat and solver.check(support) == z3.unsat, "Civil slab interior")
    code.append("""theorem civil_interior (lo hi p : Nat) (h : lo < p) (k : p < hi) :
    Draft.R2962156L80.supports true true true true lo hi p = false := by
  simp [Draft.R2962156L80.supports] <;> omega""")
    proofs["gap_R2962156L80_6"].append("civil_interior")
    for ref, flag in [("R3099043L1578_1", "gregorianLeapYear"),
                      ("R3099043L1586_1", "gregorianLeapYear"), ("R3099043L1589_3", "leapYear")]:
        check(ref, "leapDay_" + ref, [(2, day <= 29, {flag: True, "day": day})
                                       for day in (28, 29, 30, 31)])
    check("R3099035L1141_8", "dischargeChronology", [
        (end, end == 0 or end > 20251231, {"rehabOrderYmd": 20230101, "periodLastYmd": 20251231,
                                          "asOfYmd": 20260102})
        for end in (0, 20251230, 20260101)])
    check("R2962156L913_4", "existingRight", [
        (end, end == 0 or end >= 19700101, {"rightStartDate": 19680101})
        for end in (0, 19691230, 19700101)])
    check("R3099043L1084_2", "sanctionReduced", [(4, reduced, {"sanctionReduced": reduced})
                                                 for reduced in (True, False)])
    check("R3079892L364_4", "repaymentChoice", [(day, day in (1, 10, 15), {})
                                                for day in range(1, 32)])
    check("R3084725L978_2", "committeeSize", [
        (n, not directed and not 3 <= n <= 5, {"courtDirectedOtherwise": directed})
        for directed in (False, True) for n in range(2, 7)])
    # Isolate the disputed exclusion with all other eligibility conditions fixed.
    check("R2996634L281_2", "tribunalApplication", [
        (para, para != 5 and not higher and not exempt,
         {"higherItemApplies": higher, "exempt": exempt})
        for para in range(1, 16) for higher, exempt in [(False,False),(False,True),(True,False)]])
    return proofs
