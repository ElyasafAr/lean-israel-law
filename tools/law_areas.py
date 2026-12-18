"""Tag each catalog text with areas of law.

Knesset tags are direct. Other assignments are search suggestions. Keep
how each was inferred, including ties and title-only matches. Use
--refresh-clauses with matching Wikisource pages to resolve competing references.

python3 tools/fetch.py --knesset && python3 tools/law_areas.py --refresh
updates the committed tag snapshot. make-site.py builds docs/data/areas.json.
"""
import argparse
import datetime
import json
import re
from pathlib import Path

from parse import COMMENT, LINK

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tools/law_areas.json"
CLAUSES = ROOT / "tools/law_area_clauses.json"
SOURCE = "https://knesset.gov.il/Odata/ParliamentInfo.svc/KNS_IsraelLawClassificiation"
# These Knesset tags describe the kind of statute. A regulation made under
# a Basic Law or an omnibus budget law does not share its kind.
NOT_INHERITED = {"חוק-יסוד", "חוקי הסדרים"}
# Preambles cite these for transferred powers, not for their subject.
GENERAL = {"חוק-יסוד: הממשלה", "חוק המעבר", "פקודת סדרי השלטון והמשפט",
           "חוק סדרי השלטון והמשפט", "פקודת הפרשנות", "חוק הפרשנות",
           "פקודת פקידי הממשלה (שינוי תארים)", "חוק-יסוד: משק המדינה"}

STRING = r'"(?:[^"\\]|\\.)*"'
DEFINITION = re.compile(r"def i([0-9]+) : Instr := .*externalRefs := \[(.*)\] }")
FRONT = re.compile(rf'\("front(?::[^"]*)?", ({STRING}), ([0-9]+)\)')
PRIMARY = re.compile(r"(?:חוק-יסוד:|חוק|פקודת) ")
YEAR = re.compile(r",? (?:ה?תש[א-ת]*[-–][0-9]{4}|[0-9]{4})$")


def plain(title):
    title = title.split("=")[0]
    title = re.sub(r"""["'׳״“”\u0591-\u05bd\u05bf-\u05c7]""", "", title)
    return YEAR.sub("", " ".join(title.replace("–", "-").split()))


def preambles(root=ROOT):
    """List the titles that each text cites before its first section."""
    found = {}
    for path in sorted((root / "Gen").glob("shard-*.lean")):
        for line in path.read_text(encoding="utf-8").split("\n"):
            if line.startswith("def i"):
                page, refs = DEFINITION.fullmatch(line).groups()
                found[int(page)] = [(json.loads(m[1]), int(m[2])) for m in FRONT.finditer(refs)]
    # make-site.py and search_index.py order the catalog by page ID too.
    return dict(sorted(found.items()))


def spelling(title):
    """Compare titles without the letters that full and defective spelling vary."""
    return re.sub(r"(?<=[א-ת])[וי]+(?=[א-ת])", "", plain(title))


def subject(name):
    """Words before the first parenthesis, without the definite article."""
    return {word.removeprefix("ה") for word in re.findall("[א-ת]{3,}", name.partition("(")[0])}


def clause_match(text, candidates):
    """Pick a single visible law name in a grant, ignoring notes and approvals."""
    # A rendered link can name an older statute even if the link points at
    # its replacement. Only compare displayed names of decoded candidates.
    def key(name):
        name = re.sub(r"\[נוסח [^\]]+\]", "", plain(name))
        return " ".join(re.sub("[-־]", " ", name).split())

    opening = re.split(r"^(?:----|@|=)", COMMENT.sub("", text), maxsplit=1, flags=re.M)[0]
    grant = re.search(r"^<מבוא>\s*(?:בתוקף|מכוח|מכח)\s+(?:ה?סמכו|הוראו).*", opening, re.M | re.S)
    if not grant:
        return None
    clause = re.sub(r"\(\(.*?\)\)", "", grant[0], flags=re.S)
    clause = re.split(r"\sו?ב(?:אישור|התייעצות|הסכמת|המלצת|היוועצות)", clause)[0]
    # Count visible statutes *before* matching catalog titles. A second law
    # with an unfamiliar spelling must not turn a joint grant into a sole one.
    names = set()
    for link in LINK.finditer(clause):
        match = re.search(r"(?:^| )ו?[בלמ]?((?:חוק|פקודת) .+)$", key(link[2] or link[1]))
        if match:
            names.add(match[1])
    if len(names) != 1:
        return None
    matched = [i for i, title in candidates.items() if key(title) in names]
    return matched[0] if len(matched) == 1 else None


