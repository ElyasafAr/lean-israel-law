#!/usr/bin/env python3
"""Decode every reference in build/instruments.json into build/refs.json.

The open law book marks references as [[text]] or [[target|text]] and
its own renderer decodes them. This file is an independent decoder of
the same convention. It is code, not proof: it decides what a reference
claims to point at. Whether the claim holds is checked afterwards, in
Lean for section and instrument existence, and in tools/checks.py.

Classes written out, per reference:
  internal   a section of the same instrument, with a target context
  ambiguous  an unqualified number in both the body and the citing schedule
  cross      a section of another, named instrument
  external   another instrument as a whole
  self       the instrument itself ("חוק זה")
  struct     a part, chapter, sign, schedule, form or item
  unattributed  names a law by a shorthand or by context that the
                decoder could not tie to an instrument
  skip       not a legal reference (Wikipedia, web address, image,
             gazette document)
  other      not decoded
"""
import collections
from copy import deepcopy
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "build")

LABEL = r"\d+[א-ת]{0,3}\d{0,2}"
KIND = (r"(?:חוק[-־ ]יסוד|חוק|פקודת|פקודה|תקנות[-־ ]שעת[-־ ]חירום|תקנות|תקנון|צו|כללי|כללים|"
        r"הודעת|הודעה|אכרזת|אכרזה|הכרזת|הכרזה|החלטת|החלטה|הוראות|היתר|דברי?[-־ ]המלך|"
        r"אמנת|אמנה|מגילת|רשיון|הסכם|נוהל|הנחיות|מנשר)")
PREFIX = "ושלבמכה"
STRUCT = re.compile(r"(?:^|[\s(])[" + PREFIX + r"]{0,3}(?:פרק|פרקים|סימן|סימנים|חלק|חלקים|תוספת|תוספות|"
                    r"טופס|טפסים|פרט|פרטים|פריט|פריטים|נספח|נספחים|לוח|לוחות)(?=[\s,'\"׳״:.)]|$)")
SECWORD = re.compile(r"(?:^|[\s(])[" + PREFIX + r"]{0,3}(?:סעיף|סעיפים|סעיפי|תקנה|תקנות|תקנת|כלל|כללים)\s+"
                     r"(" + LABEL + r")((?:\s?\([^()\s]{1,4}\))*)")
BARE = re.compile(r"^(?:ו-|ו־|או\s+|עד\s+|ו(?=\d))?\s*(" + LABEL + r")((?:\s?\([^()\s]{1,4}\))*)"
                  r"(?:[\s,]*(?:ו-|או\s+|עד\s+)?\([^()\s]{1,4}\))*(?:\s+(?:רישה|סיפה|רישא|סיפא))?[.,;]?$")
BARE_RANGE = re.compile(r"^(?:ו-|ו־|או\s+|ו(?=\d))?\s*(" + LABEL + r")\s*(?:עד|-|–)\s*(" + LABEL + r")[.,;]?$")
LOCAL = re.compile(r"(?:^|\s)[" + PREFIX + r"]{0,3}(?:(?:סעיף|סעיפים|תקנה|תקנות|פסקה|פסקאות|הגדרה)\s+(?:האמור|הקודם|קטן|קטנים|משנה)|אות[והםן]\s+(?:סעיף|סעיפים|תקנה|תקנות|פסקה|הגדרה)|סעיף\s+זה|תקנה\s+זו|פסקה\s+זו)")
RANGE_END = re.compile(r"\sעד\s+(" + LABEL + r")(?![\d.])")
LAWPART = re.compile(r"(?:^|\s)([" + PREFIX + r"]{0,3})\"?(" + KIND + r")(?=[\s,:]|$)(.*)$")
OTHER_LAW = re.compile(r"\s[" + PREFIX + r"]{0,2}(?:דין\s+ה(?:חדש|קודם|ישן)|נוסח\s+ה(?:חדש|קודם|ישן))")
SELF_TAIL = re.compile(r"^\s*(?:זה|זו|זאת|אלה|אלו)(?=[\s,.;)]|$)")
PREV_TAIL = re.compile(r"^\s*(?:האמור|האמורה|האמורות|האמורים|הנזכר|הנזכרת|הנ\"ל)")
SAME_LAW = re.compile(r"(?:^|\s)[" + PREFIX + r"]{0,2}אות[והםן]\s+" + KIND)
CONNECT = re.compile(r"^[\s,;]*(?:ו-?|ו־|או|עד)?[\s]*$")
YEAR_TAIL = re.compile(r",?\s*(?:ה?תש[א-ת]{0,2}[\"'][א-ת]?|ה?תש[א-ת]{1,3})\s*[-]\s*(\d{4})$")
GREG_TAIL = re.compile(r",\s*(\d{4})$")
AFTER_LAW = re.compile(r"^\s*(?:\(\()?\s*(?:של\s+|ש?ל|ש?ב|מ)(" + KIND + r")(?=[\s,]|$)(.{0,30})")


