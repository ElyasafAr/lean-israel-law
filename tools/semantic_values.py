"""Review quantitative facts against source language and the entire trigger.

The source pass records units and magnitudes, even in Boolean-only drafts.
The probe pass tests one-unit changes over natural inputs and checks submitted
example pairs. The modified facts may describe an invalid date or a case
that cannot arise in practice.
The closer readings below disambiguate the previous literal screen using the
quoted provision, effect, measurement origin and draft limits.
"""
import ast
from decimal import Decimal
import re

from translation_numbers import _NUMBER


# One entry per draft, including both branches where two fragments were flagged.
# The anchor is a substring of the reviewed expression. Drift reopens a check.
_READINGS = {
    "R2933984L26": ("daysSinceEarlierOfSigningOrStart > 60",
        "The effect is overdue repair. Start at the earlier of signing and lease commencement. The draft also asks whether the effective last day passed."),
    "R2933984L45": ("monthsSinceNotice > 9",
        "The effect concerns a tenant remaining after the notice period. A count above nine whole months leaves the days between months nine and ten unanswered."),
    "R2934206L49": ("members > 12",
        "The question is whether the roster exceeds twelve members. The thirteenth member triggers the excess."),
    "R2934206L90": ("daysSinceFinal > 21",
        "Missing the filing deadline needs more than 21 days from finality, no filing and expiration of the adjusted deadline."),
    "R2963236L100": ("wholeMonths > 3",
        "The effect is exceeding the temporary permit cap of three months. Only proposals for whole months are compared."),
    "R2963236L150": ("longestRestMinutes < 2160",
        "The trigger detects insufficient continuous rest. A full 36 hours is 2,160 minutes, so it triggers strictly below that duration."),
    "R2963882L30": ("daysSinceKnown > 30",
        "The effect is missing notice. The adult and youth time limits are 30 and 7 days respectively. Employment duration is a separate gate. The draft omits calendar adjustments."),
    "R2963882L36": ("effectiveDueDay >= 14",
        "Fourteen days is the earliest effective deadline. The draft compares elapsed days from another candidate’s acceptance with that adjusted deadline."),
    "R2966242L112": ("effectiveReceiptDueDay >= 60",
        "The draft tests expiry. The 60-day receipt period can be extended to 90. The independent one-year clock is supplied externally."),
    "R2966242L127": ("daysSinceDeductedWageDate > 21",
        "Each 21-day branch tests nonpayment after the deadline. The start differs between a required deduction and a direct contribution."),
    "R2966242L200": ("daysSinceDeterminingDay > 30",
        "The draft asks about a missing transfer after 30 days from the determining day. A shifted last day is expressly excluded."),
    "R2966242L24": ("monthsToPresentation < 2",
        "Presentation exactly two months after delivery and presentation one day later can share the same month count. The draft deliberately leaves that boundary open."),
    "R2967511L7": ("daysAlreadyCounted < 8",
        "The effect adds one day. Seven already counted permits an eighth. The employee’s accrued balance is assumed sufficient."),
    "R3008074L52": ("completedMonthsSinceBirth",
        "The nine-month period requires a calendar anniversary. The prior draft merged that date with the next day."),
    "R3011349L67": ("daysSinceDelivery >= lastDay",
        "The deemed demand arises at the end of the final day. This counter measures completed days and the adjusted last day cannot be below 30."),
    "R3011349L83": ("daysSinceDemandDelivered > 30",
        "The unpaid sanction is overdue only after the 30-day period and after the effective payment window ends."),
    "R3079892L255": ("businessDaysSinceRequest > 5",
        "The trigger is absent or late written reasons for refusal. Both branches count business days and distinguish day five from day six."),
    "R3079892L370": ("daysBeforePeriodStart >= 30",
        "Lead time runs backwards from the start of the period. Thirty days before is timely and 29 is late."),
    "R3081331L135": ("daysFromClaimToPaymentOrNow > 30",
        "The test is late payment of undisputed benefits. Day 30 is within the period. A last-day shift is separately excluded."),
    "R3081331L156": ("yearsElapsed == 5 and extraDays >= 1",
        "The three- and five-year filing windows use the anniversary plus residual days. Exactly five years is distinct from five years and one day."),
    "R3081331L46": ("daysSinceDelivery > 15",
        "Deemed agreement requires no timely written refusal. The proposal’s 30-day lead time and the insurer’s 15-day response period run in opposite directions."),
    "R3084725L1040": ("hoursBeforeMeeting >= 48",
        "The filing clock counts back from the meeting. Exactly 48 hours qualifies. A justified late filing is a separate route."),
    "R3084725L1049": ("hoursBeforeMeeting >= 24",
        "Notice of reassessed voting value needs at least 24 hours of lead time. Proximity to the trustee’s decision remains separate."),
    "R3084725L416": ("hoursBeforeMeeting >= 24",
        "An ordinary ballot must reach the trustee at least 24 hours before the meeting. The draft uses receipt as the event."),
    "R3084725L419": ("hoursBeforeMeeting >= 12",
        "The ordinary online ballot cutoff is 12 hours before the meeting. The draft excludes an earlier cutoff ordered by the commissioner."),
    "R3084725L452": ("hoursBeforeHearing >= 48",
        "An objection needs 48 hours of lead time before the early hearing. The 24-hour response requirement is a different act."),
    "R3084725L519": ("daysBeforeHearing >= 14",
        "An invitation served at least 14 days before the hearing meets the last permitted service date."),
    "R3084725L574": ("hoursBeforeHearing >= 48",
        "The individual responds at least 48 hours before the early hearing. The creditor’s later response has a separate cutoff."),
    "R3084928L284": ("daysSincePriorEnd > yearLengthDays",
        "The waiting period starts from the prior leave’s end. A caller supplies the length of the calendar year and the draft tests after its last day. The measurement event remains external."),
    "R3084928L32": ("effectiveDueDay >= 3",
        "Three days sets a floor on the adjusted deadline. Actual written refusal must arrive on or before that deadline."),
    "R3085755L214": ("noticeDaysBeforeEnd >= 90",
        "The option notice counts backwards from the lease end. Giving 90 days of notice satisfies this timing condition."),
    "R3085776L184": ("daysSinceIntentNoticeDelivered > 30",
        "Deemed delivery follows the end of the 30-day argument period. The draft requires that the actual window has closed."),
    "R3085776L61": ("daysSinceTrigger > 30",
        "The draft detects failure to apply for release after the 30-day period. The triggering event is supplied by the caller."),
    "R3085776L98": ("daysSinceRealization > 7",
        "The guarantor’s application is missing after seven days from realization. A shifted last day is excluded."),
    "R3098661L1041": ("floorsServed > 4",
        "More than four floors served triggers the general reentry rule. Four floors of separation concerns the distinct locking exception."),
    "R3098661L2808": ("maxAdjacentCm <= 300",
        "The cluster definition allows at most three metres between neighbours. Strictly below three metres defines an attached pair. A 300 cm cluster boundary is consistent."),
    "R3099032L143": ("daysSinceGiven > daysInYear",
        "The award’s ordinary validity period is a calendar year. The draft asks whether it expired and separately tests a shorter fixed period."),
    "R3099032L261": ("periodDays >= 7",
        "Seven days is the minimum length of the response window. The elapsed period must then exceed the supplied window before referral."),
    "R3099035L1126": ("yearsSinceOrder >= 3",
        "The term must exceed three years or be indefinite. That is a separate input from completing three years since the order."),
    "R3099043L1009": ("completedDays >= responseWindowDays",
        "The 45-day window can extend to 90. Only completed days count, so the effect starts when the last day has ended."),
    "R3099043L459": ("fullMonthsFromLatest == 4 and extraDaysFromLatest == 0",
        "Cancellation includes the four-month anniversary of the latest event. The residual day count distinguishes the following day."),
    "R3104344L122": ("dailyOvertimeMinutes <= 240",
        "Permission requires at most four overtime hours in the day and 100 in the year. The corresponding minute caps are 240 and 6,000."),
    "R3104344L24": ("hoursWorked > 8",
        "The draft tests exceeding the ordinary eight-hour limit in whole hours. The permitted maximum itself does not trigger excess."),
}

