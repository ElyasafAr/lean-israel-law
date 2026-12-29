"""Additional controls on the pinned planning and building rules, within stated scope."""
import z3

from validation import require


def append_checks(parsed, code):
    checks = {}

    def controls(proof, name, scenarios):
        key = proof.split("_")[1]
        fields, domain, result = parsed[key]
        solver = z3.Solver()
        solver.add(*domain)
        statements = []
        for args, expected in scenarios:
            assignments = [v == a for v, a in zip(fields.values(), args, strict=True)]
            require(solver.check(*assignments) == z3.sat and
                    solver.check(*assignments, result != expected) == z3.unsat,
                    f"Planning control drift {name} {args}")
            call = " ".join(str(a).lower() for a in args)
            statements.append(f"Draft.{key}.supports {call} = {str(expected).lower()}")
        body = " ∧\n    ".join(statements)
        code.append(f"theorem {name} :\n    {body} := by decide +kernel")
        checks[proof] = [name]

    # Use actual subregulations of 2 and independently test the displacement proviso.
    controls("gap_R3024042L925_1", "licensingSubregulations", [
        ([True, 2, 1, False], False), ([True, 2, 2, False], True),
        ([True, 2, 2, True], False)])
    # Real dates instead of the search's impossible YYYYMMDD = 0.
    controls("gap_R3098661L4679_4", "hotelAlterationDates", [
        ([True, 20080101, False, True, item, 0, 0, 20210524, day, 20210524], expected)
        for item, day, expected in [(4, 20210523, True), (5, 20210523, False),
                                    (6, 20210523, True), (5, 20210524, True)]])
    controls("gap_R3098661L534_6", "courtyardRatio", [
        ([True, True, False, False, True, length, 301, 1100, 200, 90, True], flag)
        for length, flag in [(451, True), (452, False)]])
    controls("gap_R3098661L7931_3", "earthworkEqualMeans", [
        ([True, True, True, 100, 100, height], height == 0) for height in (0, 1)])
    checks["gap_R3098661L7931_4"] = ["earthworkEqualMeans"]
    controls("gap_R3099041L1021_10", "districtFilingDeadline", [
        ([True, False, False, 100, 10, 1, True, False, 1, 30, day, 35], expected)
        for day, expected in [(0, True), (29, False), (30, False), (31, True)]])
    # Local decision day 10, within five years. Separate before and after events.
    controls("gap_R3099041L357_10", "publicHousingTermination", [
        ([True, True, 1, False, True, True, True, 1, 1827, 10, decision, lapse], expected)
        for decision, lapse, expected in [(0, 0, True), (9, 0, False), (11, 0, True),
                                         (0, 9, False), (0, 11, True)]])
    checks["gap_R3099041L357_11"] = ["publicHousingTermination"]
    controls("gap_R3099041L3909_8", "preventionOrderApproval", [
        ([True, True, True, True, True, 1, 200, 366, day, approved, 368 if approved else 0, False], expected)
        for day, approved, expected in [(366, False, True), (367, False, False),
                                        (369, False, False), (369, True, True)]])

    # 8.60 imports 3.1.2.7(3). Adjacent levels on an internal accessible egress
    # route, no doorway, no relief. This is only the general means-of-passage test.
    fields, domain, lift_flag = parsed["R3098661L6024"]
    solver = z3.Solver()
    solver.add(*domain, *(v == (True if k == "newPublicBuildingInternalRoute"
                                else 2500 if k == "differenceMm" else False)
                          for k, v in fields.items()))
    slope, stairs = z3.Bools("hasSlopingPassage hasStairs")
    general_flag = z3.And(fields["differenceMm"] > 15,
                          z3.Not(z3.Or(slope, stairs, fields["rampInstalled"])))
    require(solver.check() == z3.sat and
            solver.check(z3.Or(lift_flag, general_flag != z3.And(z3.Not(slope), z3.Not(stairs)))) == z3.unsat,
            "8.60 equality or 3.1.2.7 passage rule changed")
    code.append("""
-- No doorway, relief, lift, platform or ramp. The stairs alternative is
-- limited to 3.1.2.7(3). It does not establish accessibility under 8.60.
def missingGeneralPassage (mm : Nat) (slope ramp stairs : Bool) : Bool :=
  decide (mm > 15) && !(slope || ramp || stairs)

theorem levelChangeAt250 (slope stairs : Bool) :
    Draft.R3098661L6024.supports true 2500 false false false false false false false false false false = false ∧
    missingGeneralPassage 2500 slope false stairs = (!slope && !stairs) := by
  cases slope <;> cases stairs <;> decide +kernel
""")
    checks["gap_R3098661L6024_1"] = ["levelChangeAt250"]

    # 254ח(e), only the appeal branch on a judicial stop order. The
    # assumption of continued work in (d) has no role in this branch.
    fields, domain, demolition = parsed["R3099041L4091"]
    solver = z3.Solver()
    solver.add(*domain, fields["proceedingUnderSubsectionA"],
               fields["orderSection"] == 236, z3.Not(fields["isDemolitionOrder"]))
    appeal, work = z3.Bools("judicialStopAppeal concernsProhibitedWork")
    stop = z3.And(appeal, fields["orderSection"] == 236, work)
    require(solver.check(stop) == z3.sat and solver.check(demolition) == z3.unsat and
            solver.check(z3.Or(demolition, stop) != z3.And(appeal, work)) == z3.unsat,
            "Section 236 stop appeal routed to the wrong test")
    code.append("""
-- Section 254ח(e), limited to an appeal concerning a judicial stop order
-- under section 236 for prohibited work. No conclusion for other stay bars.
def stopAppealBar (sectionNo : Nat) (appeal work : Bool) : Bool :=
  decide (sectionNo = 236) && appeal && work

theorem stopOrderStay (continued appeal work : Bool) :
    Draft.R3099041L4091.supports true false 236 continued = false ∧
    stopAppealBar 236 appeal work = (appeal && work) := by
  cases continued <;> cases appeal <;> cases work <;> decide +kernel
""")
    checks["gap_R3099041L4091_2"] = ["stopOrderStay"]

    # Sixth Schedule 5(a)(1א) vs (1ב). First period, qualifying private land
    # in a northern district, appraisal 5000, ceiling 4500. Use the exact
    # monthly price for each alternative. Do not assume the council chose one.
    proof = "gap_R3099041L5355_3"
    controls(proof, "councilDiscountControls", [
        ([True, False, True, rate, rent, 4500, True, True, True, False], available)
        for rate, rent, available in [(19, 4050, True), (20, 4000, False),
                                      (21, 3950, True), (9, 4550, False)]])
    fields, domain, local = parsed["R3099041L5355"]
    rate, rent = fields["discountPercent"], fields["monthlyRent"]
    solver = z3.Solver()
    solver.add(*domain, *(v == val for v, val in zip(fields.values(),
               [True, False, True, None, None, 4500, True, True, True, False], strict=True)
               if val is not None), 100 * rent + 5000 * rate == 500000)
    default = z3.And(rate == 20, rent <= 4500)
    require(solver.check(default) == z3.sat and solver.check(local) == z3.sat and
            solver.check(z3.Or(z3.And(default, local),
                         z3.Or(default, local) != z3.And(rate >= 10, rate <= 30))) == z3.unsat,
            "Sixth Schedule discount routes changed")
    code.append("""
-- First period, absent a superseding decision for the default. Other rates
-- test availability of a valid council choice only. All amounts in NIS.
def firstPeriodDefault (rate rent ceiling : Nat) : Bool :=
  decide (rate = 20 ∧ rent ≤ ceiling)

theorem affordableRentRoutes (rate rent : Nat)
    (price : 100 * rent + 5000 * rate = 500000) :
    let base := firstPeriodDefault rate rent 4500
    let localPower := Draft.R3099041L5355.supports true false true rate rent 4500 true true true false
    (base && localPower) = false ∧
      ((base || localPower) = true ↔ 10 ≤ rate ∧ rate ≤ 30) := by
  simp [firstPeriodDefault, Draft.R3099041L5355.supports] <;> omega
""")
    checks[proof].append("affordableRentRoutes")
    return checks