def norm(s):
    s = s.replace("״", '"').replace("”", '"').replace("“", '"').replace("''", '"')
    s = s.replace("׳", "'").replace("’", "'").replace("`", "'")
    s = re.sub(r"[־–—‑]", "-", s)
    s = s.replace("((", "").replace("))", "").replace("_", " ")
    s = re.sub(r"\s*-\s*", "-", s)
    s = re.sub(r"\s+", " ", s).strip(" .,;:")
    return s


def split_year(n):
    m = YEAR_TAIL.search(n) or GREG_TAIL.search(n)
    if m:
        return n[:m.start()].strip(" ,"), m.group(1)
    return n, None


class Index:
    def __init__(self, insts, redirects):
        self.titles = [i["page"].split(":", 1)[1] for i in insts]
        self.full = collections.defaultdict(set)
        self.base = collections.defaultdict(set)
        self.year = {}
        self.prio = collections.defaultdict(int)   # (name, k) -> how directly k carries the name
        for k, i in enumerate(insts):
            sub = "/" in self.titles[k]            # a sub-page: a draft or a variant view
            names = [(self.titles[k], 1 if sub else 3), (i["title"], 1 if sub else 3)] + \
                    [(f, 1) for f in i.get("former", [])]
            b0, y0 = split_year(norm(i["title"]))
            self.year[k] = y0
            for nm, pr in names:
                n = norm(nm)
                b, _ = split_year(n)
                for key in (n, b):
                    self.prio[(key, k)] = max(self.prio[(key, k)], pr)
                self.full[n].add(k)
                self.base[b].add(k)
        by_title = {norm(t): k for k, t in enumerate(self.titles)}
        for src, dst in redirects.items():
            k = by_title.get(norm(dst.split(":", 1)[1] if dst.startswith("מקור:") else dst))
            if k is None:
                continue
            n = norm(src.split(":", 1)[1] if src.startswith("מקור:") else src)
            self.full[n].add(k)
            self.base[split_year(n)[0]].add(k)
            for key in (n, split_year(n)[0]):
                self.prio[(key, k)] = max(self.prio[(key, k)], 2)

    def best(self, key, cands):
        """Of several instruments carrying a name, the one that carries it most directly."""
        cands = list(cands)
        if len(cands) <= 1:
            return cands
        top = max(self.prio[(key, k)] for k in cands)
        return [k for k in cands if self.prio[(key, k)] == top]

    def lookup(self, name):
        """-> (status, idx). status: ok, year (name matches, year differs), ambiguous, none."""
        n = norm(name)
        f = self.best(n, self.full.get(n, ()))
        if len(f) == 1:
            return "ok", f[0]
        b, y = split_year(n)
        cands = set(self.best(b, self.base.get(b, set()))) | set(f)
        if not cands:
            return "none", None
        if y:
            same = [k for k in cands if self.year.get(k) == y]
            if len(same) == 1:
                return "ok", same[0]
            if len(same) > 1:
                return "ambiguous", None
            noyear = [k for k in cands if self.year.get(k) is None]
            if len(cands) == 1 and noyear:
                return "ok", noyear[0]
            if len(cands) == 1:
                return "year", next(iter(cands))
            return "none", None
        if len(cands) == 1:
            return "ok", next(iter(cands))
        return "ambiguous", None


