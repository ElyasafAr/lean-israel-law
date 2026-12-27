"""Check the direction of each Boolean and compare the draft's modal force with Hebrew.

The cofactor tests concern the support predicate only. An inhibitor of a
prohibition need not establish permission. Modal cues are lexical evidence
for review and cannot infer the effect of a matrix clause from a fragment.
"""
import ast
from collections import defaultdict
import csv
import re

import z3

from discovery_solver import translate
from validation import ROOT, require


def polarity(draft):
    """Ask whether setting a single flag false → true can add or remove support."""
    facts = draft["facts"]
    symbols = {name: (z3.Bool if kind == "Bool" else z3.Int)(f"p{i}")
               for i, (name, kind) in enumerate(facts.items())}
    predicate = translate(draft["when"], facts, symbols)
    solver = z3.Solver()
    solver.set(timeout=10000)
    solver.add(*(x >= 0 for x in symbols.values() if z3.is_int(x)))

    def possible(before, after):
        status = solver.check(z3.Not(before), after)
        require(status != z3.unknown, "Inconclusive semantic direction check")
        return status == z3.sat

    result = {}
    for name, x in symbols.items():
        if z3.is_bool(x):
            off, on = (z3.substitute(predicate, (x, z3.BoolVal(b))) for b in (False, True))
            up, down = possible(off, on), possible(on, off)
            result[name] = ("inert", "enables", "blocks", "both")[up + 2 * down]
    return result


# Do not infer a positive permission from "אינו רשאי". Consume negations
# before the positive words. Restrict prohibitions to normative phrases.
_NEG = r"(?:אינ[והםן]|אין (?:הוא|המבטח|אדם)|לא(?: (?:יהיה|תהיה|יהא|יהיו)(?: (?:העובד|מעסיק|התאגיד הבנקאי))?)?) "
_PATTERNS = {
    "forbid": _NEG + r"רשאי(?:ם|ת|ות)?|אסור(?:ים|ות|ה)?|לא (?:יעשה|יטפל|יקבע|יגלה|יגלנו|יתווך|יחל|יתן|יעסיק|יפרסם|ייגבה|יגבה|תוגש|יפלה|יפטר|יחלק|יוטל|ימכור|יתיר|ידרוש|יקבל|יתנה|יסרב)|may not|must not|shall not|is prohibited|is forbidden",
    "deny": _NEG + r"זכאי(?:ם|ת|ות)?|is not entitled",
    "exempt": _NEG + r"(?:חייב|חייבת|חייבים|חייבות)|פטור(?:ים|ות|ה)?|need not|not obliged|not required|is exempt",
    "right": r"זכאי(?:ם|ת|ות)?|is entitled|has a right",
    "permit": r"רשאי(?:ם|ת|ות)?|מותר(?:ת|ים|ות)?|may(?! no longer)|is permitted|is authorized",
    "duty": r"חייב(?:ת|ים|ות)?|חובה|must|shall|is required|has a duty",
}
_MODAL = re.compile(r"\b(?:ו(?=[א-ת]))?(?:" + "|".join(f"(?P<{k}>{v})" for k, v in _PATTERNS.items()) + r")\b", re.I)
_SCOPE = re.compile(r"\b(?:only|separate|excludes?|omits?|omitted|limited|not (?:cover|model)|outside|unmodeled|subject to|not decide|leaves? open|not address|does not|בלבד|רק|נפרד|אינו כולל|לא נבדק)\b", re.I)
_GROUPS = (
    ("all", r"(?:את )?כל (?:אלה|התנאים)|שניים אלה|שני התנאים"),
    ("any", r"אח[דת] (?:מאלה|מהתנאים|מהחלופות)"),
    ("or", r"או"),
    ("except", r"אלא אם(?: כן)?|למעט|זולת אם|פרט ל[א-ת]+|ובלבד"),
)
_MARKERS = [(name, re.compile(r"\b(?:" + pattern + r")\b")) for name, pattern in _GROUPS]


