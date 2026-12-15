#!/usr/bin/env python3
"""Read-only observation of section occurrences in pinned Wikisource markup."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import tempfile

from parse import COMMENT, LINK, parse_page

# Restrict the grammar to an editorial marker at the start of a content line.
# A citation, a title, an HTML comment or a phrase in prose cannot set a date.
NOTE = re.compile(r"^(?P<depth>:+)\s*(?P<labels>(?:\([^()\s]{1,6}\)\s*)*)"
                  r"(?P<marker>\(\(\((?P<text>.*?)\)[.:]?\)\))(?P<tail>.*)$")
NUMBERING = re.compile(r"(?:מספור|ספרור) שגוי במקור(?:[;,:.].*)?")
DAY = r"(\d{1,2}\.\d{1,2}\.\d{4})"
START = re.compile(r"(?:נוסח עתידי[,:]? )?החל מיום " + DAY)
END = re.compile(r"עד יום " + DAY)
INTERVAL = re.compile(r"הוראת שעה מיום " + DAY + r" ו?עד יום " + DAY)


def calendar_day(value):
    day, month, year = map(int, value.split("."))
    return date(year, month, day).isoformat()


def interpret(text):
    """Return only directly stated calendar bounds, without filling gaps."""
    text = " ".join(text.split())
    if NUMBERING.fullmatch(text):
        return {"kind": "documented_numbering"}
    if not text.startswith(("נוסח עתידי", "החל מ", "עד יום ", "הוראת שעה")):
        return None
    kind = "temporary_version" if text.startswith("הוראת שעה") else (
        "end_date" if text.startswith("עד יום ") else "future_version")
    bounds = {"kind": kind, "status": "unresolved"}
    try:
        if match := INTERVAL.fullmatch(text):
            start, end = map(calendar_day, match.groups())
            if start <= end:
                bounds.update(start=start, end=end, status="explicit")
        elif match := START.fullmatch(text):
            bounds.update(start=calendar_day(match[1]), status="explicit")
        elif match := END.fullmatch(text):
            bounds.update(end=calendar_day(match[1]), status="explicit")
    except ValueError:
        pass  # An impossible date remains visible for review.
    return bounds


def annotations(lines, visible, offsets, begin, end):
    """Retain the evidence even when it governs less than a section."""
    leading = True
    for i in range(begin + 1, end):
        if not visible[i].strip():
            continue
        match = NOTE.match(visible[i])
        if not match:
            leading = False
            continue
        start, stop = match.span("marker")
        raw = lines[i][start:stop]
        note = interpret(match["text"]) if match["marker"] == raw else None
        if not note:
            leading = False
            continue
        labels = re.findall(r"\([^()]+\)", match["labels"])
        if labels:
            scope = "subdivision"
        elif leading and match["depth"] == ":" and not match["tail"].strip():
            scope = "section"
        else:
            scope = "passage"
        yield dict(note, scope=scope, labels=labels, raw=raw, line=i + 1,
                   offset_start=offsets[i] + start, offset_stop=offsets[i] + stop)
        if scope != "section":
            leading = False


def observe(inst, text, revid):
    """Enrich a parse_page result separately. Offsets count Unicode code points."""
    if type(revid) != int or revid <= 0:
        raise ValueError("Missing revision identifier")
    lines = text.split("\n")
    # Mask comments across the entire page, including those spanning newlines.
    visible = COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text).split("\n")
    offsets = [0] + [m.end() for m in re.finditer("\n", text)]
    if lines[-1]:
        offsets.append(len(text))
    boundaries = sorted([s["line"] - 1 for s in inst["sections"] + inst["headings"]]
                        + [len(offsets) - 1])
    stops = dict(zip(boundaries, boundaries[1:]))
    names = {h["schedule_ctx"]: h["text"] for h in inst["headings"] if "schedule_ctx" in h}
    ordinals = Counter()
    rows = []
    numbered = 0
    for section in inst["sections"]:
        begin = section["line"] - 1
        end = stops[begin]
        key = section["ctx"], section["label"]
        ordinals[key] += 1
        notes = list(annotations(lines, visible, offsets, begin, end))
        scoped = [n for n in notes if n["scope"] == "section"]
        time = [n for n in scoped if "status" in n]
        validity = {"status": "unknown", "start": None, "end": None}
        if len(time) == 1:
            validity.update({k: time[0][k] for k in validity if k in time[0]})
        elif time:
            validity["status"] = "unresolved"
        raw = text[offsets[begin]:offsets[end]]
        cleaned = COMMENT.sub(lambda m: "\n" * m[0].count("\n"), raw)
        cleaned = LINK.sub(lambda m: m[2] if m[2] is not None else m[1], cleaned)
        rows.append(dict(section, ordinal=ordinals[key], end_line=end, raw=raw, cleaned=cleaned,
                         offset_start=offsets[begin], offset_stop=offsets[end], schedule=names.get(key[0]),
                         occurrence_id=f"{inst['pageid']}:{revid}:{section['line']}",
                         witness_index=numbered if key[1] else None, evidence=notes,
                         explanation=sorted({n["kind"] for n in scoped}) or ["unknown"],
                         validity=validity))
        if key[1]:
            numbered += 1
    return rows


def groups(occurrences):
    """One legacy group per repeated number with every heading path retained."""
    index = defaultdict(list)
    for row in occurrences:
        if row["label"]:
            index[row["ctx"], row["label"]].append(row)
    result = []
    for (ctx, label), rows in index.items():
        if len(rows) < 2:
            continue
        paths = defaultdict(list)
        for row in rows:
            paths[tuple(row["path"])].append(row["occurrence_id"])
        result.append({
            "ctx": ctx, "label": label, "schedule": rows[0]["schedule"],
            "paths": [{"path": list(path), "occurrences": ids,
                       "same_heading_repeat": len(ids) > 1} for path, ids in paths.items()],
            "possible_restart": len(paths) > 1,
            "documented_numbering": [r["occurrence_id"] for r in rows
                                     if "documented_numbering" in r["explanation"]],
        })
    return result


def lookup(occurrences, ctx, label, *, as_of=None, path=None, subdivision=None):
    """Select a structural witness only if the scoped bounds discriminate uniquely."""
    if as_of is not None:
        as_of = date.fromisoformat(as_of).isoformat()
    if subdivision is not None and not re.fullmatch(r"\([^()]+\)(?:/?\([^()]+\))*", subdivision):
        raise ValueError("Expected a full subdivision path such as (א)/(1)")
    rows = [r for r in occurrences if label and r["ctx"] == ctx and r["label"] == label
            and (path is None or list(path) == r["path"])]
    answer = dict(status="pending", candidates=[r["occurrence_id"] for r in rows],
                  witness=None, witness_index=None, subdivision_matched=None)
    if not rows:
        return dict(answer, status="absent")
    if not as_of or any(r["validity"]["status"] != "explicit" for r in rows):
        return answer
    eligible = []
    for row in rows:
        bounds = row["validity"]
        if ((not bounds["start"] or bounds["start"] <= as_of)
                and (not bounds["end"] or bounds["end"] >= as_of)):
            eligible.append(row)
    if not eligible:
        return dict(answer, status="outside_bounds")
    if len(eligible) != 1:
        return answer
    witness = eligible[0]
    answer.update(status="selected", witness=witness["occurrence_id"], witness_index=witness["witness_index"])
    if subdivision:
        # Passage dates and sub-item conditions need finer attribution before
        # they can support a positive match. Never import another row's labels.
        present = subdivision.replace(")(", ")/(") in witness["subs"]
        uncertain = any(n["scope"] != "section" and "status" in n for n in witness["evidence"])
        answer["subdivision_matched"] = None if present and uncertain else present
    return answer


def pages(source, sample):
    if sample:
        for page in json.loads(sample.read_bytes())["query"]["pages"]:
            revision, = page["revisions"]
            yield (page["pageid"], page["title"], revision["revid"], revision["timestamp"],
                   revision["slots"]["main"]["content"])
    else:
        for page in json.loads((source / "manifest.json").read_bytes()):
            pageid = page["pageid"]
            if type(pageid) != int or pageid <= 0:
                raise ValueError("Invalid page ID")
            text = (source / "pages" / f"{pageid}.txt").read_bytes().decode("utf-8")
            yield pageid, page["title"], page["revid"], page["timestamp"], text


def publication(root):
    """Bind each catalog title to its pinned revision and full duplicate export."""
    from search_index import signature
    data = root / "docs/data"
    laws = json.loads((data / "laws.json").read_bytes())
    search = json.loads((data / "search/manifest.json").read_bytes())
    if signature(laws) != search["catalog"] or len(laws) != len(search["revisions"]):
        raise ValueError("Catalog and revision manifest disagree")
    index = {law[0]: (rev, {}) for law, rev in zip(laws, search["revisions"])}
    if len(index) != len(laws):
        raise ValueError("Cannot disambiguate repeated catalog titles")
    with (root / "results/duplicates.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            counts = index[row["instrument"]][1]
            key = row["context"], row["section"]
            if key in counts:
                raise ValueError("Repeated duplicate export key")
            counts[key] = int(row["times"])
    return index


def write_report(output, *, source=None, sample=None, as_of=None, check_root=None):
    from checks import occurrence_checks
    seen, reported = set(), set()
    baseline = publication(check_root) if check_root else None
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "report.jsonl"
        with staged.open("w", encoding="utf-8") as stream:
            for pageid, title, revid, timestamp, text in pages(source, sample):
                if (any(type(n) != int or n <= 0 for n in (pageid, revid)) or pageid in seen):
                    raise ValueError("Missing revision identifier or duplicate page")
                seen.add(pageid)
                key = title.partition(":")[2]
                # parse.py omits empty source pages. An empty file must never
                # explain away a page that actually appears in the publication.
                if not text.strip():
                    if baseline is not None and key in baseline:
                        raise ValueError(f"Published source page is empty: {title}")
                    continue
                if key in reported:
                    raise ValueError(f"Duplicate source title: {title}")
                reported.add(key)
                inst = parse_page(pageid, title, text, observe_revision=revid)
                rows = inst["occurrences"]
                repeated = occurrence_checks(inst, as_of)
                if baseline is not None:
                    actual = {(g["ctx"], g["label"]): sum(len(p["occurrences"]) for p in g["paths"])
                              for g in repeated}
                    if baseline.get(key) != (revid, actual):
                        raise ValueError(f"Revision or repeated groups disagree with publication for {title}")
                metadata = dict(pageid=pageid, title=title, revid=revid, timestamp=timestamp,
                                registry_id=inst["knesset_id"], sha256=hashlib.sha256(text.encode()).hexdigest(),
                                url=f"https://he.wikisource.org/w/index.php?oldid={revid}")
                item = dict(schema_version=1, source=metadata, as_of=as_of, occurrences=rows, groups=repeated)
                print(json.dumps(item, ensure_ascii=False), file=stream)
        if not reported:
            raise ValueError("Empty sample or manifest")
        if baseline is not None and not sample and reported != baseline.keys():
            raise ValueError("Source manifest does not cover the full publication")
        staged.replace(output)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--source", type=Path, default=root / "source/wikisource")
    inputs.add_argument("--sample", type=Path, help="pinned formatversion=2 MediaWiki revisions response")
    parser.add_argument("--as-of", type=lambda day: date.fromisoformat(day).isoformat())
    parser.add_argument("--output", type=Path, default=root / "build/section-versions.jsonl")
    parser.add_argument("--check-publication", action="store_true",
                        help="check each supplied title against the published revision and duplicate inventory")
    options = parser.parse_args()
    write_report(options.output, source=options.source, sample=options.sample, as_of=options.as_of,
                 check_root=root if options.check_publication else None)
