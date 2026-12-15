#!/usr/bin/env python3
"""Extract legal definitions and compare their wording across instruments.

Reads the same Wikisource pages as parse.py and takes every citation from
the decoder in refs.py. Writes docs/data/definitions/, which is separate
from the search index because published finding IDs depend on that index.

    python3 tools/definitions.py              rebuild from source/wikisource
    python3 tools/definitions.py --check      catalog, revisions and file hashes only
    python3 tools/definitions.py --check-source  rebuild from the pages and compare
    python3 tools/definitions.py --term עובד  print the definitions of a term

The result compares texts. It does not decide what a term means in law.
See tools/DEFINITIONS.md for the rules and their limits.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

import refs
from parse import COMMENT, HEADING, LINK, SECTION, parse_page, parse_section_head
from search_index import signature

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/data/definitions"
TEXT_LIMIT = 2000

QUOTES = str.maketrans({c: '"' for c in "”“„״‟"} | {"׳": "'", "’": "'", "‘": "'"})
INVISIBLE = re.compile("[‎‏‪-‮⁦-⁩]")
NOTE = re.compile(r"\(\(.*?\)\)+", re.S)
TAG = re.compile(r"<[^>]*>|__[A-Z]+__|'{2,}")

# A quotation mark between two Hebrew letters belongs to an abbreviation.
TERM = r'"((?:[^"]|(?<=[א-ת])"(?=[א-ת])){1,120})"'
# Terms that share one definition, as in "הנפקה", של כרטיס חיוב, ו"סליקה". No dash may intervene.
JOIN = r'(?:\s*\([^()"]{1,60}\))?(?:[^"–—-]|ו-|[א-ת]-[א-ת]){1,70}?'
DASH = r"(?:\s+[-–—]+\s*|\s*[–—]\s*|-\s+|-$)"
MEANS = r"(?:פירוש(?:ו|ה|ם|ן)?|משמע(?:ו|ה|ם|ן|ותו|ותה|ותם|ותן))"
# Some texts write "קרקע" כוללת... or "דולר" כהגדרתו ב... without a dash.
VERB = r"(?:כולל(?:ת|ים|ות)?|לרבות|מובנו|מובנה|מובנם|כ(?:הגדרת|משמעות?)(?:ו|ה|ם|ן))(?![א-ת])"
HEAD = re.compile(rf'^{TERM}((?:{JOIN}{TERM})*)(\s*,?[^"]{{0,120}}?)(?:\s*{MEANS}\s*[-–—:]?\s*|{DASH}|(?:(?<=\s)|\s+)(?={VERB}))(.*)$', re.S)
LINE = re.compile(r"^(:+)\s*(-)?\s*((?:\([^()\s]{1,6}\)\s*)*)(.*)$", re.S)
OWN = (r"(?:חוק|פקודה|תקנות|תקנה|צו|כללים|כלל|תקנון|הסכם|הודעה|הוראות|הוראה|היתר|אכרזה|הכרזה|נוהל|הנחיות|"
       r"סעיף|סעיפים|פרק|סימן|חלק|פסקה|פרט|תוספת|נספח|טופס)(?:[- ]?יסוד)?(?: קטן| משנה)? (?:זה|זו|אלה|אלו|זאת)")
INLINE = re.compile(rf'((?:ל?ענין |לעניין |ב){OWN}\s*,?\s*(?:[-–—]\s*)?){TERM}(?:\s*{MEANS}\s*[-–—]?\s*|{DASH})(.*)$', re.S)
SMALL = re.compile(r"\{\{מוקטן\|([^{}]*)\}\}")
# Older texts use these in place of the dash, so the words after them are the meaning.
OPENS = re.compile(r"\s*,?\s*(?:מובנ(?:ו|ה|ם|ן)|פיר?וש(?:ו|ה|ם|ן)|כולל(?:ת|ים|ות)?|הוא|היא|הם|הן|לרבות|למעט|מתייחס(?:ת|ים|ות)?)(?![א-ת])")
SCOPE = re.compile(rf"(?:ב|ל?ענין |לעניין ){OWN}")
# Wording that another enactment is told to insert. It is not a definition here.
INSERTS = re.compile(r"(?:יבוא|ייקרא|יקרא|יתווסף|ייווסף|יווסף|תיווסף|תבוא|יבואו|ייאמר)\s*[:\-–]*\s*$")

# Only words that adopt a meaning count as a reference. "לפי" and "כאמור" do not.
ADOPT = re.compile(
    r"(?<![א-ת])(?:ו?כ(?:הגדר|משמע|מוגדר)[א-ת]*|[וכ]?ב(?:הגדרת|משמעות)[א-ת]*|כפי שהוגדר[א-ת]*|"
    r"המשמעות (?:שיש|הנודעת|שנודעת)[א-ת]*)(?![א-ת])")
OTHER_TERM = re.compile(rf'^כ?ב?(?:הגדרת|משמעות)\s+(?:המונח\s+)?{TERM}')
SAME_TERM = re.compile(r"(?:מונח|ביטוי|מונחים) (?:זה|אלה)")
# "סעיף 23 לחוק" or "התוספת" names a different text in every instrument.
RELATIVE = re.compile(rf"(?<![א-ת])[בלמהוש]{{0,2}}{OWN}|(?<![א-ת])[בלמשוה]{{1,3}}(?:חוק|פקודה|תקנות|צו|תוספת)(?=\s*(?:[,;.)]|$))|"
                      r"(?<![א-ת])[בלמשוה]{1,3}תוספת(?![א-ת])")

# Interpretation Law ss. 5-6: number, and masculine or feminine, are not a
# difference in meaning. Listed natural persons only. חבר/חברה (member,
# company), אלמן/אלמנה and איש/אישה are deliberately absent: the
# law uses them for different things. ילדה is also the verb "gave birth".
PERSONS = """
עובד עובדת עובדים עובדות|מעסיק מעסיקה מעסיקים מעסיקות|מעביד מעבידה מעבידים מעבידות
מבוטח מבוטחת מבוטחים מבוטחות|תושב תושבת תושבים תושבות|אזרח אזרחית אזרחים אזרחיות
נער נערה נערים נערות|קטין קטינה קטינים קטינות|תלמיד תלמידה תלמידים תלמידות
סטודנט סטודנטית סטודנטים סטודנטיות|רופא רופאה רופאים רופאות|שוטר שוטרת שוטרים שוטרות
חייל חיילת חיילים חיילות|קצין קצינה קצינים קצינות|מטופל מטופלת מטופלים מטופלות
נכה נכים נכות|מועמד מועמדת מועמדים מועמדות|שוכר שוכרת שוכרים שוכרות
שופט שופטת שופטים שופטות|רוכש רוכשת רוכשים רוכשות|מבקש מבקשת מבקשים מבקשות
פסיכולוג פסיכולוגית פסיכולוגים פסיכולוגיות|מתנדב מתנדבת מתנדבים מתנדבות
קשיש קשישה קשישים קשישות|אסיר אסירה אסירים אסירות|עציר עצירה עצירים עצירות
""".split("\n")
FORMS = {}
for _family in "|".join(x for x in PERSONS if x).split("|"):
    _forms = _family.split()
    for _form in _forms:
        FORMS[_form] = _forms[0]
del FORMS["נכות"]       # disability, the condition, not plural "disabled women"
del FORMS["עצירות"]     # constipation or detentions, depending on the text
for _a, _rest in {"הוא": "היא הם הן", "לו": "לה להם להן", "שלו": "שלה שלהם שלהן",
                  "אותו": "אותה אותם אותן"}.items():
    for _form in _rest.split():
        FORMS[_form] = _a
AGREEMENT = re.compile(r"^(.{3,}ת)(?:ה|ם|ן)$")
GENDERED_TITLE = re.compile(r"(?<![א-ת])[בלהו]{0,2}(?:נשים|אישה|אשה|יולדות|יולדת|אימהות|אמהות|נערות)(?![א-ת])")
WORD = re.compile(r"[א-ת]+(?:[\"'][א-ת]+)?'?|[A-Za-z]+|\d+(?:[.,:/]\d+)*%?")


def plain(text):
    """Display text: the words as printed, without editorial notes or markup."""
    text = INVISIBLE.sub("", text.translate(QUOTES))
    text = LINK.sub(lambda m: m[2] if m[2] is not None else m[1], text)
    text = TAG.sub("", NOTE.sub("", text))
    return re.sub(r"\s+([,;.])", r"\1", re.sub(r"\s+", " ", text)).strip()


def exact_key(text):
    """Ignore only vowel points, dash style, spaces and the closing mark."""
    text = "".join(c for c in unicodedata.normalize("NFKD", plain(text)) if not unicodedata.combining(c))
    text = re.sub(r"\s*[־–—‑-]+\s*", "-", text)
    return re.sub(r"\s+", " ", text).strip(" ;.,:")


class Words:
    """Spelling pairs come from the published index, never from a new guess."""
    def __init__(self, pairs=()):
        self.short = {}
        for a, b in pairs:
            short, long = sorted((a, b), key=len)
            self.short[long] = short

    def spell(self, word):
        word = re.sub(r"^ה(?=תש?[א-ת]?\")", "", word)      # התשי"א / תשי"א
        for cut in range(0, min(3, max(0, len(word) - 3))):
            if cut and word[cut - 1] not in "ובכלמשה":
                break
            if word[cut:] in self.short:
                return word[:cut] + self.short[word[cut:]]
        return word

    def form(self, word):
        if word in FORMS:
            return FORMS[word]
        for cut in (1, 2):
            if len(word) > cut + 2 and word[cut - 1] in "ובכלמשה" and len(FORMS.get(word[cut:], "")) > 2:
                return word[:cut] + FORMS[word[cut:]]
        match = AGREEMENT.match(word)
        return match[1] + "ו" if match else word

    def spelling_key(self, text):
        return " ".join(self.spell(w) for w in WORD.findall(exact_key(text)))

    def form_key(self, text):
        text = re.sub(r"(?<![א-ת])([ובלמש]?)(?:בת|בני|בנות)[ -]?זוג[וה]?(?![א-ת])", r"\1בן זוג", exact_key(text))
        return " ".join(self.form(self.spell(w)) for w in WORD.findall(text))


def term_key(term):
    """One lookup entry for grammatical forms of a person, and only for those.

    termKey in site-src/definitions-core.js must give the same key for every printed
    term. Do not use Words here: its suffix rules are for running text, where
    "כהגדרתה" equals "כהגדרתו". In a term they would turn עמותה into עמותו.
    """
    words = [FORMS.get(w, w) for w in WORD.findall(exact_key(term))]
    if len(words) == 1 and words[0][0] == "ה" and len(FORMS.get(words[0][1:], "")) > 2:
        words = ["ה" + FORMS[words[0][1:]]]      # המבקשת / המבקש
    return re.sub(r"(^| )(?:בת|בני|בנות) זוג(?= |$)", r"\1בן זוג", " ".join(words))


def visible(raw):
    """Printed line plus the span of each link. Offsets follow the printed text."""
    out, spans, end, size = [], [], 0, 0
    for match in LINK.finditer(raw):
        shown = match[2] if match[2] is not None else match[1]
        for piece, link in ((raw[end:match.start()], False), (shown, True)):
            if link:
                spans.append((size, size + len(piece)))
            out.append(piece)
            size += len(piece)
        end = match.end()
    out.append(raw[end:])
    return "".join(out).translate(QUOTES), spans


def blank_notes(text):
    return NOTE.sub(lambda m: " " * len(m[0]), text)


def extract(text):
    """Yield definitions with their source lines. Never raises on odd markup."""
    text = COMMENT.sub(lambda m: "\n" * m[0].count("\n"), text)
    section = title = ""
    scope, current, inserting = "", None, False

    def close():
        nonlocal current
        done, current = current, None
        return [done] if done else []

    for number, raw in enumerate(text.split("\n"), 1):
        raw = raw.rstrip()
        if not raw or raw.startswith("<"):
            continue
        if HEADING.match(raw):
            yield from close()
            section = title = scope = ""
            inserting = False
            continue
        head = SECTION.match(raw)
        if head:
            yield from close()
            section, title = parse_section_head(head[1])
            title, scope, inserting = plain(title), "", False
            # "@ 1. : text" puts the body on the heading line.
            if not title.startswith(":"):
                continue
            raw = title
        line = LINE.match(raw)
        if not line:
            yield from close()
            continue
        shown, spans = visible(raw)
        shown = blank_notes(shown)
        parts = LINE.match(shown)
        if not parts:
            continue
        depth, marker, body, base = len(parts[1]), bool(parts[2]), parts[4], parts.start(4)
        found = HEAD.match(body)
        inline = None if found else INLINE.search(body)
        if found or inline:
            match = found or inline
            if current and (found or depth <= current["depth"]):
                yield from close()
            if current is None:
                if found:
                    terms = [found[1], *re.findall(TERM, found[2])]
                    qualifier, start, kind = found[4], found.start(5), "list" if marker else "line"
                    if OPENS.match(qualifier):
                        qualifier, start = "", found.start(4)
                    if not marker and depth == 1:
                        inserting = False
                else:
                    terms, qualifier, start, kind = [inline[2]], "", inline.start(3), "inline"
                current = dict(
                    terms=[exact for t in terms if (exact := plain(t))], section=section, title=title,
                    line=number, depth=depth, kind=kind, qualifier=re.sub(r"\{\{[^|{}]*\||[{}]", "", plain(qualifier)).strip(" ,-*").lstrip(")"),
                    scope=plain(inline[1]).strip(" ,-") if inline else scope,
                    inserted=inserting and not inline, marker=marker,
                    parts=[(number, base + start, shown, spans)])
                if kind == "inline":
                    yield from close()
                continue
        if current and depth > current["depth"]:
            current["parts"].append((number, base, shown, spans))
            continue
        yield from close()
        if depth == 1 or INSERTS.search(body):
            inserting = bool(INSERTS.search(body))
        where = SCOPE.search(body)
        if where and re.search(r"[-–—:]\s*$", body):
            scope = plain(where[0])
    yield from close()


HEBREW_MONTHS = "ינואר פברואר מרס אפריל מאי יוני יולי אוגוסט ספטמבר אוקטובר נובמבר דצמבר".split()
DATE = re.compile(r"(\d{1,2})\s+ב(" + "|".join(HEBREW_MONTHS) + r"|מרץ)\s+(\d{4})")
STARTS = re.compile(r"(?<![א-ת])תחילת(?:ו|ה|ם|ן)\s+(?:של\s+)?" + OWN + r"([^\n]{0,400})")

STATES = re.compile(r"\s*(?:[-–]\s*|הי?א\s+|הוא\s+|תהיה\s+|יהיה\s+)?(?:ביום|בתום|בתחילת|בחודש|עם\s|מיום|ב-?\s?\d|בא'|"
                    r"\d+\s+(?:ימים|יום|חודשים|חדשים)|(?:שלושים|ששים|שישים|תשעים|ארבעה|שלושה|ששה|שישה|חודש|חודשיים|שנה)\s)")


def commencement(text, title):
    """Stated date, else the publication year. Keep a rule that gives no single date."""
    body = plain_lines(text)
    years = re.findall(r"[-–—,\s](1[89]\d\d|20\d\d)(?!\d)", re.sub(r"\([^()]*\)", "", plain(title)))
    year, source = (int(years[-1]), "year") if years else (None, "year")
    if year is None:
        # Basic Laws carry no year in the title. Use the recorded date of adoption.
        adopted = re.search(r"^<פרסום>.*?\((?:[^()]*?\s)?(\d{4})\)", text, re.M)
        if adopted:
            year, source = int(adopted[1]), "adopted"
    for match in STARTS.finditer(body):
        # "From the commencement of this law until..." mentions a start without setting it.
        if not STATES.match(match[1]):
            continue
        # Only the opening sentence. Exceptions for single sections follow it.
        clause = re.split(r"[.;]|\(להלן|ואולם|למעט|אולם", match[1])[0]
        dates = {(int(y), 3 if m == "מרץ" else HEBREW_MONTHS.index(m) + 1, int(d))
                 for d, m, y in DATE.findall(clause)}
        if len(dates) == 1:
            y, m, d = dates.pop()
            if d <= 31 and (year is None or abs(y - year) <= 10):
                return ["date", f"{y:04d}-{m:02d}-{d:02d}"]
        return ["rule", year, plain(match[0])[:200]]
    return [source, year]


def plain_lines(text):
    text = COMMENT.sub("", text)
    return "\n".join(plain(re.sub(r"^:+-?\s*", "", line)) for line in text.split("\n")
                     if not line.startswith("<"))


# Rank 1 is highest. None means that the title alone does not settle it.
TYPES = {
    "basic": (1, "חוק־יסוד", "Basic Law"),
    "law": (2, "חוק", "Law"),
    "ordinance": (2, "פקודה", "Ordinance"),
    "emergency": (3, "תקנות שעת חירום", "Emergency regulations"),
    "regulation": (3, "תקנות", "Regulations"),
    "order": (3, "צו", "Order"),
    "rules": (3, "כללים", "Rules"),
    "executive": (3, "חקיקת משנה אחרת או פעולה של הרשות המבצעת", "Other executive instrument"),
    "guideline": (4, "נוהל או הנחיה פנימית", "Internal procedure or guideline"),
    "military": (None, "תחיקת המפקד הצבאי", "Military commander legislation"),
    "variant": (None, "תצוגה חלופית או טיוטה בוויקיטקסט", "Variant view or draft on Wikisource"),
    "other": (None, "סוג שלא סווג", "Unclassified type"),
}


def instrument_type(title, page="", pages=()):
    t = re.sub(r"[־–—‑-]", "-", plain(title))
    if "/" in page and page.rsplit("/", 1)[0] in pages:
        return "variant"
    first = re.split(r"[\s:]", t)[0]
    if re.match(r"חוק-יסוד", t):
        return "basic"
    if t.startswith("תקנות ההגנה ("):
        return "other"         # Mandatory defence regulations. Their rank is disputed.
    if re.match(r"תקנות[- ]שעת[- ]חירום|הוראות-שעת-חירום", t):
        return "emergency"
    if re.match(r"הצעת", t):
        return "other"
    if first == "מנשר" or (first not in ("חוק", "פקודת", "פקודה", "תקנות") and
                           re.search(r"יהודה ו-?ה?שומרון|הגדה המערבית|חבל עזה|אזור עזה|רצועת עזה", t)):
        return "military"
    if first in ("חוק", "החוק"):
        return "law"
    if first in ("פקודת", "פקודה"):
        return "ordinance"
    if first == "תקנות":
        return "regulation"
    if first == "צו":
        return "order"
    if first in ("כללי", "כללים"):
        return "rules"
    # Directions issued under a statutory power, such as the State Comptroller's
    # under the party finance laws, are left for a person to rank.
    if (first in ("נוהל", "נוהלי", "חוזרי", "חוזר", "עלון") or
            re.match(r"הנחיי?ו?ת (?:היועץ|פרקליט|בירור|ועדת)", t)):
        return "guideline"
    if first in ("אכרזת", "אכרזה", "הכרזת", "הכרזה", "הכרזות", "הודעת", "הודעה", "הודעות", "הוראות", "הוראת",
                 "היתר", "קביעת", "החלטת", "החלטה", "רשיון", "אישור", "מינוי", "דרישת"):
        return "executive"
    return "other"


def named_law(index, text):
    """The instrument that the printed words name, whatever the editor linked."""
    _, name, mode = refs.split_spec(text)
    if mode != "name" or not name or refs.SHORTHAND.match(refs.norm(name)):
        return None, None
    for candidate in refs.strip_candidates(refs.norm(name)):
        status, k = index.lookup(candidate)
        if status in ("ok", "year"):
            return k, name
    return None, name


def references(definition, links, observed, k, index, titles):
    """Attach each adopting phrase to the next link, as decoded by refs.py."""
    out = []
    for position, (number, start, shown, spans) in enumerate(definition["parts"]):
        line_links = links.get(number, [])
        triggers = list(ADOPT.finditer(shown, start))
        for t, trigger in enumerate(triggers):
            stop = triggers[t + 1].start() if t + 1 < len(triggers) else len(shown)
            limit = re.search(r";", shown[trigger.end():stop])
            stop = trigger.end() + limit.start() if limit else stop
            near = [j for j, (a, _) in enumerate(spans) if trigger.end() <= a < stop and a - trigger.end() <= 60]
            other = OTHER_TERM.match(shown[trigger.start():])
            ref = dict(words=plain(shown[trigger.start():spans[near[0]][1] if near else min(stop, trigger.end() + 90)]),
                       start=position == 0 and not shown[start:trigger.start()].strip(),
                       term=plain(other[1]) if other and not SAME_TERM.search(shown[trigger.start():stop][:40]) else None,
                       status="unlinked", to=None, labels=[], ctx="body", end=None, line=position)
            out.append(ref)
            if not near or near[0] >= len(line_links):
                continue
            # A list such as "סעיפים 2, 3 ו-4" is several links. Follow it to its end.
            chain = [near[0]]
            while chain[-1] + 1 < len(spans) and refs.CONNECT.fullmatch(
                    shown[spans[chain[-1]][1]:spans[chain[-1] + 1][0]]) and spans[chain[-1] + 1][0] < stop:
                chain.append(chain[-1] + 1)
            ref["end"] = spans[chain[-1]][1]
            ref["words"] = plain(shown[trigger.start():ref["end"]])
            for j in chain:
                n = line_links[j]
                if n not in observed:
                    continue
                d, emitted = observed[n]
                law = d.get("law")
                cls = d["cls"]
                if cls == "ambiguous":
                    ref["status"] = "ambiguous"
                elif cls in ("internal", "self", "local"):
                    ref.update(status="resolved", to=k)
                elif law and law[0] == "ok" and law[1] is not None:
                    if ref["to"] not in (None, law[1]):
                        ref["status"] = "several"
                        continue
                    ref.update(status="resolved", to=law[1])
                elif law and law[0] == "year":
                    ref.update(status="year", to=law[1])
                elif law and law[0] == "ambiguous":
                    ref["status"] = "ambiguous"
                elif cls == "struct" and law is None:
                    ref.update(status="resolved", to=k, unit=True)
                elif ref["to"] is None:
                    ref["status"] = "unresolved"
                if ref["status"] == "several":
                    continue
                if cls == "struct":
                    ref["unit"] = True
                if d["labels"] and cls in ("internal", "cross"):
                    ref["labels"] += [x for x in d["labels"] if x not in ref["labels"]]
                    for item in emitted["internal"] + emitted["cross"]:
                        ref["ctx"] = item.get("target_ctx") or "body"
                if d.get("explicit_target") and ref["to"] is not None:
                    printed, name = named_law(index, d["shown"])
                    dated = name and refs.split_year(refs.norm(name))[1]
                    if name and printed != ref["to"] and (printed is not None or dated):
                        target = refs.split_year(refs.norm(titles[ref["to"]]))[0]
                        bare = refs.split_year(refs.norm(name))[0]
                        # Wikisource sometimes links a repealed name to its successor (Interpretation Law s. 25).
                        if not target.startswith(bare) and not bare.startswith(target):
                            ref["editor"] = plain(name)
            if ref["status"] in ("several", "ambiguous", "unresolved"):
                ref.update(to=None, labels=[])
    return out


LATER_NAME = re.compile(r"\(\s*(?:ב[^()]{1,30}\s)?להלן[^()]*\)|,?\s*(?:לפי|בהתאם ל)\s?ה?עניי?ן")


def role(definition, found, text):
    """whole: only a reference. plus: a reference and more. part: one phrase refers."""
    if not found:
        return None
    first = found[0]
    if not first["start"]:
        return "part"
    if first["end"] is None:
        return "whole" if len(text) <= len(first["words"]) + 2 else "plus"
    number, _, shown, _ = definition["parts"][first["line"]]
    rest = shown[first["end"]:] + " ".join(p[2][p[1]:] for p in definition["parts"][first["line"] + 1:])
    # "(hereinafter: ...)" and "as the case may be" add nothing to the adopted meaning.
    return "plus" if WORD.search(LATER_NAME.sub("", plain(rest))) else "whole"


AGE = re.compile(r"(?:(?<![א-ת])ש?(?:עדיין\s+)?(טרם|לא)\s+)?ש?מלאו\s+ל(?:ו|ה|הם|הן)\s+(\d{1,3})(?![\d.])")
INCLUDE = re.compile(r"(?<![א-ת])ו?(לרבות|למעט)\s+([^,;.:()]{3,80}?)(?=\s*(?:[,;.:()]|$|\s(?:לרבות|ולרבות|למעט|ולמעט|ובלבד)\s))")


# A standard or provision number names a source. It is not a quantity.
IDENTIFIER = re.compile(
    r"(?<![א-ת])[ובלמשהכ]{0,3}(?:ת\"י|תקן|תקנים|פ\.א\.ר\.?|סעי(?:ף|פים)|תקנ(?:ה|ות)|פסק(?:ה|אות)|פרק|סימן|חלק|פרט|פריט|"
    r"טופס|תוספת|נספח|מס')(?:\s+(?:ישראלי|קטן|קטנה|משנה|מס'))?\s+\d+(?:[./]\d+)*(?![\d%])")
# The same applies to every number that an adopting phrase cites, up to the next clause.
CITATION = re.compile(ADOPT.pattern + r".*?(?=[,:](?!\d)|;|\s(?:ו?ש?אינ[א-ת]*|ו?ש?לא|ובלבד|ו?לענ?י?ין|ו?לרבות|ו?למעט|ו?ה?ש?עול[א-ת]*)(?![א-ת])|$)", re.S)


def spell_digits(match):
    """Keep a cited number in the sentence as letters, so that two sources stay two sentences."""
    return re.sub(r"\d", lambda d: "abcdefghij"[int(d[0])], match[0])


def facts(text, linked, words):
    """Values that can be set against another definition without reading intent."""
    out = {}
    ages = {(bool(neg), int(n)) for neg, n in AGE.findall(text)}
    # An age among other conditions is an eligibility test, not the meaning of the term.
    if len(ages) == 1 and len(WORD.findall(text)) <= 10:
        under, age = ages.pop()
        out["age"] = ["under" if under else "from", age]
    for kind, phrase in INCLUDE.findall(text):
        key = words.form_key(phrase)
        if key:
            out.setdefault("in" if kind == "לרבות" else "out", {})[key] = phrase.strip()
    # Numbers inside citations are section numbers or years, not values.
    values, masked = [], text
    for shown in sorted(linked, key=len, reverse=True):
        if shown:
            masked = masked.replace(shown, " " + re.sub(r"\d", "#", shown) + " ")

    masked = IDENTIFIER.sub(spell_digits, CITATION.sub(spell_digits, masked))

    def take(match):
        # Two budget years or index months describe different periods, not a conflict.
        if re.fullmatch(r"1[89]\d\d|20\d\d", match[0]):
            return match[0]
        values.append(match[0])
        return " NUM "
    frame = re.sub(r"(?<![\d#])\d+(?:[.,:/]\d+)*%?", take, masked)
    if values and len(WORD.findall(frame)) >= 4:
        out["frame"] = hashlib.sha256(words.form_key(frame).encode()).hexdigest()[:12]
        out["values"] = values
    return out


def number_key(value):
    """1,200 equals 1200, and 3.50 equals 3.5."""
    value = re.sub(r"^0+(?=\d)", "", value.replace(",", ""))
    return re.sub(r"\.?0+(?=%?$)", "", value) if re.fullmatch(r"\d+\.\d+%?", value) else value


def clock(value):
    """22, 22.00 and 22:00 as one time of day, or None."""
    match = re.fullmatch(r"(\d{1,2})(?:[.:](\d\d))?", value)
    if not match or int(match[1]) > 24 or int(match[2] or 0) > 59:
        return None
    return f"{int(match[1]) % 24:02d}:{match[2] or '00'}"


def value_keys(members):
    """Comparable values for one sentence. A slot that any text prints as 22:00 holds a time in all of them."""
    columns = []
    for column in zip(*members, strict=True):
        times = [clock(v) for v in column]
        timed = None not in times and any(":" in v for v in column)
        columns.append(times if timed else [number_key(v) for v in column])
    return [" · ".join(row) for row in zip(*columns, strict=True)]


def contradictions(group):
    """Pairs of texts that state incompatible values. Everything else stays 'different'.

    Returns [kind, [[position, value], ...]] sets. Members with equal values agree.
    A third item is the value to compare by, when equal values are printed differently.
    """
    out, frames, ages = [], collections.defaultdict(list), collections.defaultdict(list)
    includes, excludes = collections.defaultdict(list), collections.defaultdict(list)
    for i, d in enumerate(group):
        f = d["facts"]
        if d["deleted"]:
            continue
        if "age" in f:
            ages[f["age"][0]].append([i, f["age"][1]])
        elif "frame" in f:
            frames[f["frame"]].append([i, f["values"]])
        for key, phrase in f.get("in", {}).items():
            includes[key].append([i, phrase])
        for key, phrase in f.get("out", {}).items():
            excludes[key].append([i, phrase])
    for side, members in ages.items():
        if len({v for _, v in members}) > 1:
            out.append(["age-" + side, members])
    for members in frames.values():
        keys = value_keys([v for _, v in members])
        if len(set(keys)) > 1:
            shown = [" · ".join(v) for _, v in members]
            plainly = len(set(shown)) == len(set(keys))
            out.append(["value", [[i, v] if plainly else [i, v, key] for (i, _), v, key in zip(members, shown, keys)]])
    for key in sorted(includes.keys() & excludes.keys()):
        members = [[i, "לרבות " + p] for i, p in includes[key]] + [[i, "למעט " + p] for i, p in excludes[key]]
        if len({i for i, _ in members}) > 1:
            out.append(["scope", members])
    return out


def bucket(key):
    h = 0
    for char in key:
        h = (h * 31 + ord(char)) % 256
    return f"{h:02x}"


def collect(insts, texts, redirects, pairs=()):
    """All definitions, with resolved reference targets, in catalog order."""
    words = Words(pairs)
    observed = collections.defaultdict(dict)
    skipped = collections.Counter()

    def observe(k, n, state, emitted):
        link = insts[k]["links"][n]
        state["explicit_target"] = link["target"] is not None and not re.search(r"^\s*[=*+-]|=\s*$", link["target"])
        state["shown"] = link["text"]
        observed[k][n] = state, emitted

    # Keep the decoder's view of one instrument only where a definition needs it.
    raw = {k: list(extract(text)) for k, text in texts.items()}
    # Section 1 of a schedule is not section 1 of the law.
    starts = {k: [(s["line"], s["ctx"]) for s in insts[k]["sections"]] for k in raw}
    for k, text in texts.items():
        read = {p[0] for d in raw[k] for p in d["parts"]}
        for n, line in enumerate(COMMENT.sub(lambda m: "\n" * m[0].count("\n"), text).split("\n"), 1):
            if n not in read and re.match(r'^:+-\s*"', line.translate(QUOTES)):
                skipped["marked line without a recognized pattern"] += 1
    needed = {k: {p[0] for d in ds for p in d["parts"]} for k, ds in raw.items()}
    refs.decode(insts, redirects, observe=lambda k, n, s, e:
                observe(k, n, s, e) if insts[k]["links"][n]["line"] in needed.get(k, ()) else None)
    index = refs.Index(insts, redirects)
    titles = [i["title"] for i in insts]
    out = []
    for k in sorted(raw):
        links = collections.defaultdict(list)
        for n, link in enumerate(insts[k]["links"]):
            links[link["line"]].append(n)
        for d in raw[k]:
            if d["inserted"]:
                skipped["wording inserted into another enactment"] += 1
                continue
            terms = [t for t in dict.fromkeys(d["terms"]) if term_key(t)]
            if not terms:
                skipped["no Hebrew term"] += 1
                continue
            text = plain(" ".join(p[2][p[1]:] for p in d["parts"])).lstrip(" ,-–—")
            text = SMALL.sub(r"\1", text)
            deleted = not WORD.search(text)
            found = references(d, links, observed[k], k, index, titles)
            linked = [plain(p[2][a:b]) for p in d["parts"] for a, b in p[3] if a >= p[1]]
            internal = any(observed[k].get(n, ({},))[0].get("cls") in ("internal", "struct", "ambiguous", "self") and
                           not (observed[k][n][0].get("law") and observed[k][n][0]["law"][0] == "ok")
                           for p in d["parts"] for j, n in enumerate(links.get(p[0], []))
                           if j < len(p[3]) and p[3][j][0] >= p[1])
            alias = bool(linked) and exact_key(text) == exact_key(linked[0])
            out.append(dict(
                law=k, terms=terms, section=d["section"],
                ctx=next((ctx for line, ctx in reversed(starts[k]) if line <= d["line"]), "body"),
                title=d["title"], line=d["line"], kind=d["kind"],
                scope=d["scope"], qualifier=d["qualifier"], text=text, deleted=deleted, refs=found,
                role="alias" if alias and not found else role(d, found, text),
                own=bool(internal or RELATIVE.search(text)),
                keys=[exact_key(text), words.spelling_key(text), words.form_key(text)],
                facts={} if deleted or alias else facts(text, linked, words)))
    by_law = collections.defaultdict(list)
    for i, d in enumerate(out):
        for term in d["terms"]:
            by_law[d["law"], term_key(term)].append(i)
    for i, d in enumerate(out):
        for ref in d["refs"]:
            ref["target"] = []
            if ref["to"] is None or ref["status"] not in ("resolved", "year"):
                continue
            options = [ref["term"]] if ref["term"] else d["terms"]
            # "part" adopts the meaning of its own words, which are not the defined term.
            if d["role"] == "part" and not ref["term"]:
                continue
            hits = [j for t in options for j in by_law.get((ref["to"], term_key(t)), ()) if j != i]
            ref["target"] = sorted(set(hits))
    return out, skipped


# "סעיף 6 לחוק" without a decoded section number: the place is cited but not known.
PLACE = re.compile(r"(?<![א-ת])[ובלמשה]{0,3}(?:סעי(?:ף|פים)|תקנה|פסקה|פרט|תוספת|פרק|סימן|חלק|נספח)(?![א-ת])")


def locate(ref, hits, definitions):
    """Split the definitions found at the cited instrument: (where, confirmed, candidates).

    A target is confirmed only if the text leads to exactly one definition: the only one in
    each cited section, or the only one in an instrument cited as a whole.
    """
    inside = [j for j in hits if definitions[j]["section"] in ref["labels"] and definitions[j]["ctx"] == ref["ctx"]]
    where = "none" if not hits else "section" if inside else "elsewhere" if ref["labels"] else "law"
    found = inside or hits
    if ref["labels"]:
        sure = bool(inside) and len({definitions[j]["section"] for j in inside}) == len(inside)
    else:
        sure = len(hits) == 1 and not ref.get("unit") and not PLACE.search(ref["words"])
    # A different year, or a printed name that the link does not match, leaves the instrument itself open.
    if ref["status"] != "resolved" or ref.get("editor"):
        sure = False
    return where, found if sure else [], [] if sure else found


def display_ref(ref, key, whole, definitions):
    """One term's view. A clause such as "כהגדרתם" adopts a different text for each term."""
    row = {"w": ref["words"], "s": ref["status"]}
    wanted = term_key(ref["term"]) if ref["term"] else key
    target = [j for j in ref["target"] if wanted in map(term_key, definitions[j]["terms"])]
    where, confirmed, candidates = locate(ref, target, definitions)
    if ref["to"] is not None and (whole or ref["term"]):
        row["f"] = where
    if ref["to"] is not None:
        row["to"] = ref["to"]
    if ref["labels"]:
        row["l"] = ref["labels"]
        if ref["ctx"] != "body":
            row["c"] = ref["ctx"]
    for source, name in (("editor", "e"), ("unit", "u"), ("term", "t")):
        if ref.get(source):
            row[name] = ref[source]
    if confirmed:
        row["d"] = confirmed
    if candidates:
        row["m"] = candidates
    return row


