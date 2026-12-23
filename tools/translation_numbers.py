"""Conservative literal checks against the exact Hebrew quotation in each draft.

An alignment identifies a comparison fragment, never an interpretation of the
whole rule. Negation, exceptions and the distinction between a violation and
compliance require reading the effect. No pattern means no assertion.

>>> def checks(quote, when, limits=""):
...     draft = {"quote":quote, "when":when, "limits":limits}
...     return [(row["kind"], row["status"]) for row in scan("example", draft)]
>>> checks("העולה על 30 איש", "occupants > 30")
[('bound', 'aligned')]
>>> checks("העולה על 30 איש", "occupants >= 30")
[('bound', 'review')]
>>> checks("לא יעלה על 3 מטרים", "maxCm <= 300")
[('bound', 'aligned')]
>>> checks("לא יותר משמונה שעות", "durationMinutes <= 480")
[('bound', 'aligned')]
>>> checks("תוך ארבעה-עשר ימים", "days <= 14")
[('bound', 'aligned')]
>>> checks("תוך תשעה חדשים", "months < 9", "Interpretation Law §10(a)")
[('period', 'review'), ('bound', 'review')]
>>> checks("תוך שבעה ימים", "withinWeek")
[('bound', 'indirect')]
>>> checks("[[סעיפים 3 עד 9]] או פחות מ-1¹⁄₄", "count <= 9")
[]
>>> checks("עד 1.80 מטרים", "maxM <= 1")
[]
>>> checks('בשנת 2026, 29,487.18 ש"ח', "tariffYear == 2026 and debtAgorot > 2948718")
[('tariff', 'aligned')]
>>> checks('בשנת 2026, 29,487.18 ש"ח', "tariffYear == 2026 and debtAgorot > 294871")
[('tariff', 'review')]
>>> checks("1 באוקטובר 1981", "eventDate >= 19811001")
[('date', 'aligned')]
>>> checks("29 בפברואר 2025", "eventDate >= 20250229")
[('date', 'review')]
>>> checks("1 בינואר 2026", "eventDate >= 20260102")
[('date', 'review')]
"""
import ast
import re
from datetime import date
from decimal import Decimal


_MONTHS = "ינואר פברואר מרס אפריל מאי יוני יולי אוגוסט ספטמבר אוקטובר נובמבר דצמבר".split()
_MONTH = {name: i for i, name in enumerate(_MONTHS, 1)}
_MONTH["מרץ"] = 3
_DATE = re.compile(r"(?<!\d)(\d{1,2}) ב(" + "|".join(_MONTH) + r") (\d{4})(?!\d)")
_INTEGER = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
_TARIFF = re.compile(r'בשנת (\d{4}), (' + _INTEGER + r'(?:\.\d{1,2})?) ש["״]ח')
_NUMBER = {
    "שני":2, "שתי":2, "שלוש":3, "שלושה":3, "ארבע":4, "ארבעה":4,
    "חמש":5, "חמישה":5, "שש":6, "ששה":6, "שישה":6, "שבע":7, "שבעה":7,
    "שמונה":8, "תשע":9, "תשעה":9, "עשר":10, "עשרה":10, "שנים עשר":12,
    "ארבעה עשר":14, "ארבעה-עשר":14, "ארבעה־עשר":14, "חמישה עשר":15, "עשרים":20, "שלושים":30, "שישים":60,
    "ארבעים וחמישה":45, "שלושים ושש":36,
}
_PREFIX = {
    "<=": ["לא יותר מ", "לא יעלה על", "לא תעלה על", "אינו עולה על", "אינה עולה על",
           "שאינו עולה על", "שאינה עולה על", "עד", "בתוך", "תוך", "לא יאוחר מ"],
    ">=": ["לפחות", "לא פחות מ", "אינו קטן מ", "לא יפחת מ", "מלאו לו"],
    "<": ["טרם מלאו לו", "לא מלאו לו", "קטן מ", "פחות מ", "נמוך מ"],
    ">": ["עולה על", "העולה על", "גדולה מ", "למעלה מ", "יותר מ"],
}
_BOUND = {s: op for op, phrases in _PREFIX.items() for s in phrases}
_LIMIT = re.compile(
    r"(?<![א-ת])(?:ו|ש|שעדיין )?(" + "|".join(sorted(_BOUND,key=len,reverse=True)) +
    r")[ \-־]?(" + _INTEGER + "|" + "|".join(sorted(_NUMBER,key=len,reverse=True)) +
    r")(?![\dא-ת¹²³¼½¾]|[.,:]\d|[ \-־](?:עשר|מיליון|אלף)| ו[א-ת])"
    r"(?: (ימי עסקים|ימי עבודה|ימים|יום|שעות|שנים|שנה|חודשים|חדשים|מטרים|סנטימטרים|אנשים|איש|ליטרים))?"
)
_OPS = {ast.Gt:">", ast.GtE:">=", ast.Lt:"<", ast.LtE:"<=", ast.Eq:"==", ast.NotEq:"!="}