def refresh_clauses(laws, front, revisions, source):
    """Keep matches for competing references, tied to the citing revision."""
    pages = {p["pageid"]: p for p in json.loads((source / "manifest.json").read_text(encoding="utf-8"))}
    ids = list(front)
    selected = {}
    for i, (page, revision) in enumerate(zip(ids, revisions, strict=True)):
        if pages[page]["revid"] != revision or pages[page]["title"] != "מקור:" + laws[i][0]:
            raise ValueError(f"Source page {page} differs from the catalog")
        if laws[i][2] or PRIMARY.match(laws[i][0]):
            continue
        candidates = {t: laws[t][0] for _, t in front[page] if t < len(laws) and t != i
                      and (laws[t][2] or PRIMARY.match(laws[t][0])) and plain(laws[t][0]) not in GENERAL}
        if len(candidates) < 2:
            continue
        text = (source / "pages" / f"{page}.txt").read_text(encoding="utf-8")
        chosen = clause_match(text, candidates)
        if chosen is not None:
            selected[str(page)] = [revision, ids[chosen]]
    return selected


def area_sources(laws, cited, preferred):
    """Return the catalog position and basis of each inferred assignment."""
    position = {}
    for i, row in enumerate(laws):
        if PRIMARY.match(row[0]):
            position.setdefault(spelling(row[0]), []).append(i)
    names = [spelling(row[0]).partition(" ")[2] for row in laws]
    found, through = {}, {}
    for i, row in enumerate(laws):
        if row[2] or PRIMARY.match(row[0]):
            continue
        sources = []
        for title, target in cited[i]:
            if target >= len(laws):  # A citation with an old year has no target.
                options = position.get(spelling(title), [])
                target = options[0] if len(options) == 1 else i
            if target != i:
                sources.append(target)
        statutes = [t for t in sources if laws[t][2] or PRIMARY.match(laws[t][0])]
        if i in preferred:
            if preferred[i] not in statutes:
                raise ValueError("Area clause no longer matches the decoded references")
            found[i] = preferred[i], "authority_clause"
            continue
        # Prefer the cited law that the title names, then the one that shares
        # the most words with it. The first citation breaks a tie.
        named = [t for t in statutes if names[t] and names[t] in names[i]]
        specific = [t for t in statutes if plain(laws[t][0]) not in GENERAL]
        if named or specific:
            target = max(named, key=lambda t: len(names[t])) if named else max(
                specific, key=lambda t: len(subject(names[i]) & subject(names[t])))
            direct = {t for _, t in cited[i]}
            method = "preamble" if target in direct else "name"
            if len(set(statutes)) > 1:
                method = "ambiguous"
            found[i] = target, method
            continue
        # Without a cited law, accept only an exact title before a parenthesis.
        for cut in [len(names[i])] + [m.start() for m in re.finditer(r" \(", names[i])][::-1]:
            options = [t for p in ("חק ", "חוק ", "פקדת ") for t in position.get(p + names[i][:cut], [])]
            if len(options) == 1:
                found[i] = options[0], "title"
                break
        else:
            through.update({i: t for t in reversed(sources) if t not in statutes})
    # A reference to another regulation is indirect evidence only.
    for i, regulation in through.items():
        if regulation in found:
            found[i] = found[regulation][0], "indirect"
    return found