def package(definitions):
    """Shards by term. Group numbers let a client label any pair without redoing the analysis."""
    groups = collections.defaultdict(list)
    for i, d in enumerate(definitions):
        for key in dict.fromkeys(term_key(t) for t in d["terms"]):
            groups[key].append(i)
    shards = {f"{i:02x}": {} for i in range(256)}
    terms = []
    for key, ids in sorted(groups.items()):
        rows, numbers = [], [{}, {}, {}]
        for i in ids:
            d = definitions[i]
            shown = [t for t in d["terms"] if term_key(t) == key]
            same = [numbers[n].setdefault(d["keys"][n], len(numbers[n])) for n in range(3)]
            row = {"id": i, "law": d["law"], "t": shown[0], "n": d["line"], "x": d["text"][:TEXT_LIMIT], "g": same}
            if len(d["text"]) > TEXT_LIMIT:
                row["cut"] = 1
            for source, name in (("section", "sec"), ("scope", "sc"), ("qualifier", "q"), ("role", "r")):
                if d[source]:
                    row[name] = d[source]
            if len(d["terms"]) > 1:
                row["all"] = d["terms"]
            if d["own"]:
                row["own"] = 1
            if d["deleted"]:
                row["del"] = 1
            if d["refs"]:
                row["refs"] = [display_ref(r, key, d["role"] != "part", definitions) for r in d["refs"]]
            rows.append(row)
        entry = {"d": rows}
        conflicts = contradictions([definitions[i] for i in ids])
        if conflicts:
            entry["c"] = conflicts
        # Include the adopted text, so a reference can be read and compared in place.
        outside = sorted({j for row in rows for r in row.get("refs", ()) for j in (*r.get("d", ()), *r.get("m", ()))} - set(ids))
        if outside:
            entry["o"] = [{"id": j, "law": definitions[j]["law"], "t": definitions[j]["terms"][0],
                           "sec": definitions[j]["section"], "x": definitions[j]["text"][:TEXT_LIMIT]} for j in outside]
        shards[bucket(key)][key] = entry
        forms = list(dict.fromkeys(r["t"] for r in rows))
        terms.append([key, len({r["law"] for r in rows}), *([forms] if forms != [key] else [])])
    return shards, terms


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def write(out, laws, revisions, insts, texts, definitions, skipped):
    shards, terms = package(definitions)
    meta = []
    pages = {row[0] for row in laws}
    for k, inst in enumerate(insts):
        row = [instrument_type(inst["title"], laws[k][0], pages), commencement(texts.get(k, ""), inst["title"])]
        if GENDERED_TITLE.search(inst["title"]):
            row.append(1)
        meta.append(row)
    files = {f"{key}.json": dump(value) for key, value in shards.items()}
    files["terms.json"] = dump({"forms": FORMS, "terms": terms})
    files["instruments.json"] = dump({"types": {k: list(v) for k, v in TYPES.items()}, "rows": meta})
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    for name, data in files.items():
        (out / name).write_bytes(data)
    roles = collections.Counter(d["role"] or "own text" for d in definitions)
    status = collections.Counter(r["status"] for d in definitions for r in d["refs"])
    manifest = {
        "catalog": signature(laws), "instruments": len(laws), "instruments_read": len(texts),
        "instruments_with_definitions": len({d["law"] for d in definitions}),
        "definitions": len(definitions), "terms": len(terms), "roles": dict(sorted(roles.items())),
        "references": dict(sorted(status.items())), "skipped": dict(sorted(skipped.items())),
        "revisions_sha256": hashlib.sha256(dump(revisions)).hexdigest(),
        "hashes": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())},
        "license": "https://creativecommons.org/licenses/by-sa/4.0/",
    }
    (out / "manifest.json").write_bytes(dump(manifest))
    return manifest