_LIMITED = {"R2933984L45", "R2963236L100", "R2963882L30", "R2966242L24",
            "R3084928L284", "R3104344L24"}

# Literal measurements only. Do not treat a citation, date fragment or
# fractional notation as a threshold. 0.9 m, for instance, can mean 90 cm.
_NUMBERS = {**_NUMBER, "ארבעים": 40, "חמישים": 50, "מאה": 100,
            "ארבעים וחמש": 45, "עשרים וחמש": 25, "שלושה עשר": 13}
_MEASURE = re.compile(
    r"(?<![\d.,א-ת])(?:[בו]?מ[־-]?)?("
    + "|".join(sorted(_NUMBERS, key=len, reverse=True)) +
    r"|\d+(?:,\d{3})*(?:\.\d+)?)\s+"
    r"(ימי עסקים|ימי עבודה|שעות|דקות|ימים|יום|שבועות|חדשים|חודשים|שנים|שנה|"
    r"מטרים|סנטימטרים|מילימטרים|מטר|אחוזים|אחוז|ש[\"״]ח|שקלים|ליטרים|קומות|איש|אנשים)(?![א-ת])")
_UNIT = {
    "שעות": {"hour": 1, "minute": 60}, "דקות": {"minute": 1},
    "ימים": {"day": 1}, "יום": {"day": 1}, "ימי עסקים": {"businessday": 1},
    "ימי עבודה": {"workingday": 1}, "שבועות": {"week": 1, "day": 7},
    "חדשים": {"month": 1}, "חודשים": {"month": 1},
    "שנים": {"year": 1, "month": 12}, "שנה": {"year": 1, "month": 12},
    "מטרים": {"meter": 1, "cm": 100, "mm": 1000}, "סנטימטרים": {"cm": 1, "mm": 10},
    "מילימטרים": {"mm": 1}, "מטר": {"meter": 1, "cm": 100, "mm": 1000},
    "אחוזים": {"pct": 1, "percent": 1, "basispoints": 100},
    "אחוז": {"pct": 1, "percent": 1, "basispoints": 100},
    'ש"ח': {"shekel": 1, "nis": 1, "agorot": 100},
    "שקלים": {"shekel": 1, "nis": 1, "agorot": 100},
    "ליטרים": {"liter": 1}, "קומות": {"floor": 1},
    "איש": {"occupant": 1, "people": 1}, "אנשים": {"occupant": 1, "people": 1},
}