def shape(text):
    """Count joins in negation-normal form. Do not distribute AND over OR."""
    counts = {"all": 0, "any": 0}

    def visit(term, negative=False):
        if isinstance(term, ast.UnaryOp):
            visit(term.operand, not negative)
        elif isinstance(term, ast.BoolOp):
            conjunction = isinstance(term.op, ast.And) != negative
            counts["all" if conjunction else "any"] += len(term.values) - 1
            for child in term.values:
                visit(child, negative)

    visit(ast.parse(text, mode="eval").body)
    return counts


def cues(text):
    return sorted({m.lastgroup for m in _MODAL.finditer(text)})


def catalogue():
    rows = defaultdict(list)
    for path in sorted((ROOT / "contributions/consequences").glob("*.tsv")):
        with path.open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                rows[row["key"]].append(row["mode"])
    return rows


# Case-specific interpretations of the branch selectors and mode differences
# in the pinned snapshot. Retain the disclosed assumptions and the candidates
# for further review separately from mechanically verified Boolean results.
_READINGS = {
    "R2934042L58": "The two readings extend singular to plural and plural to singular. Same-number use is outside this test.",
    "R2934042L61": "The complementary flags select opposite grammatical genders in the two directions of the extension.",
    "R2934136L312": "A request via the payee has its own authentication and consent routes. Check the actor before using the direct-request test.",
    "R2935261L19": "An order by an authority switches from agreement or notice to delivery of the deed to the authority.",
    "R2935343L69": "The sector agreement displaces the consent route. Absent both, the fallback fund has its own terms. Unpaid periods require separate consideration.",
    "R2935355L127": "An agreed expiry replaces the fallback demand and reasonable-time test. Withdrawal and setting particulars are alternative remedies.",
    "R2935448L11": "The request uses one account at a time. Simultaneous charges to both leave accounts are outside the model.",
    "R2935473L48": "The extension changes when the reasonable notice period starts. Compare the extension endpoint with discovery of the breach.",
    "R2935473L97": "An agreed notice method displaces the registered or customary route. The conclusion concerns reliance on the notice.",
    "R2963882L12": "The collective grade-scale route substitutes grade and rank for the usual disclosure of pay and timing.",
    "R2966242L127": "A payroll deduction changes which wage date controls the fund-payment test.",
    "R2966242L248": "A member organization can use the fallback only in the absence of a representative organization at this workplace.",
    "R2970213L26": "An inapplicable item must be marked as such. An applicable item requires accurate particulars.",
    "R2970213L51": "Discoverability selects a delivery-based notice period or the reasonable period after discovery.",
    "R2971162L250": "Presence determines whether the appeal clock starts at the decision or its service.",
    "R2971162L272": "A timely prosecution switches from the suspension deadline to the final judgment. The model assumes proceedings began before lapse.",
    "R2974734L81": "Duress starts the notice clock at its end. Otherwise the relevant event is knowledge of the ground.",
    "R2983589L38": "The draft tests a single affected direction. A return-leg claim has a different share from an outbound claim.",
    "R3084928L344": "The worker can file independently. Availability of a representative organization controls the alternative organizational route.",
    "R3085755L126": "Real estate adds a written-consent requirement and a separate route for unreasonable refusal. Interpret the negative opening clause together with the exceptions.",
    "R3085776L136": "The regulator and institution must be a matching pair for a single order. An allegation alone does not establish a finding.",
    "R3099032L97": "Only one step by the Chief Commissioner is tested, serving personally or appointing a commissioner.",
    "R3099032L143": "An express award period changes the default one-year duration. Rest-day extensions are outside the tested assumptions.",
    "R3099032L170": "The proviso targets a qualifying strike. Keep strike and lockout distinct when assessing the same stoppage.",
    "R3099043L702": "The service flag selects intended performance entirely abroad. The notes define the performance input by intention. The property route uses intended sale.",
    "R3099043L1026": "Paragraphs 37 and 38 select the special repeat-violation window. A prior sanction or conviction is still required.",
    "R3099043L1048": "A warning alone is insufficient. The same provision must be violated again within the applicable ordinary or special period.",
    "R3099043L1475": "The cancellation date depends on whether the written notice arrived during the annual period.",
    "R3001693L60": "A specified start date displaces the signature-date default.",
    "R3001693L66": "A contractual deadline replaces the two-month default. The notes interpret the no-notice condition across both parties.",
    "R3001693L69": "The contractual advance-notice period takes precedence over the statutory default for an indefinite agreement.",
    "R3001693L99": "The direction of the comparison depends on which level benefits the employee. The express restriction is tested separately.",
    "R3001693L180": "The existence of a committee determines which consent route can substitute for organizational consent.",
    "R3008074L8": "Seasonal status selects the consecutive-season route instead of the continuous year for the dismissed employee.",
    "R3008074L29": "Each cessation event belongs to one type of employer. The model leaves seniority and other displacement provisions open.",
    "R3008074L32": "The modeled survivor entitlement imports the service test, using seasons for seasonal workers.",
    "R3008074L52": "The childcare route imports the service test. A worker's seasonal status selects how service is counted.",
    "R3008074L136": "A directly applicable collective agreement displaces the sector fallback for the severance exclusion.",
    "R3011349L86": "Full payment selects the actual payment date. Unpaid balances are checked against elapsed time.",
    "R3023928L73": "The trigger tests precisely one grammatical gender. The draft deliberately leaves the neither-form case open.",
    "R3079892L411": "The clock starts at the request or the additional details, depending on which receipt controls.",
    "R3079892L424": "The reduced tariff selects a different service list. Passing the price-list test settles only this restriction.",
    "R3080133L101": "The individual status and deemed-rate flags determine which credit cost is tested. All routes share the commencement condition.",
    "R3080133L109": "The deemed default interest rate replaces the stated rate where the statutory substitution applies.",
    "R3080133L161": "The commencement date selects the evidentiary regime. The draft treats the particular issue before the court as the relevant proceeding.",
    "R3081331L95": "Either source of knowledge can start the period. When both occur the earlier event controls, so both elapsed times must pass.",
    "R3081331L207": "For a minor or legally incompetent person the representative's consent replaces the ordinary personal consent test.",
    "R3008074L80": "An offer of substitute work is deliberately immaterial. The Hebrew expressly includes the case even when an offer was made.",
    "R3037789L203": "Incorporation is deliberately immaterial. The group rule expressly covers both corporate and unincorporated groups.",
    "R3099032L74": "The Chief Commissioner may propose renewal. The mediator's duty is conditional on the proposal and consent of both sides.",
    "R3098661L7992": "The earlier half-fee exemption is a premise. Sale of all or part of the building triggers the remaining payment.",
    "R3023928L207": "The Commission's discretion to demand information is distinct from the recipient's duty to comply with a qualifying demand.",
    "R3099041L3356": "The authority to prepare lists on approval differs from the duty to do so on demand.",
    "R3079892L479": "The Supervisor's discretion concerns issuing a direction. The bank's duty presupposes a valid direction.",
    "R2934136L171": "A bar on revealing details is an exception to the duty to explain the refusal. Notification itself is a separate question.",
    "R2933984L8": "The quoted entitlement word names a defined category. The outcome tests membership.",
    "R3099035L2314": "The prohibition characterizes the distribution being investigated. The duty falls on the expert examining it.",
    "R3085776L83": "The voucher condition concerns the payment channel alone. It gives no independent answer about security for the buyer.",
}
_CHECK = {
    "R2973093L36": "Test simultaneous dismissal and harm to work conditions. Adding harm with unmet qualifications can defeat an otherwise supported dismissal. Check whether the actions require separate assessments.",
    "R2974734L50": "The pinned damages clause joins two negatives. The draft deliberately treats either failure as sufficient by negating the combined conduct duty. Review a party meeting only one standard.",
    "R2971162L206": "The text uses יתקיים with consent and absent postponement. The mapping records permission to proceed. Check whether it should also require continuation.",
    "R3099032L125": "The committee sets procedure where legislation and regulations are silent. Review whether permission captures the full force of תקבע.",
    "R3099032L238": "The council sets its own procedure on matters left open by regulations. Review whether תקבע also expresses a duty.",
}