def strip_candidates(s):
    """The name as written, then with 1..3 leading prefix letters removed."""
    out = [s]
    t = s
    for _ in range(3):
        if t and t[0] in PREFIX and len(t) > 2:
            t = t[1:]
            out.append(t)
        else:
            break
    return out


SHORTHAND = re.compile(r"^ה?(?:חוק|פקודה|תקנות|צו|כללים|תקנון|אמנה|הסכם)(?:\s+ה?עיקרי(?:ת|ות|ים)?)?$")


def parse_anchor(a):
    """-> (kind, labels, subpath). kind: section, bare, struct, none."""
    a = a.strip()
    if not a:
        return "none", [], ""
    sm = SECWORD.search(a)
    st = STRUCT.search(a)
    # Treat anchors naming both a section and a structural unit conservatively.
    if st:
        return "struct", [], ""
    if sm:
        labels = [sm.group(1)]
        rm = RANGE_END.search(a, sm.end())
        if rm:
            labels.append(rm.group(1))
        return "section", labels, re.sub(r"\s", "", sm.group(2))
    bm = BARE.match(a)
    if bm:
        return "bare", [bm.group(1)], re.sub(r"\s", "", bm.group(2))
    rm = BARE_RANGE.match(a)
    if rm:
        return "bare", [rm.group(1), rm.group(2)], ""
    if LOCAL.search(a):
        return "local", [], ""
    return "none", [], ""


def split_spec(spec):
    """-> (anchor_text, law_text, law_mode). law_mode: name, self, prev, None."""
    om = OTHER_LAW.search(spec)
    if om:
        return spec[:om.start()], "החוק", "name"   # "לדין החדש": a law named only by a description
    if SAME_LAW.search(spec):
        m = SAME_LAW.search(spec)
        return spec[:m.start()], None, "prev"
    pos = 0
    while True:
        m = LAWPART.search(spec, pos)
        if not m:
            return spec, None, None
        kind, tail = m.group(2), m.group(3)
        # "תקנות 5", "כללים 3(א)": the word introduces a section number, not a name
        if kind in ("תקנות", "כללים", "כללי", "הוראות") and re.match(r"^\s+(?:" + LABEL + r")(?=[\s,(.]|$)", tail) \
                and not re.match(r"^\s+\d{4}\b", tail):
            pos = m.start(2) + 1
            continue
        if kind == "הוראות" and re.match(r"^\s+[" + PREFIX + r"]{0,2}(?:סעיף|סעיפים|תקנה|תקנות|פרק|סימן|חלק|חוק|פקוד)", tail):
            pos = m.start(2) + 1
            continue
        anchor = spec[:m.start()]
        if SELF_TAIL.match(tail):
            return anchor, None, "self"
        if PREV_TAIL.match(tail):
            return anchor, None, "prev"
        return anchor, (kind + tail).strip(), "name"


# A parsed schedule index is an encounter order, not its printed ordinal.
# Bind named schedules through their actual headings, never by ordinal arithmetic.
SCHEDULE_NAME = r"ה?תוספת(?:\s+[\w׳']+)?"
SCHEDULE_SUFFIX = re.compile(r"\s+(?:ש?[בל])?(" + SCHEDULE_NAME + r")$")
SCHEDULE_PREFIX = re.compile(r"^(" + SCHEDULE_NAME + r")\s+(?=סעיף|תקנה|כלל)")


def schedule_name(text):
    text = norm(text.replace("__NOSUB__", ""))
    text = re.sub(r"^ה?תוספת(?:\s+ה?)?", "", text)
    return text.replace("שנייה", "שניה")