def _factor(unit, name):
    low = name.lower()
    if unit == "שעות" and "minute" in low:
        return 60
    if unit in ("שנה", "שנים") and "month" in low:
        return 12
    if unit == "מטרים" and low.endswith(("cm", "mm")):
        return 100 if low.endswith("cm") else 1000
    if unit == "סנטימטרים" and low.endswith("mm"):
        return 10
    return 1


def scan(key, draft):
    """Return local lexical checks. Indirect means no comparable direct literal."""
    quote, when = draft["quote"], draft["when"]
    checks = []
    direct = []
    constants = set()
    for node in ast.walk(ast.parse(when, mode="eval")):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            constants.add(node.value)
        if (isinstance(node, ast.Compare) and len(node.ops) == 1 and
                isinstance(node.left, ast.Name) and isinstance(node.comparators[0], ast.Constant)
                and type(node.comparators[0].value) is int):
            direct.append((node.left.id, _OPS[type(node.ops[0])], node.comparators[0].value,
                           ast.get_source_segment(when, node)))

    def add(kind, hit, text, status, why):
        checks.append(dict(key=key, kind=kind, source=hit.group(), condition=text,
                           status=status, reason=why))

    # This is a citation check, independent of the numeric comparison.
    if re.search(r"Interpretation Law (?:§|section )10\(a\)", draft.get("limits","")):
        for m in re.finditer(r"(?:תוך |לאחר |חלפה |הוא )?(?:[א-ת]+ |\d+ )?(?:חדשים|חודשים|שנים|שנה)(?![א-ת])", quote):
            if any("year" in n.lower() or "month" in n.lower() for n, *_ in direct):
                add("period", m, when, "review",
                    "The notes cite §10(a) (days or weeks). Check the calendar-month or year calculation under §10(b).")
                break

    for m in _DATE.finditer(quote):
        day, month, year = m.groups()
        try:
            target = int(date(int(year), _MONTH[month], int(day)).strftime("%Y%m%d"))
        except ValueError:
            add("date", m, when, "review", "Invalid Gregorian date in the quotation.")
            continue
        encoded = [s for n, op, v, s in direct if 18000101 <= v <= 21991231
                   and re.search(r"date|ymd|yyyymmdd", n, re.I)]
        if target in constants:
            add("date", m, when, "aligned", "Gregorian date occurs as YYYYMMDD.")
        elif encoded and len(_DATE.findall(quote)) == 1:
            add("date", m, ", ".join(encoded), "review", "Different packed date. Check what the date controls.")
        else:
            add("date", m, when, "indirect", "No matching packed literal. Check date components or external facts.")

    for m in _TARIFF.finditer(quote):
        year, amount = m.groups()
        amount = Decimal(amount.replace(",", ""))
        if int(year) not in constants:
            add("tariff", m, when, "indirect", "Quoted adjustment year is not a literal in the condition.")
            continue
        candidates = []
        for n, _, v, s in direct:
            field = n.lower()
            if "agorot" in field:
                candidates.append((v, amount * 100, s))
            elif "thousandths" in field:
                candidates.append((v, amount * 1000, s))
            elif field.endswith(("nis","shekels")) and not field.startswith("claim"):
                candidates.append((v, amount, s))
        matching = [s for v, expected, s in candidates if v == expected]
        if matching:
            add("tariff", m, ", ".join(matching), "aligned", "Year and stated amount match after currency scaling.")
        elif candidates:
            add("tariff", m, when, "review", "Different direct amount. Check the year, unit and charge.")
        else:
            add("tariff", m, when, "indirect", "No directly comparable currency field.")

    for m in _LIMIT.finditer(quote):
        if quote.rfind("[[",0,m.start()) > quote.rfind("]]",0,m.start()):
            continue  # a citation, e.g. sections 9 through 12
        prefix, raw, unit = m.groups()
        value = _NUMBER[raw] if raw in _NUMBER else int(raw.replace(",", ""))
        expected = _BOUND[prefix]
        candidates = [(op, s) for n, op, v, s in direct if v == value * _factor(unit,n)]
        matching = [s for op, s in candidates if op == expected]
        if matching:
            add("bound", m, ", ".join(matching), "aligned",
                "A direct comparison contains the same threshold and operator.")
        elif candidates:
            add("bound", m, ", ".join(s for _, s in candidates), "review",
                "A comparison uses a different operator. Check violations, negation and scope.")
        else:
            add("bound", m, when, "indirect", "No direct literal match. Check arithmetic, units and omitted branches.")
    return checks