# A route can legitimately use only part of a statutory list. These notes
# explain the scope of the finding without treating it as an exhaustive rule.
_LIMITED = {
    "R2934136L115": "The default termination period is tested. Alternative termination events belong to separate routes.",
    "R2935343L81": "Entitlement to another statutory payment is a premise for denial of sick pay. The exclusions qualify which payments count.",
    "R2935473L25": "Each listed enforcement exception is negated. Excluding every alternative requires a conjunction.",
    "R2935473L70": "The counterparty's reimbursement obligation is represented as the injured party's corresponding claim, with the modeled mitigation cap.",
    "R2963236L29": "The employment bar requires the absence of each listed alternative for the child subject to compulsory education.",
    "R2963236L414": "The young person's entitlement underlies the employer's payment duty. The test concerns an unpaid amount.",
    "R2963236L69": "The result concerns the Minister's regulatory authority. A restriction on employment would require the relevant regulation.",
    "R2966242L103": "Mandatory retirement describes the occasion for the timing test. The conclusion concerns whether the pension request was filed in time.",
    "R2966242L74": "The test checks whether a wage payment satisfies the timing and location conditions, including the shift exception.",
    "R2974734L243": "The catalogue treats authority to demand payment as a right of a co-creditor. It assumes two creditors and the equal-share default.",
    "R2974734L59": "The rescission power is represented as the mistaken party's right under the knowledge route. Actual rescission requires additional steps.",
    "R2974734L65": "The right concerns rescission for misleading conduct. The model allows the conduct or nondisclosure route.",
    "R2974734L71": "The right concerns rescission for duress. The good-faith warning qualification is attached to threats.",
    "R2996634L174": "Exemption screens out appellants. The duty belongs to the first nonexempt filer.",
    "R2996634L305": "Absence of a fee exemption is a premise. The outcome verifies the tariff amount for the specified year.",
    "R2996634L309": "The petition must avoid both excluded grounds. Each ground separately defeats this tariff route.",
    "R3008074L133": "Entitlement to the separate statutory benefit is tested as a possible displacement of severance.",
    "R3037789L110": "The underlying vacation-compensation obligation is a premise of the test about payment to the qualifying creditor.",
    "R3079892L364": "The borrowing customer's option is represented as a right. The listed dates and arrears constraint restrict this exercise.",
    "R3079892L389": "The customer's deferral option is represented as a right subject to the specified agreement and event.",
    "R3079892L501": "The test selects the benefit-program notice violation from the sanction list. It requires grounds for the Supervisor's belief.",
    "R3081331L330": "The catalogue distinguishes transfer of the claim and exclusion from the insolvency estate. Both concern the modeled insolvency event.",
    "R3084725L1008": "The draft selects the joint request by two distinct members. Other requesters are separate alternatives.",
    "R3084928L164": "The employee's option to take the parenting hour is modeled as a right on the specified day, subject to consent and declarations.",
    "R3084928L223": "The permit date is tested for admissibility. Earlier effect depends on an established exception and its earliest date.",
    "R3085755L48": "The landlord's repair duty is a premise. The outcome concerns a failure to repair by the deadline.",
    "R3098661L3002": "The table also exempts small residential garages. The draft expressly assumes non-residential premises and tests only the alarm column.",
    "R3099035L1414": "The draft selects judgment-based maintenance of an individual debtor. Other preference exceptions are separate.",
    "R3099035L1535": "The additional-interest classification here concerns only a default surcharge accrued by the opening date.",
    "R3099035L157": "The receivership route selects one alternative for a creditor application. Rebuttal blocks the presumption.",
    "R3099035L2320": "The opinion covers the liquidation comparison in this draft. A third-party sale and other alternatives require separate assessment.",
    "R3099035L2534": "The 18-month opening route is selected. The pre-existing credit alternative is left open.",
    "R3099035L409": "The court acts on its own initiative on the permanent incapacity ground, with the modeled procedural safeguards.",
    "R3099035L444": "For an ordinary sale of a fixed-charge asset the draft selects the secured creditor's consent route.",
    "R3099035L457": "For a sale outside ordinary business the draft tests creditor consent together with the extraordinary sale approval.",
    "R3099035L718": "The petition concerns a due debt. The listed exceptions for debts not yet due are outside the selected branch.",
    "R3099041L2268": "The rule bars creating a permit exemption for the first installation. The exemption is the object of the prohibition.",
    "R3099041L2315": "The draft selects the restriction on additional use under the new plan. The thematic-plan qualification is separately gated.",
    "R3099041L4024": "The draft selects the vote approving an unlawful permit from the list of offenses.",
    "R3099041L4030": "The classification uses the start-approval offense in paragraph (a)(2) as a supplied fact. Other offenses are separate.",
}