def _bounds(draft):
    """Find single-variable bounds and exact example pairs straddling an edge."""
    tree = ast.parse(draft["when"], mode="eval")
    records = []
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Compare) and isinstance(n.left, ast.Name)
                and isinstance(n.comparators[0], ast.Constant)):
            continue
        name, value = n.left.id, n.comparators[0].value
        before = isinstance(n.ops[0], (ast.Lt, ast.GtE, ast.Eq, ast.NotEq))
        after = isinstance(n.ops[0], (ast.Gt, ast.LtE, ast.Eq, ast.NotEq))
        matching = []
        for delta in ([-1] if before and value else []) + ([1] if after else []):
            for i, x in enumerate(draft["examples"]):
                if x["input"][name] != value:
                    continue
                modified = dict(x["input"], **{name: value + delta})
                for j, y in enumerate(draft["examples"]):
                    if y["input"] == modified and x["supports"] != y["supports"]:
                        matching.append([i, j])
        records.append(dict(field=name, value=value, expression=ast.unparse(n), pairs=matching))
    return records


def _measurements(quote, bounds):
    """Record possible unit-compatible comparisons. Context must still agree."""
    results = []
    for m in _MEASURE.finditer(quote):
        raw, unit = m.groups()
        if quote.rfind("[[", 0, m.start()) > quote.rfind("]]", 0, m.start()):
            continue
        amount = Decimal(_NUMBERS[raw] if raw in _NUMBERS else raw.replace(",", ""))
        candidates = []
        for b in bounds:
            for part, multiplier in _UNIT[unit.replace("״", '"')].items():
                if part in b["field"].lower() and amount * multiplier == b["value"]:
                    candidates.append(b["expression"])
                    break
        results.append(dict(source=m.group(), matches=candidates))
    return results


