"""Controls with specified calendars, schedule amounts and statutory categories."""
import json

import z3

from consequence_audit import DIRECTORY
from validation import require


def append_checks(parsed, code):
    rows = json.loads((DIRECTORY/"gap-baseline.json").read_bytes())
    checks = {}

    def samples(key, name, points):
        variables, domain, trigger = parsed[key]
        cases = [r for r in rows if r["key"] == key]
        require(cases, "Missing baseline "+key)
        tests = []
        for updates, expected in points:
            data = {**cases[0]["inputs"], **updates}
            require(data.keys() == variables.keys(), "Bad control "+name)
            solver = z3.Solver()
            solver.add(*domain, *(variables[f] == val for f, val in data.items()))
            require(solver.check(trigger == expected) == z3.sat, "Unexpected control "+str(data))
            args = " ".join(str(data[f]).lower() for f in variables)
            tests.append(f"Draft.{key}.supports {args} = {str(expected).lower()}")
        code.append("theorem "+name+" :\n    "+" ∧\n    ".join(tests)+" := by decide +kernel")
        for r in cases:
            checks[r["proof"]] = [name]

    samples("R3081404L436", "clinicNoticeCalendar", [
        (dict(directorNoticeDay=1, insuredNoticeDay=1, threeMonthDay=end, actionDay=day), result)
        for end, day, result in [(91,90,True), (91,91,False), (94,90,False)]])
    samples("R3081404L3108", "pregnancyScheduleAmount", [
        (dict(itemAmountNis=33, demandedNis=n), n != 33) for n in (32,33,34)])
    # Distinct synthetic bounds, not current benefit rates.
    for key, field in [("R3103918L2551","rateAgorot"), ("R3103918L2817","dailyAgorot")]:
        samples(key, "range_"+field, [
            ({"minimumAgorot":100,"maximumAgorot":200,field:n}, n < 100 or n > 200)
            for n in (99,100,150,200,201)])
    samples("R3103918L1900", "incapacityFinalGrades", [
        (dict(degreePercent=n), n == 75) for n in (60,65,74,75,100)])
    samples("R2966242L280", "commencementApril", [
        (dict(year=y, month=m, day=d, leapYear=y==1960), ymd >= 19580401)
        for ymd in (19580331,19580401,19600101,19600229,19600301)
        for y,m,d in [(ymd//10000,ymd//100%100,ymd%100)]])
    samples("R3104344L287", "commencementSeptember", [
        (dict(year=y, month=m, day=d), ymd >= 19510928)
        for ymd in (19510927,19510928,19520101,19520229,19520301)
        for y,m,d in [(ymd//10000,ymd//100%100,ymd%100)]])
    samples("R2965464L294", "registrationCategories", [
        (dict(reg40MinimumForThatOpening=n), n != 99) for n in (25,40,80,99,100)])
    samples("R2965464L329", "registrationWindow", [
        (dict(shevatFirstDay=10,periodLastDay=29,registrationDay=n), n in (9,30))
        for n in (9,10,29,30)])
    samples("R2953051L209", "annualReportDates", [
        (dict(reportYear=2024,lastDay=20250630,observationDay=20250702,
              ministerDay=m,financeDay=f), max(m,f)>20250630)
        for m in (20250630,20250701) for f in (20250630,20250701)])
    return checks