def inspect_rule(key, draft, packet, modes):
    """Return a grounded comparison for this one draft, without legal approval."""
    quote = draft["quote"]
    offset = packet["text"].index(quote)
    first = packet["line"] + packet["text"][:offset].count("\n")
    lines = list(range(first, first + quote.count("\n") + 1))
    modal = cues(quote)
    effect = cues(draft["effect"])
    markers = [label for label, pattern in _MARKERS if pattern.search(quote)]
    joins = shape(draft["when"])
    flags = polarity(draft)
    limits = bool(_SCOPE.search(draft["limits"]))
    overlap = set(modes).intersection(modal, effect)
    details = dict(lines=lines, polarity=flags, modes=modes, cue=modal, effectCue=effect,
                   joins=joins, connectors=markers, limitCue=limits)
    subject = ", ".join(sorted(set(modes)))
    checks = []
    if key in _CHECK:
        note, status = _CHECK[key], "review"
    elif key in _LIMITED:
        note, status = _LIMITED[key], "limited"
    elif key in _READINGS:
        status = "covered" if "inert" in flags.values() else "info"
        note = _READINGS[key]
    else:
        if "inert" in flags.values():
            checks.append("A Boolean has no effect on the result. Check whether the text makes it immaterial.")
        if "any" in markers and not joins["any"]:
            checks.append("The quoted list offers alternatives. Check for a selected branch, a negated list or a fact representing the whole list.")
        if "all" in markers and not joins["all"]:
            checks.append("The quote lists cumulative elements. Check whether a single fact combines them or the trigger detects failure.")
        if set(modes).isdisjoint(effect) and set(modal).intersection(effect):
            checks.append("Compare the shared wording in the quote and effect with the catalogue. Check who acts and whether the trigger describes compliance or breach.")
        if checks:
            status = "review"
            note = " ".join(checks)
            if limits:
                note += " The notes mention scope limits. Check whether they account for this difference."
        elif overlap:
            note = "Quote and effect both contain wording consistent with " + ", ".join(sorted(overlap)) + "."
            status = "info"
        elif modal:
            note = "Wording in the quote suggests " + ", ".join(modal) + ". The catalogue records " + subject + "."
            status = "info"
        else:
            note = "No explicit modal phrase matched in this excerpt. The catalogue records " + subject + "."
            status = "info"
        if len(modes) > 1:
            note += " More than one consequence uses this trigger. Check whether each needs the same facts."
        if "except" in markers and "blocks" not in flags.values():
            note += " The qualification has no purely blocking Boolean. Check threshold tests, positive preconditions and assumptions."
        if "or" in markers and not joins["any"] and "any" not in markers:
            note += " The Hebrew includes או. The trigger has no alternative after moving negations inward."
    return dict(status=status, note=note, **details)


def review(drafts, packets):
    """Compare every draft against its pinned quote and all base catalogue modes."""
    catalog = catalogue()
    result = {}
    for key, draft in drafts.items():
        require(key in catalog, f"No consequence assigned to {key}")
        result[key] = [inspect_rule(key, draft, packets[key], catalog[key])]
    return result
