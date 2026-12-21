#!/usr/bin/env python3
"""Parse the open law book's source markup into build/instruments.json.

The markup (one page per instrument, namespace "מקור:"):

    <שם> title                      the instrument's name
    <מאגר N ...>                    its id in the Knesset legislation database
    = heading =                     part / chapter / sign / schedule
    @ 5א. marginal title            a section
    : (א) text                      a subdivision; depth = number of colons
    [[text]] or [[target|text]]     a reference

This file only reads structure. It never judges whether a reference
is right; that is done in Lean (Gen/) and in tools/checks.py.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "source", "wikisource", "pages")
MANIFEST = os.path.join(ROOT, "source", "wikisource", "manifest.json")
OUT = os.path.join(ROOT, "build", "instruments.json")

COMMENT = re.compile(r"<!--.*?-->", re.S)
HEADING = re.compile(r"^(=+)\s*(.*?)\s*=+\s*$")
SECTION = re.compile(r"^@\s*(.*)$")
SUBLINE = re.compile(r"^(:+)\s*(-?)\s*(.*)$")
# text may itself hold single brackets: [[חוק בתי המשפט [נוסח משולב], התשמ"ד-1984]]
LINK = re.compile(r"\[\[((?:[^\[\]|]|\[[^\[\]]*\])*)(?:\|((?:[^\[\]]|\[[^\[\]]*\])*))?\]\]")
LEAD_LABEL = re.compile(r"^\(([^()\s]{1,6})\)\s*")
NAME = re.compile(r"^<שם>\s*(.+?)\s*$", re.M)
KNESSET = re.compile(r"<מאגר\s+(\d+)")
# a section number: digits, optional Hebrew letters, optional digits ("5", "5א", "34כד", "9ד1")
SEC_LABEL = r"\d+[א-ת]{0,3}\d{0,2}"
# a number may carry a note mark inside it: "((7))ג1.", "8((א))."
NOTED_HEAD = re.compile(r"^((?:[^\s.()]|\(\([^()\s]*\)\))+)\s*\.\s*(.*)$")
NOTE_MARK = re.compile(r"\(\(([^()\s]*)\)\)")
SCHEDULE = re.compile(r"^(ה?תוספת|ה?תוספות|טופס|נספח)(\s|$|:)")


def clean_title(t):
    t = re.sub(r"\(תיקון[^)]*\)", "", t)
    return re.sub(r"\s+", " ", t).strip()


def parse_section_head(rest):
    """`5א. title` -> ("5א", "title"). A head with no number gives ("", title).

    A note mark inside the number is dropped: `((7))ג1. title` -> ("7ג1", "title").
    """
    m = re.match(r"^(" + SEC_LABEL + r"|[א-ת]{1,3})\s*\.\s*(.*)$", rest)
    if m:
        return m.group(1), m.group(2).strip()
    m = NOTED_HEAD.match(rest)
    if m and "((" in m.group(1):
        label = NOTE_MARK.sub(r"\1", m.group(1))
        if re.fullmatch(SEC_LABEL + r"|[א-ת]{1,3}", label):
            return label, m.group(2).strip()
    m = re.match(r"^\.?\s*(.*)$", rest)
    return "", m.group(1).strip()


def parse_page(pageid, title, text, *, observe_revision=None, trace=False):
    """Preserve raw section spans only for the opt-in, revision-bound audit."""
    original = text
    # The CSV source_line must refer to the original Wikisource revision.
    text = COMMENT.sub(lambda m: "\n" * m[0].count("\n"), text)
    name_m = NAME.search(text)
    name = clean_title(name_m.group(1)) if name_m else title.split(":", 1)[1]
    kn = KNESSET.search(text)
    inst = {
        "pageid": pageid,
        "page": title,
        "title": name,
        "knesset_id": int(kn.group(1)) if kn else None,
        "former": [clean_title(x) for x in re.findall(r"^<שם קודם[^>]*>\s*(.+?)\s*$", text, re.M)],
        "headings": [],
        "sections": [],
        "links": [],
    }
    ctx = "body"
    sched_n = 0
    sched_level = None
    cur = None          # current section dict
    stack = []          # current subdivision path, one label per depth
    site = "front"
    heading_path = []   # [(level, text)]

    ordinals = {}
    for lineno, raw in enumerate(text.split("\n"), 1):
        line = raw.rstrip()
        if not line:
            continue
        hm = HEADING.match(line)
        sm = SECTION.match(line) if not hm else None
        if hm:
            level = len(hm.group(1))
            htext = clean_title(LINK.sub(lambda m: m.group(2) or m.group(1), hm.group(2)))
            heading_path = [h for h in heading_path if h[0] < level] + [(level, htext)]
            inst["headings"].append({"level": level, "text": htext, "line": lineno})
            previous_ctx = ctx
            if SCHEDULE.match(htext):
                if sched_level is None or level <= sched_level:
                    sched_n += 1
                    sched_level = level
                    ctx = f"sch{sched_n}"
                    inst["headings"][-1]["schedule_ctx"] = ctx
            elif sched_level is not None and level <= sched_level:
                ctx = "body"
                sched_level = None
            if ctx != previous_ctx:
                # A heading and its preamble no longer belong to the preceding section.
                site = f"{ctx}:"
            cur = None
            stack = []
            body = hm.group(2)
        elif sm:
            label, stitle = parse_section_head(sm.group(1))
            cur = {"ctx": ctx, "label": label, "title": clean_title(LINK.sub(lambda m: m.group(2) or m.group(1), stitle)),
                   "subs": [], "line": lineno,
                   "path": [h[1] for h in heading_path]}
            inst["sections"].append(cur)
            site = f"{ctx}:{label}"
            if trace:
                ordinals[site] = ordinals.get(site, 0) + 1
            stack = []
            body = stitle
        else:
            body = line
            sub = SUBLINE.match(line)
            if sub and cur is not None:
                depth = len(sub.group(1))
                rest = sub.group(3)
                stack = stack[:depth - 1]
                # a line may open several levels at once: ": (א) (1) text"
                opened = False
                while True:
                    lm = LEAD_LABEL.match(rest)
                    if not lm:
                        break
                    stack.append("(" + lm.group(1) + ")")
                    cur["subs"].append("/".join(stack))
                    rest = rest[lm.end():]
                    opened = True
                if not opened:
                    # unnumbered continuation line: keep the path of its parent
                    pass
        prev_end = None
        for ordinal, m in enumerate(LINK.finditer(body), 1):
            inst["links"].append({
                "site": site,
                "target": m.group(1) if m.group(2) is not None else None,
                "text": m.group(2) if m.group(2) is not None else m.group(1),
                # text between the previous reference on this line and this one
                "gap": body[prev_end:m.start()] if prev_end is not None else None,
                "after": body[m.end():m.end() + 160],
                "line": lineno,
            })
            if trace:
                # Exclude adjacent destinations from the flanks used to align edits.
                inst["links"][-1].update(
                    ordinal=ordinal, heading_path=[h[1] for h in heading_path],
                    section_occurrence=ordinals.get(site) if cur else None,
                    before=LINK.sub("[]", body[:m.start()])[-80:],
                    following=LINK.sub("[]", body[m.end():])[:80])
            prev_end = m.end()
    if observe_revision is not None:
        from section_versions import observe
        inst["occurrences"] = observe(inst, original, observe_revision)
    return inst


def main():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    out = []
    for m in manifest:
        text = open(os.path.join(PAGES, f"{m['pageid']}.txt"), encoding="utf-8").read()
        if not text.strip():
            continue
        out.append(parse_page(m["pageid"], m["title"], text))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    ns = sum(len(i["sections"]) for i in out)
    nsub = sum(len(s["subs"]) for i in out for s in i["sections"])
    nl = sum(len(i["links"]) for i in out)
    print(f"instruments {len(out)}  sections {ns}  subdivisions {nsub}  links {nl}")


if __name__ == "__main__":
    main()
