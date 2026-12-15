"""Optional read-only Wikisource title probes for the registry gap report."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API = "https://he.wikisource.org/w/api.php"
UA = "lean-israel-law/1.0 (source comparison; +https://github.com/matanpaul/lean-israel-law)"
EXTRA = {
    "2001345": ["חוק הסחר הימי העותמאני", "חוק המסחר הימי העותומני"],
    "2222476": ["חוק תקציב נוסף לשנת הכספים 2024 (מס' 2)", "חוק התקציב לשנת הכספים 2024"],
    "2245145": ["חוק התקציב לשנת הכספים 2026"],
}


def query(**params):
    url = API + "?" + urlencode(dict(action="query", format="json", formatversion=2, **params))
    with urlopen(Request(url, headers={"User-Agent": UA}), timeout=60) as response:
        result = json.load(response)
    if "error" in result or "continue" in result:
        raise ValueError(f"incomplete Wikisource response for {url}")
    time.sleep(1)
    return result["query"]


def titles(row):
    name = row["name"]
    names = dict.fromkeys([name, name.split(",")[0], *EXTRA.get(row["knesset_id"], [])])
    return [prefix + name for name in names for prefix in ("", "מקור:")]


def inspect(rows, local):
    requested = {row["knesset_id"]: titles(row) for row in rows}
    names = [t for group in requested.values() for t in group]
    pages, targets, marked = {}, {}, {}
    for start in range(0, len(names), 10):
        data = query(titles="|".join(names[start:start + 10]), redirects=1,
                     prop="revisions", rvprop="ids|timestamp")
        for kind in ("normalized", "redirects"):
            targets.update((x["from"], x["to"]) for x in data.get(kind, []))
        for page in data["pages"]:
            pages[page["title"]] = page

    sources = [p for p in pages.values() if p["ns"] == 116 and not p.get("missing")]
    current = [p["revisions"][0] for p in sources]
    parents = {r["revid"]: r["parentid"] for r in current if r["parentid"]}
    ids = sorted({r["revid"] for r in current} | set(parents.values()))
    for start in range(0, len(ids), 5):
        revisions = ids[start:start + 5]
        data = query(revids="|".join(map(str, revisions)), prop="revisions",
                     rvprop="ids|content", rvslots="main")
        for page in data["pages"]:
            for rev in page["revisions"]:
                content = re.sub(r"<!--.*?-->", "", rev["slots"]["main"]["content"], flags=re.S)
                match = re.search(r"<מאגר\s+(\d+)", content)
                marked[rev["revid"]] = int(match[1]) if match else None

    def describe(title, registry_id):
        dest, via = title, []
        while dest in targets and dest not in via:
            via.append(dest)
            dest = targets[dest]
        page = pages.get(dest)
        if not page:
            return {"query": title, "result": "unresolved", "via": via}
        if page.get("missing"):
            return {"query": title, "result": "missing", "via": via}
        rev = page["revisions"][0]
        item = dict(query=title, via=via, result=dest, pageid=page["pageid"],
                    revision=rev["revid"], timestamp=rev["timestamp"],
                    url="https://he.wikisource.org/w/index.php?oldid=" + str(rev["revid"]))
        if page["ns"] == 116:
            item["source_id"] = marked[rev["revid"]]
            item["matches_id"] = item["source_id"] == int(registry_id)
            if rev["revid"] in parents:
                item["parent_revision"] = parents[rev["revid"]]
                item["parent_source_id"] = marked.get(item["parent_revision"])
                item["parent_checked"] = item["parent_revision"] in marked
            item["local_title_ids"] = [x[2] for x in local if x[0] == dest.removeprefix("מקור:")]
        return item

    return {key: [describe(title, key) for title in group] for key, group in requested.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    with (args.root / "results/registry-in-force-without-text.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    local = json.loads((args.root / "docs/data/laws.json").read_text(encoding="utf-8"))
    print(json.dumps(dict(probes=inspect(rows, local), retrieved_utc=datetime.now(timezone.utc).isoformat()),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
