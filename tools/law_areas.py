"""Tag each catalog text with areas of law.

Laws use the subject tags of the Knesset legislation database. Regulations
have no Knesset entry, so they take the areas of the law they cite as their
source of authority. That citation comes from the generated Lean data.

python3 tools/fetch.py --knesset && python3 tools/law_areas.py --refresh
updates the committed tag snapshot. make-site.py builds docs/data/areas.json.
"""
import argparse
import datetime
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tools/law_areas.json"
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
    return [found[page] for page in sorted(found)]


def spelling(title):
    """Compare titles without the letters that full and defective spelling vary."""
    return re.sub(r"(?<=[א-ת])[וי]+(?=[א-ת])", "", plain(title))


def subject(name):
    """Words before the first parenthesis, without the definite article."""
    return {word.removeprefix("ה") for word in re.findall("[א-ת]{3,}", name.partition("(")[0])}


def enabling_laws(laws, cited):
    """Map the catalog position of each secondary text to its enabling law."""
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
        # Prefer the cited law that the title names, then the one that shares
        # the most words with it. The first citation breaks a tie.
        named = [t for t in statutes if names[t] and names[t] in names[i]]
        specific = [t for t in statutes if plain(laws[t][0]) not in GENERAL]
        if named or specific:
            found[i] = max(named, key=lambda t: len(names[t])) if named else max(
                specific, key=lambda t: len(subject(names[i]) & subject(names[t])))
            continue
        # Without a cited law, accept only an exact title before a parenthesis.
        for cut in [len(names[i])] + [m.start() for m in re.finditer(r" \(", names[i])][::-1]:
            options = [t for p in ("חק ", "חוק ", "פקדת ") for t in position.get(p + names[i][:cut], [])]
            if len(options) == 1:
                found[i] = options[0]
                break
        else:
            through.update({i: t for t in reversed(sources) if t not in statutes})
    # Rules made under a regulation share its enabling law.
    for i, regulation in through.items():
        if regulation in found:
            found[i] = found[regulation]
    return found


def build(laws, root=ROOT):
    snapshot = json.loads((root / "tools/law_areas.json").read_text(encoding="utf-8"))
    cited = preambles(root)
    if len(cited) != len(laws):
        raise ValueError("The Lean data and the catalog differ")
    keys = list(snapshot["areas"])
    order = {int(key): n for n, key in enumerate(keys)}
    kept = {order[int(k)] for k, names in snapshot["areas"].items() if names[0] not in NOT_INHERITED}
    tags = [[order[a] for a in snapshot["laws"].get(str(row[2]), [])] for row in laws]
    via = {}
    for i, law in enabling_laws(laws, cited).items():
        areas = [a for a in tags[law] if a in kept]
        if areas and not tags[i]:
            tags[i] = areas
            via[i] = law
    return {"source": SOURCE, "retrieved": snapshot["retrieved"],
            "areas": [snapshot["areas"][key] for key in keys], "laws": tags, "via": via}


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
    args = parser.parse_args()
    laws = json.loads((ROOT / "docs/data/laws.json").read_text(encoding="utf-8"))
    if args.refresh:
        rows = json.loads((ROOT / "source/knesset/KNS_IsraelLawClassificiation.json").read_text(encoding="utf-8"))
        data = refresh(laws, rows, json.loads(SNAPSHOT.read_text(encoding="utf-8")))
        text = json.dumps(data, ensure_ascii=False, indent=0, separators=(",", ":"))
        # One law or area per line keeps later diffs readable.
        text = re.sub(r"\[[^\[\]]*\]", lambda m: m[0].replace("\n", ""), text)
        SNAPSHOT.write_text(text + "\n", encoding="utf-8", newline="\n")
    data = build(laws)
    print(f"{sum(map(bool, data['laws'])):,} of {len(laws):,} texts have an area, {len(data['via']):,} through an enabling law")


if __name__ == "__main__":
    main()