def schedule_anchor(anchor, *, experimental=False):
    """Recognize a simple section and schedule. Audits may also inspect ranges."""
    anchor = anchor.strip(" .,;")
    match = SCHEDULE_SUFFIX.search(anchor) or SCHEDULE_PREFIX.search(anchor)
    if match:
        section = anchor[:match.start()] + anchor[match.end():]
        # Audit two endpoints of a single explicit range. Never infer
        # intermediate labels or a context for a nested form.
        if SECWORD.fullmatch(section) or (experimental and re.fullmatch(
                SECWORD.pattern + r"\s+עד\s+" + LABEL, section)):
            return schedule_name(match[1]), parse_anchor(section)
    return None


class SectionIndex:
    def __init__(self, inst):
        self.keys = {(s["ctx"], s["label"]) for s in inst["sections"] if s["label"]}
        self.numbered = {ctx for ctx, _ in self.keys}
        self.schedules = collections.defaultdict(list)
        for h in inst["headings"]:
            if "schedule_ctx" in h and re.match(r"^ה?תוספת\b", h["text"]):
                self.schedules[schedule_name(h["text"])].append(h["schedule_ctx"])

    def named_schedule(self, name, source_ctx):
        if name in ("זו", "זאת"):
            return source_ctx if source_ctx in self.numbered and source_ctx != "body" else None
        candidates = self.schedules.get(name, [])
        if name == "":
            candidates = [ctx for group in self.schedules.values() for ctx in group]
        if len(candidates) == 1 and candidates[0] in self.numbered:
            return candidates[0]
        return None

    def unqualified(self, source_ctx, label):
        """A schedule may cite itself or the body, never a sibling by accident."""
        if source_ctx != "body" and (source_ctx, label) in self.keys:
            return None if ("body", label) in self.keys else source_ctx
        return "body"


def check_alignment(instruments, decoded):
    """References use positional indices. Reject partial or reordered tables before zipping."""
    titles = decoded["titles"]
    if (len(decoded["refs"]) != len(instruments) or
            titles != [i["page"].split(":", 1)[1] for i in instruments]):
        raise ValueError("Instrument and reference tables disagree. Run tools/refs.py again.")
    if len(set(titles)) != len(titles):
        raise ValueError("The title index must have unique entries")


