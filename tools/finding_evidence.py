"""Versioned, offline evidence for published rows or a separate marked-link trace."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace

from finding_review import load_reviews, review_for
from proof_inputs import fingerprint, record_matches, shards
from refs import norm, split_year
from search_index import signature

ROOT = Path(__file__).resolve().parents[1]
BASE_COMMIT = "cb7112ee6cb369fef24ffc7ab5467bc3281cd791"
METHOD = {"internal": "lean_section_position", "external": "lean_title_position",
          "unchecked": "lean_unnumbered", "cross": "python_section_lookup",
          "subdivision": "python_pooled_first_label", "ambiguous": "python_decoder",
          "duplicates": "python_grouping", "coverage": "registry_id_join", "notinforce": "registry_status"}
PER_PAGE = 25


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def catalog(root, laws, revisions):
    # The generator shards by page ID. The published catalog follows numeric page order.
    ids = []
    definition = re.compile(r'def i([0-9]+) : Instr := \{ id := "\1", title := ')
    for shard in shards(root):
        with shard.open(encoding="utf-8") as stream:
            for line in stream:
                match = definition.match(line)
                if match:
                    title, _ = json.JSONDecoder().raw_decode(line[match.end():])
                    ids.append((int(match[1]), title))
    if (len(ids) != len(laws) or len({x[0] for x in ids}) != len(ids)
            or len(revisions) != len(laws) or len(set(revisions)) != len(laws)
            or any(type(r) is not int or r <= 0 for r in revisions)):
        raise ValueError("incomplete page or revision inventory")
    entries, names = {}, defaultdict(set)
    for (pid, title), law, rev in zip(sorted(ids), laws, revisions):
        if title != law[1].replace("\n", " ") or law[0] in entries:
            raise ValueError("unverified title to page alignment")
        entries[law[0]] = dict(provider="Wikisource", native_id=pid, title=law[0], revision=rev,
                               registry_id=law[2] or None, digest=None,
                               url=f"https://he.wikisource.org/w/index.php?oldid={rev}")
        for spelling in law[:2]:
            names[split_year(norm(spelling))[0]].add(law[0])
    return entries, names


def interpret(key, fields, names):
    candidates = []
    result = "unmatched"
    reason = "unknown"
    if key == "external":
        nearest = fields["nearest_corpus_title"]
        if nearest:
            candidates.append(nearest)
        cls = fields["class"]
        if cls == "name fits more than one corpus instrument":
            reason = "multiple_targets"
            # The historical CSV omits the candidate list. Only project matches
            # from the committed catalog, without inventing redirects or aliases.
            candidates = sorted(set(candidates) | names.get(split_year(norm(fields["cited_name"]))[0], set()))
        elif cls == "same name as a corpus instrument, different year":
            reason = "year_conflict"
    elif key == "ambiguous":
        result, reason = "ambiguous", "multiple_targets"
        candidates = fields["target_context"].split("|")
    elif key == "coverage":
        reason = "registry_id_gap"
        candidates = sorted(names.get(split_year(norm(fields["name"]))[0], ()))
    elif key == "duplicates":
        result, reason = "unchecked", "repeated_number"
    elif key == "notinforce":
        result, reason = "unchecked", "historical_reference"
    elif key == "unchecked":
        result = "unchecked"
    return result, reason, candidates


def published(root=ROOT, *, data=None, reviews=None):
    """Build from tracked inputs only. A missing raw link ID stays null."""
    data = data or root / "docs/data"
    results = root / "results"
    categories = read(root / "tools/finding_categories.json")
    baseline = read(root / "tools/fixtures/finding-baseline.json")
    hashes = {p.name: digest(p) for p in results.glob("*.csv")}
    if len(hashes) != len(categories) or {c["csv"] for c in categories.values()} != set(hashes):
        raise ValueError("every CSV needs exactly one report category")
    csv_commit = BASE_COMMIT if hashes == {k: v["sha256"] for k, v in baseline["csv"].items()} else None
    manifest = data / "search/manifest.json"
    search, laws = read(manifest), read(data / "laws.json")
    counts = read(results / "counts.json")
    if signature(laws) != search["catalog"] or counts["latest_revision"] != search["latest"]:
        raise ValueError("evidence catalog does not match search edition")
    entries, names = catalog(root, laws, search["revisions"])
    log = results / "build-log.txt"
    verified = log.is_file() and record_matches(log.read_text(encoding="utf-8"), root)
    proof_digest = fingerprint(root) if verified else None
    search_hash = digest(manifest)
    same = bool(csv_commit and search_hash == baseline["source"]["search_manifest_sha256"]
                and digest(data / "laws.json") == baseline["source"]["catalog_sha256"])
    decoder = baseline["checkout_decoder_sha256"] if same else None
    rows = {}
    for key, info in categories.items():
        path = results / info["csv"]
        sha = hashes[path.name]
        proof = proof_digest if key in {"external", "internal", "unchecked"} else None
        provenance = dict(source_manifest_sha256=None, search_manifest_sha256=search_hash,
                          registry_sha256=None, registry_as_of=None, csv_sha256=sha, csv_commit=csv_commit,
                          proof_inputs_sha256=proof, inspected_revision=BASE_COMMIT if same else None,
                          inspected_decoder_sha256=decoder)
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise ValueError(f"missing header in {path.name}")
            line = reader.line_num + 1
            for fields in reader:
                if None in fields or None in fields.values():
                    raise ValueError(f"malformed {path.name} at line {line}")
                if key == "coverage":
                    kid = int(fields["knesset_id"])
                    source = dict(provider="Knesset", native_id=kid, registry_id=kid, title=fields["name"],
                                  revision=None, digest=None,
                                  url="https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/"
                                      f"LawPrimary.aspx?lawitemid={kid}")
                else:
                    source = entries[fields["instrument"]].copy()
                source["line"] = source["end_line"] = int(fields["source_line"]) if "source_line" in fields else None
                result, explanation, alternatives = interpret(key, fields, names)
                citation = dict(text=fields.get("reference_text", fields.get("cited_name")),
                                raw_target=None, site=fields.get("site"),
                                target=fields.get("cited_instrument", fields.get("cited_law")),
                                context=fields.get("target_context", fields.get("context")),
                                label=fields.get("cited_section", fields.get("section")),
                                occurrence=None, rule=METHOD[key], decoder_version=decoder,
                                subdivision_path=re.findall(r"\([^()]+\)", fields.get("cited_subdivision", "")),
                                candidates=alternatives, attribution=fields.get("attribution") or None)
                # Physical CSV line distinguishes identical occurrences, even in grouped reports.
                binding = [1, key, sha, line, search_hash, source, METHOD[key], proof, decoder]
                identifier = hashlib.sha256(encode(binding).encode()).hexdigest()
                item = dict(schema_version=1, category=key, finding_id=identifier, link_id=None,
                            source=source, citation=citation, machine_result=result, check_method=METHOD[key],
                            explanation=explanation, export=dict(file=path.name, line=line, fields=fields),
                            provenance=provenance)
                item["review"] = review_for(item, reviews or {})
                rows[path.stem, line] = item
                line = reader.line_num + 1
    return SimpleNamespace(rows=rows, proof_digest=proof_digest, csv_commit=csv_commit,
                           snapshot=counts["latest_revision"])


def compact_item(item):
    source, cite = item["source"], item["citation"]
    return dict(id=item["finding_id"], line=item["export"]["line"], revision=source["revision"],
                instrument=source["title"] if source["provider"] == "Wikisource" else None,
                source_line=source["line"], site=cite["site"], candidates=cite["candidates"],
                result=item["machine_result"], explanation=item["explanation"], citation=cite["text"])


def batches(rows):
    """Keep title groups together, with at most 25 groups and a budget of 250 rows."""
    batch, count = [], 0
    for group in rows:
        if batch and (len(batch) == PER_PAGE or count + len(group) > 250):
            yield batch
            batch, count = [], 0
        batch.append(group)
        count += len(group)
    if batch:
        yield batch


def write_pages(root, data):
    """Emit a bounded page only after reconciling each visible group in its original order."""
    metadata = published(root, data=data)
    site = read(data / "results.json")
    groups = defaultdict(list)
    external = defaultdict(list)
    for item in metadata.rows.values():
        key, fields = item["category"], item["export"]["fields"]
        if key == "unchecked":
            continue
        if key == "duplicates" and (fields["context"] != "body" or fields["where"] != "same heading"):
            continue
        if key == "external":
            external[fields["cited_name"], fields["class"]].append(compact_item(item))
            continue
        if site[key]["rows"][len(groups[key])] != list(fields.values()):
            raise ValueError(f"out-of-order {key} evidence")
        groups[key].append([compact_item(item)])
    for name, cls, count, citing in site["external"]["rows"]:
        items = external.pop((name, cls))
        if len(items) != count or len({i["instrument"] for i in items}) != citing:
            raise ValueError("unreconciled title group")
        groups["external"].append(items)
    if external:
        raise ValueError("orphaned title evidence")
    directory = data / "evidence"
    directory.mkdir()
    sizes = []
    for key, report in site.items():
        if not isinstance(report, dict) or "rows" not in report:
            continue
        rows = groups[key]
        if len(rows) != len(report["rows"]) or len(rows) != report["total"]:
            raise ValueError(f"incomplete {key} evidence")
        for page, batch in enumerate(batches(rows)):
            payload = encode(dict(version=1, type=key, page=page, snapshot=metadata.snapshot,
                                  proof_digest=metadata.proof_digest, csv_commit=metadata.csv_commit,
                                  groups=batch)).encode()
            sizes.append(len(payload))
            (directory / f"{key}-{page}.json").write_bytes(payload)
    print(f"Evidence: {len(sizes)} pages, {sum(sizes):,} bytes, largest {max(sizes):,} bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, help="export per-check observations instead of published rows")
    parser.add_argument("--reviews", type=Path, help="optional version-specific human review records")
    parser.add_argument("--output", type=Path, default=ROOT / "build/finding-evidence.jsonl")
    args = parser.parse_args()
    if args.output.resolve() in [p.resolve() for p in (args.trace, args.reviews) if p]:
        parser.error("output would replace evidence inputs")
    reviews = load_reviews(args.reviews)
    if args.trace:
        from trace_evidence import trace_findings
        rows = trace_findings(args.trace)
    else:
        rows = published().rows.values()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as directory:
        temp = Path(directory) / "evidence"
        with temp.open("w", encoding="utf-8") as stream:
            for item in rows:
                item["review"] = review_for(item, reviews)
                print(encode(item), file=stream)
        temp.replace(args.output)


if __name__ == "__main__":
    main()