def validate(laws, revisions, out):
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["catalog"] != signature(laws) or
            manifest["revisions_sha256"] != hashlib.sha256(dump(revisions)).hexdigest()):
        raise ValueError("Rebuild the definitions for the current catalog")
    if {p.name for p in out.glob("*.json")} != {*manifest["hashes"], "manifest.json"}:
        raise ValueError("Unexpected or missing definition files")
    for name, expected in manifest["hashes"].items():
        if hashlib.sha256((out / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Stale definition file {name}")
    return manifest


def stale(expected, out):
    """Names of the files that a rebuild would change."""
    names = {p.name for p in expected.glob("*.json")} | {p.name for p in out.glob("*.json")}
    return sorted(n for n in names if not (expected / n).exists() or not (out / n).exists() or
                  (expected / n).read_bytes() != (out / n).read_bytes())


def load_source(source, laws, revisions):
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    pages = {p["title"]: p for p in manifest}
    insts, texts = [], {}
    for k, (row, revision) in enumerate(zip(laws, revisions, strict=True)):
        page = pages["מקור:" + row[0]]
        if page["revid"] != revision:
            raise ValueError(f"{row[0]}: source revision differs from the published catalog")
        text = (source / "pages" / f"{page['pageid']}.txt").read_text(encoding="utf-8")
        insts.append(parse_page(page["pageid"], page["title"], text))
        texts[k] = text
    return insts, texts, json.loads((source / "redirects.json").read_text(encoding="utf-8"))


def show(term, laws):
    key = term_key(term)
    entry = json.loads((OUT / f"{bucket(key)}.json").read_text(encoding="utf-8")).get(key)
    if not entry:
        print("No extracted definition of", term)
        return 1
    for d in entry["d"]:
        print(f'{laws[d["law"]][1]} § {d.get("sec", "-")} [{d.get("r", "own text")}] {d["t"]}: {d["x"]}')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=ROOT / "source/wikisource")
    parser.add_argument("--check", action="store_true", help="check the catalog, revisions and file hashes, without source pages")
    parser.add_argument("--check-source", action="store_true", help="rebuild from --source and compare every file")
    parser.add_argument("--term")
    args = parser.parse_args()
    data = ROOT / "docs/data"
    laws = json.loads((data / "laws.json").read_text(encoding="utf-8"))
    revisions = json.loads((data / "search/manifest.json").read_text(encoding="utf-8"))["revisions"]
    if args.check:
        validate(laws, revisions, OUT)
        print("Definition files match the catalog and their recorded hashes. Source pages were not read.")
        return 0
    if args.term:
        return show(args.term, laws)
    pairs = json.loads((data / "search/spelling.json").read_text(encoding="utf-8"))["pairs"]
    insts, texts, redirects = load_source(args.source, laws, revisions)
    definitions, skipped = collect(insts, texts, redirects, pairs)
    if args.check_source:
        with tempfile.TemporaryDirectory() as dirname:
            write(Path(dirname), laws, revisions, insts, texts, definitions, skipped)
            changed = stale(Path(dirname), OUT)
        print("Definition files differ from a rebuild: " + ", ".join(changed) if changed
              else "Definition files match a rebuild from the source pages")
        return 1 if changed else 0
    manifest = write(OUT, laws, revisions, insts, texts, definitions, skipped)
    print(json.dumps({k: v for k, v in manifest.items() if k != "hashes"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
