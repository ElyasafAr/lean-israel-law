#!/usr/bin/env python3
"""Reconcile the published reports offline. Run with --check to compare editions.

Without --check, stdout is a JSON inventory suitable for saving in build/.
Only the checked-in search manifest pins page revisions. It cannot date the
registry or authenticate a separate source/ directory.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json

from proof_inputs import ROOT, fingerprint, record_matches, shards
from refs import parse_anchor
from search_index import validate

BASELINE = ROOT / "tools/fixtures/finding-baseline.json"
# CSV file -> (site key, unit of one exported row)
REPORTS = {
    "ambiguous-sections.csv": ("ambiguous", "ambiguous section lookup"),
    "cross-faults.csv": ("cross", "unmatched cross-instrument section lookup"),
    "duplicates.csv": ("duplicates", "repeated instrument/context/label group"),
    "external-faults.csv": ("external", "unresolved title lookup"),
    "internal-faults.csv": ("internal", "unmatched internal section lookup"),
    "internal-unchecked.csv": (None, "reference in an instrument without numbered sections"),
    "not-in-force-refs.csv": ("notinforce", "citing and cited instrument pair"),
    "registry-in-force-without-text.csv": ("coverage", "active registry ID without a catalog ID match"),
    "subdivision-faults.csv": ("subdivision", "unmatched subdivision lookup"),
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def agree(name, actual, expected):
    if actual != expected:
        raise ValueError(f"{name} disagrees with the published snapshot")


def ambiguity(rows, classifications):
    # The CSV does not contain a link ordinal. Never merge identical rows.
    locations = defaultdict(list)
    for law, site, label, text, line, *_ in rows:
        locations[law, site, line, text].append(label)
    ranges = []
    for (law, site, line, text), labels in locations.items():
        if len(set(labels)) > 1 and parse_anchor(text)[1] == labels:
            ranges.append(dict(instrument=law, site=site, line=int(line), text=text, labels=labels))
    return {
        "classified_links": classifications, "emitted_lookups": len(rows),
        "range_candidates": ranges,
        "extra_identical_rows_retained": len(rows) - len(set(map(tuple, rows))),
        "unexplained_difference_if_candidates_hold":
            len(rows) - classifications - sum(len(r["labels"]) - 1 for r in ranges),
        "limit": "Display text and location suggest expansions. Raw anchors and parent link IDs are absent.",
    }


def reconcile(tables, counts, published, laws):
    """Check projections separately so grouping cannot hide dropped citations."""
    kernel, exe = counts["kernel_proved"], counts["executable"]
    registry = counts["knesset_registry"]
    classes = counts["reference_classes"]
    agree("marked links", sum(n for k, n in classes.items() if not k.startswith("ext:")),
          counts["references_marked"])
    agree("internal rows without numbered sections", len(tables[None]),
          kernel["internal_refs_in_instruments_without_numbered_sections"])
    for key, expected in [
        ("internal", kernel["internal_faults"]), ("external", kernel["external_faults"]),
        ("ambiguous", exe["ambiguous_section_refs"]), ("cross", exe["cross_section_faults"]),
        ("subdivision", exe["subdivision_faults"]), ("notinforce", exe["pairs_citing_law_not_in_force"]),
        ("coverage", registry["in_force_without_text_here"]),
    ]:
        agree(key, len(tables[key]), expected)

    gaps = {int(row[0]) for row in tables["coverage"]}
    agree("distinct registry IDs", len(gaps), len(tables["coverage"]))
    agree("registry IDs wrongly marked as gaps", gaps.intersection(row[2] for row in laws), set())
    agree("active registry IDs", registry["in_force_with_text_here"] + len(gaps), registry["by_status"]["תקף"])
    statuses = Counter()
    for _, _, status, references in tables["notinforce"]:
        statuses[status] += int(references)
    agree("inactive target statuses", dict(statuses), exe["refs_to_laws_not_in_force_by_status"])
    agree("inactive citations", sum(statuses.values()), exe["refs_to_laws_not_in_force"])
    agree("citing statuses", sum(statuses.values()), sum(exe["refs_to_laws_not_in_force_by_source"].values()))

    duplicates = tables["duplicates"]
    same = [r for r in duplicates if r[1] == "body" and r[4] == "same heading"]
    schedules = sum(r[1] != "body" for r in duplicates)
    agree("same heading", len(same), exe["duplicate_sections_same_heading"])
    agree("schedules", schedules, exe["duplicate_sections_schedules"])
    agree("body restarts", len(duplicates) - schedules - len(same), exe["duplicate_sections_numbering_restarts"])
    external = tables["external"]
    agree("title reasons", dict(Counter(r[3] for r in external)), kernel["external_fault_classes"])
    groups = Counter((r[2], r[3]) for r in external)
    sources = defaultdict(set)
    for row in external:
        sources[row[2], row[3]].add(row[0])
    titles = [[*pair, n, len(sources[pair])] for pair, n in groups.most_common()]
    for key, rows in {**tables, "duplicates": same, "external": titles}.items():
        if key:
            agree(f"{key} site rows", published[key]["rows"], rows)
            agree(f"{key} site total", published[key]["total"], len(rows))

    agree("catalog", [len(laws), *(sum(row[i] for row in laws) for i in range(3, 7))],
          [counts["instruments"], counts["sections"],
           kernel["internal_refs_checked"] + kernel["external_refs_checked"],
           len(tables["internal"]) + len(tables[None]), len(external)])
    return ambiguity(tables["ambiguous"], classes["ambiguous"])


def inventory(root=ROOT):
    results, data = root / "results", root / "docs/data"
    counts = read(results / "counts.json")
    published = read(data / "results.json")
    laws = read(data / "laws.json")
    agree("site counts", published["counts"], counts)
    validate(laws, data / "search")
    manifest = data / "search/manifest.json"
    search = read(manifest)
    agree("search index date", search["latest"], counts["latest_revision"])
    log = results / "build-log.txt"
    matches = record_matches(log.read_text(encoding="utf-8"), root)
    agree("recorded proof status", published["verified"], matches)
    tables, reports = {}, {}
    agree("CSV filenames", {p.name for p in results.glob("*.csv")}, set(REPORTS))
    for name, (key, unit) in REPORTS.items():
        path = results / name
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            header, rows = next(reader, []), list(reader)
        if not header or any(len(r) != len(header) for r in rows):
            raise ValueError(f"{name} contains incomplete rows")
        if key and key != "external":
            agree(f"{name} headers", published[key]["head"], header)
        tables[key] = rows
        reports[name] = dict(header=header, rows=len(rows), unit=unit, sha256=digest(path),
                             displayed_groups_or_rows=published[key]["total"] if key else None)
    return {
        "counts": counts, "counts_sha256": digest(results / "counts.json"), "csv": reports,
        "ambiguity": reconcile(tables, counts, published, laws),
        "proof_record": {"matches_inputs": matches, "shards": len(shards(root)),
                         "inputs_sha256": fingerprint(root), "log_sha256": digest(log)},
        "checkout_decoder_sha256": digest(root / "tools/refs.py"),
        "source": {"latest_wikisource_revision": search["latest"],
                   "search_manifest_sha256": digest(manifest), "catalog_sha256": digest(data / "laws.json"),
                   "pinned_revisions": len(search["revisions"]), "raw_manifest_sha256": None,
                   "registry_as_of": None, "registry_sha256": None,
                   "limit": "No raw manifest, registry digest or registry retrieval date in this publication."},
    }


def differences(current, baseline):
    """Decoder changes and expansion hypotheses are separate from published data."""
    changed = [k for k in ("counts", "counts_sha256", "source", "proof_record")
               if current[k] != baseline[k]]
    changed.extend(name for name in sorted(set(current["csv"]) | set(baseline["csv"]))
                   if current["csv"].get(name) != baseline["csv"].get(name))
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare to the preserved reporting baseline")
    args = parser.parse_args()
    try:
        report = inventory()
        if args.check:
            baseline = read(BASELINE)
            changed = differences(report, baseline)
            if changed:
                parser.error("Changed since the baseline: " + ", ".join(changed))
            print("Published counts, exports, proof record and catalog match the baseline.")
            if report["checkout_decoder_sha256"] != baseline["checkout_decoder_sha256"]:
                print("Decoder source changed. Check the regenerated inputs separately with tools/verify_recovery.py.")
        else:
            print(json.dumps(report, indent=2, ensure_ascii=False))
    except (KeyError, ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
