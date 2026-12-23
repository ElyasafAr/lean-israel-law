"""Check which scope conditions a standalone translation actually enforces.

Read each quoted provision in context. Match local carve-outs to subsection
labels, resolve unambiguous section references within the main instrument,
and test selected external exclusions against the draft's Boolean structure.
Review findings are questions. A name match alone cannot show enforcement.
"""
import ast
from collections import defaultdict
import operator
import re

from validation import ROOT


# A profile is scoped to the parts worth comparing, e.g. avoid applying a
# contract exception to rules on the composition of a statutory tribunal.
# The terms are alternative *names*, not independent exceptions.
# Each profile asks a specific question, not whether the statute is exhaustive.
_PROFILES = {
    "2934136": [
        (r"38", 339, "§38(c) opportunity to limit amount and expiry", "subsectionCExceptionApplies"),
        (r"(?:[2-9]|1[1-9]|2\d|3[0-8])", 520, "§48 service or payment exclusions",
         "excludedOrExemptedBySection48 excludedBySection48a excludedBy48"),
    ],
    "2934206": [
        (r"[345]", 122, "§23 terms outside the Act",
         "excludedBySection23 section23Exclusion"),
    ],
    "2967520": [
        (r"[2-7]", 54, "§10 exemptions from advance notice",
         "section10Exempt +coveredDismissalNotice +coveredNotice"),
    ],
    "3001693": [
        (r"33(?:ח1?|ט|י[אבגדהו]?)", 244, "§33טז statutory organizing ban",
         "barredByLaw workersBarredFromOrganizing barredFromOrganizingByLaw "
         "organizingBannedByLaw lawBarsOrganizing affectedPersonBarredFromOrganizing statutoryOrganizingBan"),
    ],
    "3008074": [
        (r"7", 61, "§7(c) the other parent already used this route", "otherParentUsedS7"),
        (r"8|17", 189, "§30(b)(1) police or prison service membership",
         "policeOrPrisonServiceMember"),
        (r"3", 190, "§30(b)(2) dismissal under the listed ordinances",
         "policeSec9OrPrisonsSec16Dismissal"),
    ],
    "3023928": [
        (r"9", 254, "§21(b) employment outside the employer's business or occupation", "nonBusinessEmployment"),
        (r"9", 255, "§21(c) employer with fewer than six workers", "employerUnderSix"),
        (r"9", 257, "§21(d)(1) Commission directions", "commissionDirections18YOr18YA"),
        (r"9", 258, "§21(d)(2) statutory representation or affirmative action",
         "statutoryRepresentationOrAffirmativeAction"),
        (r"9", 259, "§21(d)(3) qualifying equality plan", "qualifyingEqualityPlan"),
    ],
    "3080133": [
        (r"[23567]", 168, "§15 lender or loan exclusions", "excludedBy15 +section2CoversAgreement"),
    ],
    "3081331": [
        (r"28", 145, "§28(d) benefits in foreign currency", "paidInForeignCurrency"),
        (r"28", 145, "§28(d) benefits linked to foreign currency", "paidInShekelsLinkedToForeignCurrency"),
        (r"1[789]", 248, "§49 life insurance exclusion from §§17–19",
         "lifeOrPersonalInsurance"),
        (r"(?:[2-9]|[12]\d|3[0189]|5[5-9]|6[0135678]|7[01])", 347,
         "§72(a)(1) reinsurance", "excludedInsuranceClass reinsuranceContract excludedBy72 excludedClass outsideLawScope excludedUnderSection72a +sectionApplies"),
        (r"(?:[2-9]|[12]\d|3[0189]|5[5-9]|6[0135678]|7[01])", 348,
         "§72(a)(2) marine or aviation insurance",
         "excludedInsuranceClass marineOrAviationInsurance excludedBy72 excludedClass outsideLawScope excludedUnderSection72a +sectionApplies"),
    ],
    "3085755": [
        (r"25(?:[ב-ט]|י[אבגד]?)", 229, "§25טו excluded residential leases",
         "excludedUnder25TetVav excludedBySection25tu excludedBy25T +coveredResidentialLease +section25iAppliesIncluding25to +leaseCoveredBySubchapter otherExclusion"),
    ],
    "3099035": [
        (r"24[78]", 1616, "§249 excluded pledges", "excludedPledge249"),
    ],
    "3099043": [
        (r"15", 551, "§15(b1) valid class exemption", "validClassExemptionApplies"),
        (r"[2467]", 1306, "§29 qualifying sales by authorities", "exemptSaleUnder29"),
        (r"7א?|13א|14[הז]|14ג[12]|16[אג]", 1398, "§39 excluded services",
         "excludedServiceUnder39 excludedBySec39 serviceByExcludedFinancialBody excludedService"),
    ],
    "3104344": [
        (r"[2-9]|9[גד]1?|1[0678]|20א?", 258, "§30 excluded employment",
         "excludedBy30 excludedUnderSec30 +actApplies +lawApplies"),
        (r"9[גד]", 109, "§9ו(b) excluded workplaces and work", "exemptUnder9vB excludedBy9vB"),
    ],
}


_COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Eq: operator.eq, ast.NotEq: operator.ne,
            ast.Gt: operator.gt, ast.GtE: operator.ge}


def _possible(node, fixed):
    """Overapproximate both outcomes. Unknown expressions can take either value.

    Treating unknown atoms independently may miss an implication, but cannot
    establish one by assuming that any two atoms are correlated.
    """
    if isinstance(node, ast.Name) and node.id in fixed:
        return {fixed[node.id]}
    if (isinstance(node, ast.Compare) and isinstance(node.left, ast.Name)
            and len(node.ops) == 1 and type(node.ops[0]) in _COMPARE
            and isinstance(node.comparators[0], ast.Constant)
            and type(fixed.get(node.left.id)) is int):
        return {_COMPARE[type(node.ops[0])](fixed[node.left.id], node.comparators[0].value)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return {not value for value in _possible(node.operand, fixed)}
    if isinstance(node, ast.BoolOp):
        terms = [_possible(t, fixed) for t in node.values]
        if isinstance(node.op, ast.And):
            return {all(True in t for t in terms), all(False not in t for t in terms)}
        return {any(True in t for t in terms), any(False not in t for t in terms)}
    return {False, True}


def _test_guard(draft, expr, names, title, n):
    found = []
    for name in names.split():
        field = name.lstrip("+")
        if draft["facts"].get(field) != "Bool":
            continue
        excluded = not name.startswith("+")
        found.append(field)
        if _possible(expr, {field: excluded}) == {False}:
            return dict(status="covered", lines=[n],
                        note=f"{title}. Setting {field} to {str(excluded).lower()} blocks every branch. "
                             "The legal classification of the input is external.")
    if found:
        reason = "Check paths around " + ", ".join(found) + "."
    else:
        reason = "Check for an implicit prerequisite or an external scope assumption."
    return dict(status="review", lines=[n], note=f"{title}. {reason}")


_SCHEDULE = re.compile(r"^=+\s*(?:ה?תוספת|נספח)\b")
_SUB = re.compile(r"^:\s*\(([א-ת]+[0-9]*)\)")
_TARGET = re.compile(r"סעיף קטן\s*\(([א-ת]+[0-9]*)\)")
_LOCAL = re.compile(r"(?:סעיף (?:זה|קטן)|תקנ(?:ה זו|ת משנה)).{0,60}?לא [ית]חול|"
                    r"לא [ית]חולו? (?:עליו |לגביו )?(?:הוראות )?(?:סעיף זה|סעיף קטן)|"
                    r"אלא אם(?: כן)?|זולת אם|ובלבד ש|למעט אם|פרט ל|למעט מי ש")
_CITE = re.compile(r"(?:סעי(?:ף|פים)|תקנ(?:ה|ות))\s+([0-9]+[א-ת]*[0-9]*)(?![\w.])")
_OTHER = re.compile(r"ל(?:חוק|פקודת|תקנות|צו|תוספת)\b")
_EXPLICIT_LIMIT = re.compile(
    r"except|exempt|exclude|outside|not model|omits?|separate|external|assume|"
    r"חריג|סייג|מחוץ|בנפרד|חיצוני|לא נבדק|אינו נבדק|הנחה", re.I)


def _combined_guards(key, expr):
    # For each joint exclusion, fix just the named inputs. All remaining
    # disjuncts must be blocked as well. These tests are intentionally partial.
    if key == "R3008074L52":
        last = {"completedMonthsSinceBirth": 9, "extraDays": 0}
        following = dict(last, extraDays=1)
        # Only a blocking claim is sound for a partial assignment here.
        blocked = _possible(expr, following) == {False}
        yield dict(status="covered" if blocked else "review", lines=[53],
                   note="§7(a) nine-month period. " +
                   ("Nine completed months plus one day blocks every branch. See the calendar "
                    "comparison for the exact anniversary." if blocked else "Check the day after expiry."))
    if key == "R2934136L336":
        values = dict(contractualOptOut=True, disclosureDaysBeforeDebit=15,
                      directConsentToProvider=True)
        blocked = _possible(expr, values) == {False}
        yield dict(status="covered" if blocked else "review", lines=[340, 341, 342],
                   note="§38(d) contractual opt-out with 15 days’ advance disclosure and direct "
                        "consent. " + ("All branches blocked." if blocked else "Verify all three conditions."))
    if key == "R3099043L44":
        providers = ("bankingCorporation", "insurerOrAgent", "financialServicesProvider", "paymentCompany")
        blocked = all(_possible(expr, {"isService": True, name: True}) == {False}
                      for name in providers)
        yield dict(status="covered" if blocked else "review", lines=list(range(1398, 1403)),
                   note="§39 services. " + ("Each of the four provider flags blocks this route for services."
                                           if blocked else "Check all four provider classes."))


def _context(lines):
    schedule = 0
    article = 0
    subsection = None
    result = {}
    for n, text in enumerate(lines, 1):
        if _SCHEDULE.match(text):
            schedule = n
        if text.startswith("@"):
            article, subsection = n, None
        m = _SUB.match(text)
        if m:
            subsection = m[1]
        result[n] = schedule, article, subsection
    return result


def _citations(text):
    """Only explicit single instrument references. Skip qualified external links."""
    for match in _CITE.finditer(text):
        tail = re.split(r"\]\]|[,;:]", text[match.end():], maxsplit=1)[0]
        if not _OTHER.search(tail):
            yield match[1]


def review(drafts, packets):
    """Return evidence lines within the pinned revision for every draft."""
    sources, labels = {}, defaultdict(list)
    for key in drafts:
        rev, number = key[1:].split("L")
        if rev not in sources:
            lines = (ROOT / "contributions/sources" / (rev + ".txt")).read_text().splitlines()
            sources[rev] = lines, _context(lines)
        if not sources[rev][1][int(number)][0]:
            labels[rev, packets[key]["label"]].append(key)

    result = {}
    for key, draft in drafts.items():
        rev, number = key[1:].split("L")
        start = int(number)
        lines, context = sources[rev]
        packet = packets[key]
        section = packet["text"]
        offset = section.index(draft["quote"])
        first = start + section[:offset].count("\n")
        last = first + draft["quote"].count("\n")
        schedule, _, sub = context[first]
        entries = result[key] = []
        expr = ast.parse(draft["when"], mode="eval").body
        if not schedule:
            entries.extend(_combined_guards(key, expr))
            for pattern, n, title, fields in _PROFILES.get(rev, ()):
                if re.fullmatch(pattern, packet["label"]):
                    entries.append(_test_guard(draft, expr, fields, title, n))

        # Search outside the quote, retaining the same-line prefix and suffix.
        # Never transfer a proviso aimed at a different named subsection.
        local = []
        prefix = section[:offset].rsplit("\n", 1)[-1]
        suffix = section[offset + len(draft["quote"]):].split("\n")[0]
        for n in range(start, start + section.count("\n") + 1):
            text = lines[n - 1]
            if first <= n <= last:
                text = (prefix if n == first else "") + " " + (suffix if n == last else "")
            if not _LOCAL.search(text):
                continue
            targets = _TARGET.findall(text)
            if sub and targets and sub not in targets:
                continue
            if sub and context[n][2] != sub and not targets and "סעיף זה" not in text:
                continue
            local.append(n)
        # A matching structural probe gives a more precise account of the
        # clause. Retain other lines unless we can identify a separate route.
        probed = {n for e in entries for n in e["lines"]}
        local = [n for n in local if n not in probed]
        if key == "R3008074L52" and "gaveBirth" in draft["facts"]:
            # L56 regulates the alternative foster-parent route, not childbirth.
            local = [n for n in local if n != 56]
        if local:
            limited = bool(_EXPLICIT_LIMIT.search(draft["limits"]))
            scope = f"subsection ({sub})" if sub else "the quoted route"
            note = f"Check the surrounding qualifications against {scope}."
            if limited:
                note += " The draft mentions assumptions or limits. Check whether they cover these lines."
            entries.append(dict(status="limited" if limited else "review", lines=local, note=note))

        refs = {}
        for n in range(first, last + 1):
            for label in _citations(lines[n-1]):
                hits = labels[rev, label]
                if len(hits) == 1 and hits[0] != key:
                    refs[hits[0]] = n
        if refs:
            linked = sorted(refs)
            common = sorted({f for other in linked for f,t in drafts[other]["facts"].items()
                             if draft["facts"].get(f) == t})
            note = "Check possible dependencies on " + ", ".join(linked) + ". "
            note += ("Shared typed names include " + ", ".join(common) + "." if common else
                     "No shared typed fact names. Check for a separately supplied legal determination.")
            entries.append(dict(status="info", lines=sorted(set(refs.values())), note=note,
                                siblings=linked))
        if not entries:
            scope = f"schedule beginning L{schedule}" if schedule else "main text"
            part = f" ({sub})" if sub else ""
            entries.append(dict(status="info", lines=[first],
                                note=f"{scope.capitalize()}, §{packet['label']}{part}. "
                                     "No targeted exclusion or sibling dependency identified by this check."))
    return result