def _influence(draft):
    """Can incrementing this input by one add support, remove it, or both?"""
    if "Nat" not in draft["facts"].values():
        return {}
    import z3
    from discovery_solver import translate
    facts = draft["facts"]
    symbols = {k: (z3.Int if t == "Nat" else z3.Bool)(f"x{i}")
               for i, (k, t) in enumerate(facts.items())}
    trigger = translate(draft["when"], facts, symbols)
    solver = z3.Solver()
    solver.set(timeout=10000)
    solver.add(*(x >= 0 for x in symbols.values() if z3.is_int(x)))
    traces = {}
    for name, x in symbols.items():
        if not z3.is_int(x):
            continue
        step = z3.substitute(trigger, (x, x+1))
        outcomes = []
        for state, direction in ((False, "enables"), (True, "blocks")):
            result = solver.check(trigger == state, step != state)
            if result == z3.unknown:
                raise ValueError(f"Unknown numeric direction for {name}")
            if result == z3.sat:
                outcomes.append(direction)
        traces[name] = outcomes
    return traces


def _reading(key, draft):
    anchor, text = _READINGS[key]
    if key == "R2966242L200" and "daysSinceDeterminingDay > 31" in draft["when"]:
        return "limited", ("Under the revised reading the wage becomes overdue on day 1. The 30 days "
                           "end on day 31, so the first ordinary late day is 32. The previous reading "
                           "started one day earlier. A shifted last day remains outside the model.")
    status = "limited" if key in _LIMITED else "covered"
    if anchor not in draft["when"]:
        return "review", "The predicate changed. Recheck the recorded boundary reading."
    if key == "R3008074L52":
        if "extraDays == 0" not in draft["when"] or "10(b)" not in draft["limits"]:
            return "review", "Check the nine-month anniversary and the reference to Interpretation Law §10(b)."
        text += " The revised predicate includes the anniversary with zero residual days under the stated reading of §10(b)."
    if key in ("R3081331L156", "R3084928L284", "R3099032L143"):
        if "10(b)" not in draft["limits"]:
            return "review", text + " Clarify the §10(b) calendar-year convention in the notes."
        text += " The notes distinguish the calendar-year rule in §10(b)."
    return status, text


def review(drafts, packets):
    """Return a per-draft value review. Pair indices refer to zero-based examples."""
    reviews = {}
    for key, draft in drafts.items():
        packet = packets[key]
        quote = draft["quote"]
        pos = packet["text"].index(quote)
        first = packet["line"] + packet["text"][:pos].count("\n")
        lines = list(range(first, first + quote.count("\n") + 1))
        bounds = _bounds(draft)
        measures = _measurements(quote, bounds)
        traces = _influence(draft)
        status = "info"
        parts = []
        if key in _READINGS:
            status, text = _reading(key, draft)
            parts.append(text)
        if traces:
            groups = {}
            for name, outcomes in traces.items():
                direction = {("enables",): "can add support", ("blocks",): "can remove support",
                             ("enables", "blocks"): "can do either", (): "never changes support"}[tuple(outcomes)]
                groups.setdefault(direction, []).append(name)
                if not outcomes:
                    status = "review"
            parts.append("One-unit increases with all other inputs fixed — " +
                         ". ".join(", ".join(names) + " " + mode for mode, names in groups.items()) + ".")
        if bounds:
            paired = sum(bool(b["pairs"]) for b in bounds)
            parts.append(f"Direct comparisons with examples that reverse the outcome by one step at the boundary · {paired}/{len(bounds)}.")
        if measures:
            matched = sum(bool(m["matches"]) for m in measures)
            if traces:
                parts.append(f"Measured quantities with a possible match by unit and value · {matched}/{len(measures)}.")
            else:
                parts.append("The quotation contains a measured quantity. The Boolean draft leaves its calculation or applicability to the caller.")
        if not parts:
            parts.append("No numeric input or recognized measured quantity. Dates, amounts or periods may still be implicit in Boolean facts.")
        reviews[key] = [dict(status=status, note=" ".join(parts), lines=lines,
                             influence=traces, bounds=bounds, measures=measures,
                             closeReading=key in _READINGS,
                             originalFlags=(2 if key in {"R2963882L30", "R2966242L127", "R3008074L52"}
                                            else int(key in _READINGS)))]
    return reviews
