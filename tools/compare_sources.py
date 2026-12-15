"""Compare a verified OpenLawIL snapshot to the pinned public catalog offline."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import tempfile
from urllib.parse import unquote, urlsplit

from openlaw_source import digest, replay
from refs import norm, split_year
from search_index import signature

ROOT = Path(__file__).resolve().parents[1]
STATES = ("matched", "ambiguous", "conflicting", "candidate", "wikisource_only", "openlaw_only", "unreadable")


def keys(names):
    # Keep both full and undated keys as search evidence only.
    return sorted({k for text in names if text for k in (norm(text), split_year(norm(text))[0]) if k})


def provider_names(record):
    url = record["wikisource_url"]
    wiki = unquote(urlsplit(url).path.removeprefix("/wiki/")) if url else None
    return [record["title"], wiki, record["filename"][:-4], *record["aliases"]]


def compare(public, records, gaps):
    by_id, by_name = defaultdict(list), defaultdict(set)
    for i, item in enumerate(public):
        if item["registry_id"]:
            by_id[item["registry_id"]].append(i)
        for key in keys([item["page"], item["title"]]):
            by_name[key].add(i)
    provider_ids = defaultdict(list)
    provider_names_index = defaultdict(set)
    for i, item in enumerate(records):
        if item["registry_id"]:
            provider_ids[item["registry_id"]].append(i)
        for key in keys(provider_names(item)):
            provider_names_index[key].add(i)
    rows, touched = [], set()
    for item in records:
        kid = item["registry_id"]
        names = keys(provider_names(item))
        title_hits = {i for name in names for i in by_name.get(name, ())}
        exact = set(by_id.get(kid, ()))
        if not item["readable"]:
            state = "unreadable"
        elif len(exact) > 1 or (kid and len(provider_ids[kid]) > 1):
            state = "ambiguous"
        elif exact:
            state = "conflicting" if title_hits and not exact.intersection(title_hits) else "matched"
        elif kid and any(public[i]["registry_id"] and public[i]["registry_id"] != kid for i in title_hits):
            state = "conflicting"
        elif len(title_hits) > 1:
            state = "ambiguous"
        else:
            state = "candidate" if title_hits else "openlaw_only"
        touched.update(exact | title_hits)
        rows.append(dict(status=state, openlaw=item, normalized_keys=names,
                         registry_hits=sorted(exact), name_hits=sorted(title_hits)))
    # Keep every public page including subpages with shared IDs in the catalog.
    for i in sorted(set(range(len(public))) - touched):
        rows.append(dict(status="wikisource_only", public_index=i))
    coverage = []
    for gap in gaps:
        kid = int(gap["knesset_id"])
        names = keys([gap["name"]])
        local = sorted({i for k in names for i in by_name.get(k, ())})
        candidates = sorted({i for k in names for i in provider_names_index.get(k, ())})
        coverage.append(dict(registry_id=kid, name=gap["name"], recorded_status=gap["status"],
                             registry_as_of=None, live_page_exists=None,
                             public_id_matches=by_id.get(kid, []), ingested_name_candidates=local,
                             openlaw_id_matches=provider_ids.get(kid, []),
                             openlaw_name_candidates=candidates,
                             readable_candidate_files=[records[i]["filename"] for i in candidates
                                                       if records[i]["readable"]]))
    totals = Counter(r["status"] for r in rows)
    return dict(schema_version=1, decision="audit_only", public_catalog=public, rows=rows,
                units="One row per OpenLawIL record plus public pages with no candidate",
                counts={key: totals[key] for key in STATES}, registry_gaps=coverage)


def report(snapshot):
    manifest = replay(snapshot)
    data = ROOT / "docs/data"
    catalog = data / "laws.json"
    search = data / "search/manifest.json"
    csv_path = ROOT / "results/registry-in-force-without-text.csv"
    rows = json.loads(catalog.read_text(encoding="utf-8"))
    index = json.loads(search.read_text(encoding="utf-8"))
    if index["catalog"] != signature(rows) or len(rows) != len(index["revisions"]):
        raise ValueError("revision manifest does not match the public catalog")
    public = [dict(page=row[0], title=row[1], registry_id=row[2] or None, revision=rev)
              for row, rev in zip(rows, index["revisions"])]
    with csv_path.open(encoding="utf-8", newline="") as f:
        result = compare(public, manifest["records"], csv.DictReader(f))
    result["provenance"] = dict(snapshot_id=manifest["snapshot_id"], files=manifest["files"],
                                adapter_version=manifest["adapter_version"],
                                sha256={p.name: digest(p.read_bytes()) for p in (search, catalog, csv_path)},
                                openlaw_manifest_sha256=digest((snapshot / "manifest.json").read_bytes()),
                                registry_sha256=None, raw_wikisource_manifest_sha256=None)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "build/openlaw-comparison.json")
    args = parser.parse_args()
    result = report(args.snapshot)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
        path = Path(folder) / "report"
        path.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        path.replace(args.output)
    print(result["counts"], len(result["registry_gaps"]), "registry rows")


if __name__ == "__main__":
    main()