def decode(insts, redirects, *, observe=None, experimental=False):
    """Decode a collection, optionally observing each link and its own outputs.

    observe(instrument_index, link_index, state, emitted) receives zero-based
    indices, including for skipped links. The experimental rules are opt-in
    for off-line comparisons and never enabled by the production CLI.
    """
    idx = Index(insts, redirects)
    sections = [SectionIndex(i) for i in insts]
    stats = collections.Counter()
    out = []

    for k, inst in enumerate(insts):
        links = inst["links"]
        own_names = {norm(idx.titles[k]), norm(inst["title"]), split_year(norm(inst["title"]))[0]}
        # pass 1: decode each link on its own; collect shorthand definitions
        dec = []
        aliases = []  # (position, shorthand, law name)
        for n, l in enumerate(links):
            tgt, text = l["target"], l["text"]
            d = {"n": n, "site": l["site"], "line": l["line"], "text": text, "cls": None,
                 "law_mode": None, "law_text": None, "kind": "none", "labels": [], "sub": "",
                 "marker": None}
            dec.append(d)
            raw = tgt if tgt is not None else text
            low = raw.strip()
            if (low.startswith(("http:", "https:", "//", "w:", "קובץ:", "תמונה:", "File:", "s:", "wikt:", "ויקיפדיה:", "c:"))
                    or re.match(r"^(?:ec:|i:)?\d+:\d+$", low) or re.match(r"^\d{5,}", low) or re.match(r"^[a-z]{1,3}:", low)):
                d["cls"] = "skip"
                continue
            text = re.sub(r"\(\(|\)\)|</?[a-z]+>", "", text)
            d["text"] = text
            spec = text
            anchor_override = None
            if tgt is not None:
                t = tgt.replace("$", text).strip()
                if t.startswith("*"):
                    t = t[1:].strip()
                if t.startswith("="):
                    lawname = split_spec(text)[1] or text
                    aliases.append((n, norm(t[1:]), lawname))
                    spec = text
                elif t.endswith("="):
                    d["forced_law"] = t[:-1].strip()
                    a_, lw_, _m = split_spec(text)
                    aliases.append((n, norm(lw_ or text), t[:-1].strip()))
                    spec = text
                elif t.startswith("+") or t.startswith("-"):
                    d["marker"] = t[0]
                    rest = t[1:].strip()
                    if rest.startswith("#"):
                        anchor_override = rest[1:].strip()
                    elif rest:
                        spec = rest
                elif t.startswith("#"):
                    anchor_override = t[1:].strip()
                elif re.match(r"^" + LABEL + r"(?:[.(][^\s]*)?$", t):
                    anchor_override = t
                else:
                    spec = t
            anchor_text, law_text, law_mode = split_spec(spec)
            if anchor_override is not None:
                # the anchor is given explicitly; only the law comes from the text
                _a, law_text, law_mode = split_spec(text)
                anchor_text = anchor_override
                kind, labels, sub = parse_anchor(anchor_text)
                if kind in ("none", "local"):
                    bm = re.match(r"^(" + LABEL + r")", anchor_text)
                    if bm:
                        kind, labels = "section", [bm.group(1)]
                if kind == "bare":
                    kind = "section"
            else:
                kind, labels, sub = parse_anchor(anchor_text)
            # A maqaf in the shorthand can hide the whole law qualifier
            # from split_spec. Only a previous explicit definition licenses
            # the spaced spelling. An unresolved qualifier still blocks local
            # fallback. Do not rewrite the source text or global alias table.
            if (experimental and law_mode is None and kind in ("section", "bare", "struct")
                    and re.search(r"(?:^|\s)(?:ש?[בלמ])?חוק[־-]היסוד$",
                                  text if anchor_override is not None else spec)):
                law_text, law_mode = "חוק־היסוד", "name"
                d["defined_basic_law"] = True
            if "forced_law" in d:
                d.pop("defined_basic_law", None)
                law_text, law_mode = d["forced_law"], "name"
            unit = STRUCT.search(anchor_text) if kind == "struct" else None
            if unit:
                d["schedule"] = schedule_anchor(anchor_text, experimental=experimental)
            if kind == "section" and anchor_override is not None:
                # A numeric anchor may display a schedule qualifier, even across laws.
                shown = split_spec(text)[0]
                if re.search(r"\b[שבלוה]{0,3}תוספת\b", shown):
                    kind = "struct"
                    qualified = schedule_anchor(shown, experimental=experimental)
                    if qualified and qualified[1][1] == labels:
                        d["schedule"] = qualified
            d.update(kind=kind, labels=labels, sub=sub, law_text=law_text, law_mode=law_mode,
                     numbered_unit=bool(unit and re.match(r"\s+\d", anchor_text[unit.end():])),
                     explicit_anchor=anchor_override is not None)

        def alias_for(name, n):
            nm = norm(name)
            cands = [a for a in aliases if a[1] in (nm, "ה" + nm) or ("ה" + a[1]) == nm]
            if not cands:
                return None
            before = [a for a in cands if a[0] <= n]
            return (before[-1] if before else cands[0])[2]

        def resolve(name, n, depth=0):
            """-> (status, idx, cleaned). status: ok, year, self, ambiguous, shorthand, none."""
            name = re.sub(r"\(\(.*?\)\)", "", name)
            name = norm(name)
            best = None
            for c in strip_candidates(name):
                if depth < 3:
                    al = alias_for(c, n)
                    if al and norm(al) != c:
                        return resolve(al, n, depth + 1)
                if c in own_names:
                    return "self", k, c
                st, i = idx.lookup(c)
                if st in ("ok", "year"):
                    return ("self" if i == k else st), i, c
                if st == "ambiguous" and best is None:
                    best = ("ambiguous", None, c)
                if re.match("^" + KIND + r"(?=[\s,:]|$)", c) and best is None:
                    best = ("none", None, c)
                    # a name with a trailing qualifier: "חוק העונשין כפי שתוקן"
                    words = c.split(" ")
                    for cut in range(len(words) - 1, 1, -1):
                        st2, i2 = idx.lookup(" ".join(words[:cut]))
                        if st2 == "ok" and cut >= max(2, len(words) - 6) and \
                                re.match(r"^(?:\(|כפי|לרבות|או|ו|,|שב|של|\[)", words[cut]):
                            return ("self" if i2 == k else "ok"), i2, " ".join(words[:cut])
            if best is None:
                return "none", None, name
            if SHORTHAND.match(best[2]):
                return "shorthand", None, best[2]
            return best

        # pass 2: context (chains, forward and previous law)
        last_law = {}   # site -> (status, idx, name)
        for d in dec:
            if d["cls"] == "skip":
                stats["skip"] += 1
                continue
            n = d["n"]
            l = links[n]
            # Ordinary links are still unclassified here. Only unmarked numbers
            # separated by a list connector can inherit the preceding context.
            prev = None
            if (d["kind"] == "bare" and l["target"] is None and d["law_mode"] is None
                    and n > 0 and links[n - 1]["line"] == l["line"] and l["gap"] is not None
                    and CONNECT.fullmatch(l["gap"]) and dec[n - 1]["cls"] != "skip"):
                prev = dec[n - 1]
            kind = d["kind"]
            if kind == "bare":
                # [[בפרטים 4]], [[5]], [[ו-6]] is one list of items. A chapter
                # heading or explicit section target must not start such a list.
                d["numbered_unit"] = bool(prev and prev["numbered_unit"])
                kind = "struct" if d["numbered_unit"] else "section"
                if prev and prev.get("schedule"):
                    d["schedule"] = (prev["schedule"][0], ("section", d["labels"], d["sub"]))
                    kind = "struct"
                elif experimental and prev and prev["akind"] == "struct" and prev["law"]:
                    # A continuation of an unsupported external structure
                    # remains unsupported, even when its label exists locally.
                    kind = "struct"
            d["akind"] = kind

            # which law?
            law = None  # (status, idx, name)
            if d.get("defined_basic_law"):
                definitions = {norm(full) for pos, short, full in aliases if pos < n and short == "חוק היסוד"}
                if len(definitions) == 1:
                    full = definitions.pop()
                    status, target = idx.lookup(full)
                    law = (status, target, full)
                    d["heur"] = "defined-basic-law"
                else:
                    law = ("ambiguous" if definitions else "none", None, d["law_text"])
            elif d["law_mode"] == "name":
                law = resolve(d["law_text"], n)
            elif d["law_mode"] == "self":
                law = ("self", k, "")
            elif d["law_mode"] == "prev" or d["marker"] == "-":
                law = last_law.get(d["site"]) or ("context", None, "")
            elif d["marker"] == "+":
                law = ("forward", None, "")
            elif kind == "section" and re.search(r"\sהאמור(?:ים)?$", d["text"].strip()) and last_law.get(d["site"]) \
                    and last_law[d["site"]][0] != "self":
                law = last_law[d["site"]]
                d["heur"] = "said-section"
            elif prev and prev.get("chain_law"):
                law = prev["chain_law"]
            # A bare continuation may carry the context through several links,
            # including a + marker whose target will be resolved in the next pass.
            # An explicit section number cannot settle an unresolved law.
            # Propagate that uncertainty through the experimental list too.
            if (law and (kind == "section" or d.get("schedule") or d["marker"]
                         or (experimental and kind == "struct")) and
                    (law[0] in ("ok", "self", "forward") or
                     (experimental and law[0] == "shorthand") or
                     (law[0] in ("year", "none", "ambiguous") and (experimental or not d["explicit_anchor"])))):
                d["chain_law"] = law
            d["law"] = law
            if law is not None and law[0] in ("ok", "year", "ambiguous", "none") and d["law_mode"] == "name":
                last_law[d["site"]] = law
            elif d["law_mode"] == "name" and law is not None and law[0] == "self":
                last_law[d["site"]] = law

        # forward markers and unmarked sections followed by a law
        for d in dec:
            if d["cls"] == "skip":
                continue
            n = d["n"]
            if d["law"] is not None and d["law"][0] == "forward":
                found = None
                j = n + 1
                while j < len(dec) and links[j]["line"] == links[n]["line"]:
                    lj = dec[j]
                    if lj["cls"] != "skip" and lj.get("law") is not None and lj["law"][0] != "forward":
                        found = lj["law"]
                        break
                    j += 1
                d["law"] = found or ("forward-unresolved", None, "")
            elif d["law"] is None and d["akind"] == "section":
                # walk the chain to its end
                j = n
                while j + 1 < len(dec) and links[j + 1]["line"] == links[n]["line"] and links[j + 1]["gap"] is not None \
                        and CONNECT.match(links[j + 1]["gap"]) and dec[j + 1]["cls"] != "skip" \
                        and dec[j + 1]["kind"] == "bare" and dec[j + 1]["marker"] is None:
                    j += 1
                    if dec[j].get("law") is not None and dec[j]["law_mode"] in ("name", "self"):
                        d["law"] = dec[j]["law"]
                        d["heur"] = "chain"
                        break
                if d["law"] is None:
                    after = links[j]["after"]
                    nxt = dec[j + 1] if j + 1 < len(dec) and links[j + 1]["line"] == links[n]["line"] else None
                    if nxt is not None and nxt["cls"] != "skip" and links[j + 1]["gap"] is not None \
                            and re.match(r"^\s*(?:של\s+|ש?ל|ש?ב|מ)?$", links[j + 1]["gap"]) \
                            and nxt["kind"] == "none" and nxt.get("law") is not None and nxt["law_mode"] in ("name", "prev", "self"):
                        d["law"] = nxt["law"]
                        d["heur"] = "next-link"
                    else:
                        am = AFTER_LAW.match(after)
                        if am and SELF_TAIL.match(am.group(2)):
                            d["law"] = ("self", k, "")
                        elif am:
                            d["law"] = ("plain-text", None, am.group(1))
                            d["heur"] = "plain-text"

        # classify
        rec = {"internal": [], "ambiguous": [], "external": [], "cross": [], "struct": 0}
        observed = ("internal", "cross", "ambiguous", "external")
        for d in dec:
            if d["cls"] == "skip":
                if observe is not None:
                    observe(k, d["n"], deepcopy(d), {name: [] for name in observed})
                continue
            if observe is not None:
                starts = {name: len(rec[name]) for name in observed}
            law, kind = d["law"], d["akind"]
            site = d["site"]
            source_ctx = site.partition(":")[0] if site != "front" else "body"
            target_ctx = "body" if law is not None else None
            if d.get("schedule") and (law is None or law[0] in ("self", "ok")):
                name, parsed = d["schedule"]
                to = law[1] if law and law[0] == "ok" else k
                target_ctx = sections[to].named_schedule(name, source_ctx if to == k else None)
                # Unidentified or unnumbered schedules remain structural links.
                if target_ctx:
                    kind, d["labels"], d["sub"] = parsed

            if kind == "section":
                if law is None or law[0] == "self":
                    cls = "internal"
                    for lb in d["labels"]:
                        ctx = target_ctx or sections[k].unqualified(source_ctx, lb)
                        ref = {"site": site, "label": lb, "sub": d["sub"] if lb == d["labels"][0] else "",
                               "line": d["line"], "text": d["text"]}
                        if ctx is None:
                            cls = "ambiguous"
                            rec["ambiguous"].append(dict(ref, candidates=["body", source_ctx]))
                        else:
                            rec["internal"].append(dict(ref, target_ctx=ctx))
                elif law[0] == "ok":
                    cls = "cross"
                    for lb in d["labels"]:
                        rec["cross"].append({"site": site, "to": law[1], "label": lb, "target_ctx": target_ctx,
                                             "sub": d["sub"] if lb == d["labels"][0] else "",
                                             "line": d["line"], "text": d["text"], "heur": d.get("heur")})
                    if d["law_mode"] == "name":
                        rec["external"].append({"site": site, "to": law[1] if law[0] == "ok" else None, "near": law[1], "name": law[2], "status": law[0],
                                                "line": d["line"], "text": d["text"]})
                elif law[0] in ("none", "ambiguous", "year") and d["law_mode"] == "name":
                    cls = "cross-unresolved"
                    rec["external"].append({"site": site, "to": None, "near": law[1], "name": law[2], "status": law[0],
                                            "line": d["line"], "text": d["text"]})
                elif law[0] in ("none", "ambiguous", "year"):
                    cls = "cross-unresolved"
                else:
                    cls = "unattributed"
            elif kind == "struct":
                cls = "struct"
                rec["struct"] += 1
                if law is not None and d["law_mode"] == "name" and law[0] in ("ok", "year", "none", "ambiguous"):
                    rec["external"].append({"site": site, "to": law[1] if law[0] == "ok" else None, "near": law[1], "name": law[2], "status": law[0],
                                            "line": d["line"], "text": d["text"]})
            elif kind == "local":
                cls = "local"
            else:
                if law is None:
                    cls = "other"
                elif law[0] == "self":
                    cls = "self"
                elif law[0] in ("ok", "year", "none", "ambiguous") and d["law_mode"] == "name":
                    cls = "external"
                    rec["external"].append({"site": site, "to": law[1] if law[0] == "ok" else None, "near": law[1], "name": law[2], "status": law[0],
                                            "line": d["line"], "text": d["text"]})
                elif law[0] == "ok":
                    cls = "context"     # "החוק האמור": the law named just before
                else:
                    cls = "unattributed"
            d["cls"] = cls
            if observe is not None:
                emitted = {name: rec[name][starts[name]:] for name in observed}
                observe(k, d["n"], deepcopy(d), deepcopy(emitted))
            stats[cls] += 1
            if cls == "external" or (cls in ("cross", "cross-unresolved", "struct") and d["law_mode"] == "name"):
                stats["ext:" + law[0]] += 1
            if cls == "other" and len(sys.argv) > 1 and sys.argv[1] == "--other":
                print(links[d["n"]]["target"], "|", d["text"])
            if cls == "unattributed" and len(sys.argv) > 1 and sys.argv[1] == "--unattributed":
                print(law[0], "|", links[d["n"]]["target"], "|", d["text"])
        out.append(rec)
        if os.environ.get("DEBUG") and os.environ["DEBUG"] in idx.titles[k]:
            for d in dec:
                if os.environ.get("DLINE") and str(d["line"]) != os.environ["DLINE"]:
                    continue
                print(d["line"], d["cls"], d.get("akind"), d["labels"], d.get("law"), d.get("heur"), "|", links[d["n"]]["target"], "|", d["text"][:50])

    return {"titles": idx.titles, "refs": out}, stats


def main():
    insts = json.load(open(os.path.join(B, "instruments.json"), encoding="utf-8"))
    red_path = os.path.join(ROOT, "source", "wikisource", "redirects.json")
    redirects = json.load(open(red_path, encoding="utf-8")) if os.path.exists(red_path) else {}
    decoded, stats = decode(insts, redirects)
    json.dump(decoded, open(os.path.join(B, "refs.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    json.dump(dict(stats), open(os.path.join(B, "ref-classes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if len(sys.argv) == 1:
        for c, v in sorted(stats.items(), key=lambda x: -x[1]):
            print(f"{v:8d}  {c}")


if __name__ == "__main__":
    main()