def build(laws, root=ROOT, *, revisions=None):
    snapshot = json.loads((root / "tools/law_areas.json").read_text(encoding="utf-8"))
    cited = preambles(root)
    if len(cited) != len(laws):
        raise ValueError("The Lean data and the catalog differ")
    if revisions is None:
        revisions = json.loads((root / "docs/data/search/manifest.json").read_text(encoding="utf-8"))["revisions"]
    if len(revisions) != len(laws):
        raise ValueError("Area revision count and catalog differ")
    positions = {page: i for i, page in enumerate(cited)}
    preferred = {}
    clauses = json.loads((root / "tools/law_area_clauses.json").read_text(encoding="utf-8"))
    for page, (revision, target) in clauses.items():
        i = positions.get(int(page))
        if i is None or revisions[i] != revision or target not in positions:
            raise ValueError("Stale area evidence. Run tools/law_areas.py --refresh-clauses")
        preferred[i] = positions[target]
    keys = list(snapshot["areas"])
    order = {int(key): n for n, key in enumerate(keys)}
    kept = {order[int(k)] for k, names in snapshot["areas"].items() if names[0] not in NOT_INHERITED}
    tags = [[order[a] for a in snapshot["laws"].get(str(row[2]), [])] for row in laws]
    via, method = {}, {}
    for i, (law, reason) in area_sources(laws, list(cited.values()), preferred).items():
        areas = [a for a in tags[law] if a in kept]
        if areas and not tags[i]:
            tags[i] = areas
            via[i], method[i] = law, reason
    return {"source": SOURCE, "retrieved": snapshot["retrieved"],
            "areas": [snapshot["areas"][key] for key in keys], "laws": tags, "via": via, "method": method}


def refresh(laws, rows, previous):
    """Keep reviewed English names. Stop if the Knesset adds an area."""
    wanted = {row[2] for row in laws if row[2]}
    tags, names = {}, {}
    for row in rows:
        names[row["ClassificiationID"]] = " ".join(row["ClassificiationDesc"].split())
        if row["IsraelLawID"] in wanted:
            tags.setdefault(row["IsraelLawID"], set()).add(row["ClassificiationID"])
    english = {int(key): pair[1] for key, pair in previous["areas"].items()}
    if missing := {key: name for key, name in names.items() if key not in english}:
        raise ValueError(f"Add English names to {SNAPSHOT.name}: {missing}")
    return {"retrieved": datetime.date.today().isoformat(),
            "areas": {str(k): [names[k], english[k]] for k in sorted(names, key=names.get)},
            "laws": {str(k): sorted(v) for k, v in sorted(tags.items())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Read source/knesset into the committed snapshot")
    parser.add_argument("--refresh-clauses", action="store_true", help="Read the matching Wikisource snapshot")
    args = parser.parse_args()
    laws = json.loads((ROOT / "docs/data/laws.json").read_text(encoding="utf-8"))
    if args.refresh:
        rows = json.loads((ROOT / "source/knesset/KNS_IsraelLawClassificiation.json").read_text(encoding="utf-8"))
        data = refresh(laws, rows, json.loads(SNAPSHOT.read_text(encoding="utf-8")))
        text = json.dumps(data, ensure_ascii=False, indent=0, separators=(",", ":"))
        # One law or area per line keeps later diffs readable.
        text = re.sub(r"\[[^\[\]]*\]", lambda m: m[0].replace("\n", ""), text)
        SNAPSHOT.write_text(text + "\n", encoding="utf-8", newline="\n")
    if args.refresh_clauses:
        revisions = json.loads((ROOT / "docs/data/search/manifest.json").read_text(encoding="utf-8"))["revisions"]
        clauses = refresh_clauses(laws, preambles(), revisions, ROOT / "source/wikisource")
        text = json.dumps(clauses, indent=0)
        CLAUSES.write_text(re.sub(r"\[\n(\d+),\n(\d+)\n\]", r"[\1, \2]", text) + "\n", encoding="utf-8")
    data = build(laws)
    print(f"{sum(map(bool, data['laws'])):,} of {len(laws):,} texts have an area, {len(data['via']):,} inferred from another text")


if __name__ == "__main__":
    main()
