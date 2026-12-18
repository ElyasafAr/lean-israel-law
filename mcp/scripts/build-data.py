#!/usr/bin/env python3
"""Build the Worker snapshot from this repository's checked-in data."""

import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1]
ROOT = WORKER.parent
sys.path.insert(0, str(ROOT / "tools"))
from finding_evidence import compact_item, published
from proof_inputs import INPUTS, fingerprint, record_matches
from definitions import validate as validate_definitions
from search_index import signature

SPELLING_INDEX = "docs/data/search/spelling.json"
SEARCH_MANIFEST = "docs/data/search/manifest.json"
AREAS = "docs/data/areas.json"
DEFINITIONS = "docs/data/definitions"
DATA_PATHS = (*INPUTS, "Gen", "docs/data/laws.json", "docs/data/results.json", "results",
              SPELLING_INDEX, SEARCH_MANIFEST, DEFINITIONS, AREAS)
PAGE_SIZE = 100
KINDS = (
    "external-faults",
    "internal-faults",
    "internal-unchecked",
    "cross-faults",
    "subdivision-faults",
    "ambiguous-sections",
    "duplicates",
    "not-in-force-refs",
    "registry-in-force-without-text",
)

# tools/generate.py writes one definition and two theorems per instrument.
STRING = r'"(?:[^"\\]|\\.)*"'
DEFINITION = re.compile(
    rf'def i(?P<id>[0-9]+) : Instr := {{ id := "(?P=id)", title := (?P<title>{STRING}), '
    r'sections := \[(?P<sections>.*)\], internalRefs := \[(?P<internal>.*)\], '
    r'externalRefs := \[(?P<external>.*)\] }'
)
SECTION = re.compile(rf'⟨({STRING}), ({STRING}), \[((?:{STRING}(?:, {STRING})*)?)\]⟩')
INTERNAL_REF = re.compile(rf'⟨{STRING}, {STRING}, {STRING}, [0-9]+⟩')
EXTERNAL_REF = re.compile(rf'\({STRING}, {STRING}, [0-9]+\)')
INTERNAL_FAULT = re.compile(rf'\(({STRING}), ({STRING}), ({STRING})\)')
EXTERNAL_FAULT = re.compile(rf'\(({STRING}), ({STRING})\)')


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def normalize(value):
    # Keep this in sync with normalizeSearch in src/search.ts.
    value = unicodedata.normalize("NFKD", value).lower()
    value = re.sub(r"""['"׳״‘’“”]""", "", value)
    return " ".join("".join(
        char if unicodedata.category(char)[0] in "LN" else " "
        for char in value if not unicodedata.category(char).startswith("M")
    ).split())


def matches(pattern, value):
    parts = list(pattern.finditer(value))
    require(", ".join(part[0] for part in parts) == value, "Unexpected generated Lean list")
    return parts


def parse_lean(shards):
    instruments = {}
    internal_checks = external_checks = 0
    for shard in shards:
        lines = (ROOT / shard).read_text(encoding="utf-8").split("\n")
        for index, line in enumerate(lines):
            if not line.startswith("def i"):
                continue
            parsed = DEFINITION.fullmatch(line)
            require(parsed is not None, f"Cannot parse {shard}:{index + 1}")
            id = int(parsed["id"])
            require(id not in instruments, f"Duplicate Wikisource page ID {id}")
            sections = [[json.loads(section[1]), json.loads(section[2]), json.loads(f"[{section[3]}]")]
                        for section in matches(SECTION, parsed["sections"])]
            proofs = {}
            faults = {}
            for step, name, expression, pattern in (
                (1, "internal", "internalFaults", INTERNAL_FAULT),
                (2, "external", "externalFaults titles", EXTERNAL_FAULT),
            ):
                claim = f"i{id}_{name}"
                prefix = f"theorem {claim} : {expression} i{id} = ["
                suffix = "] := by decide +kernel"
                proof = lines[index + step]
                require(proof.startswith(prefix) and proof.endswith(suffix), f"Cannot parse {claim}")
                result = proof[len(prefix):-len(suffix)]
                faults[name] = Counter(tuple(map(json.loads, fault.groups())) for fault in matches(pattern, result))
                proofs[name] = [claim, shard, index + step + 1]
            internal = len(matches(INTERNAL_REF, parsed["internal"]))
            external = len(matches(EXTERNAL_REF, parsed["external"]))
            internal_checks += internal
            external_checks += external
            instruments[id] = (json.loads(parsed["title"]), sections, internal + external, proofs, faults)
    return sorted(instruments.items()), internal_checks, external_checks


def csv_rows(kind):
    with (ROOT / "results" / f"{kind}.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        headers = reader.fieldnames
        require(headers and len(headers) == len(set(headers)), f"Invalid {kind}.csv header")
        previous_line = reader.line_num
        for row in reader:
            require(None not in row and None not in row.values(), f"Malformed {kind}.csv line {reader.line_num}")
            yield previous_line + 1, row
            previous_line = reader.line_num


def build(directory):
    require(not git("status", "--porcelain", "--untracked-files=all", "--", *DATA_PATHS),
            "Commit or restore changes to snapshot inputs before building")
    # Unrelated commits (such as a change under mcp/) leave source links pinned
    # to the same revision. This also works with a shallow Git checkout.
    commit, commit_date = git("log", "-1", "--format=%H%n%cI", "--", *DATA_PATHS).splitlines()
    manifest = read_json(SEARCH_MANIFEST)
    require(hashlib.sha256((ROOT / SPELLING_INDEX).read_bytes()).hexdigest() ==
            manifest["spelling_sha256"], "Stale spelling index")
    counts = read_json("results/counts.json")
    site_results = read_json("docs/data/results.json")
    require(site_results["counts"] == counts, "Site counts differ from results/counts.json")
    proof_record_matches = record_matches((ROOT / "results/build-log.txt").read_text(encoding="utf-8"), ROOT)
    require(site_results["verified"] == proof_record_matches, "Site proof flag differs from the reference proof record")

    rows = read_json("docs/data/laws.json")
    revisions = manifest["revisions"]
    require(manifest["catalog"] == signature(rows) and manifest["latest"] == counts["latest_revision"]
            and len(revisions) == len(rows) and all(type(n) is int and n > 0 for n in revisions)
            and len(set(revisions)) == len(rows), "Cannot join source revisions to the current catalog")
    metadata = published(ROOT)
    require(metadata.proof_digest == (fingerprint(ROOT) if proof_record_matches else None),
            "Finding evidence disagrees with the recorded proof inputs")
    title_index = []
    for line in (ROOT / "IlLaw/Index.lean").read_text(encoding="utf-8").split("\n"):
        if line.startswith("def titles_"):
            title_index.extend(json.loads(line.split(" := ", 1)[1]))
    require(title_index == [row[0].replace("\n", " ") for row in rows], "Lean title index and site order differ")
    require(len(set(title_index)) == len(rows) == counts["instruments"], "Instrument count or title uniqueness mismatch")

    shards = sorted(git("ls-files", "--", "Gen/shard-*.lean").splitlines())
    instruments, internal_checks, external_checks = parse_lean(shards)
    require(len(rows) == len(instruments), "Lean definitions and site law count differ")
    kernel = counts["kernel_proved"]
    require((internal_checks, external_checks, len(instruments) * 2) ==
            (kernel["internal_refs_checked"], kernel["external_refs_checked"], kernel["theorems"]),
            "Generated Lean checks disagree with results/counts.json")
    # fetch.py sorts the manifest by numeric page ID. parse.py, refs.py
    # and make-site.py preserve that order, including subpages with shared Knesset IDs.
    areas = read_json(AREAS)
    require(len(areas["laws"]) == len(rows), "Area tags and site law count differ")
    require(areas["method"].keys() == areas["via"].keys(), "Missing area provenance")
    laws = {}
    expected_faults = {}
    for index, (row, revision, (id, record)) in enumerate(zip(rows, revisions, instruments)):
        title, display_title, knesset_id, section_count, check_count, internal, external = row
        lean_title, sections, checks, proofs, faults = record
        require(
            (display_title.replace("\n", " "), section_count, check_count, internal, external) ==
            (lean_title, len(sections), checks, sum(faults["internal"].values()), sum(faults["external"].values())),
            f"Cannot join site row {title} to Lean definition i{id}",
        )
        laws[title] = {
            "id": str(id), "title": title, "display_title": display_title, "knesset_id": knesset_id or None,
            "lean_checks": {"total": check_count, "internal_faults_including_unchecked": internal,
                            "external_faults": external},
            "proofs": proofs, "sections": sections, "revision": revision,
            "areas": areas["laws"][index],
            "areas_from": rows[areas["via"][str(index)]][0] if str(index) in areas["via"] else None,
            "areas_method": areas["method"].get(str(index), "knesset" if areas["laws"][index] else None),
        }
        expected_faults[title] = faults

    def write(path, data):
        destination = directory / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(compact(data), encoding="utf-8")

    per_law = defaultdict(list)
    fragments = defaultdict(dict)
    statuses = {}
    kind_counts = {}
    observed = defaultdict(Counter)
    finding_ids = set()
    status_references = 0
    for kind in KINDS:
        entries = []
        for line, fields in csv_rows(kind):
            title = fields.get("instrument")
            law = laws[title] if title is not None else None
            proof = None
            if kind == "external-faults":
                observed[title, "external"][fields["site"], fields["cited_name"]] += 1
                proof = law["proofs"]["external"]
            if kind in ("internal-faults", "internal-unchecked"):
                observed[title, "internal"][fields["site"], fields["target_context"], fields["cited_section"]] += 1
                proof = law["proofs"]["internal"]
            if kind == "not-in-force-refs":
                cited = fields["cited_law"]
                status = fields["registry_status"]
                require(cited in laws, f"Unmatched registry status for {cited}")
                require(statuses.setdefault(cited, (status, line))[0] == status, f"Conflicting status for {cited}")
                status_references += int(fields["references"])
            # Join the individual CSV occurrence, including repeated rows and
            # records that only appear in the full export.
            evidence = compact_item(metadata.rows[kind, line])
            require(evidence["line"] == line and evidence["revision"] == (law["revision"] if law else None)
                    and (not law or evidence["instrument"] == title),
                    f"Evidence does not match {kind}.csv line {line}")
            require(evidence["id"] and evidence["id"] not in finding_ids,
                    f"Missing or repeated finding ID for {kind}.csv line {line}")
            finding_ids.add(evidence["id"])
            entry = [kind, law["id"] if law else None, line, fields, proof, evidence]
            entries.append(entry)
            if law:
                per_law[law["id"]].append(entry)
            for field in ("reference_text", "cited_name"):
                excerpt = fields.get(field)
                if law and excerpt and normalize(excerpt):
                    fragments[title][fields["site"], field, excerpt] = None
        kind_counts[kind] = len(entries)
        for offset in range(0, len(entries), PAGE_SIZE):
            write(f"findings/{kind}/{offset // PAGE_SIZE}.json", entries[offset:offset + PAGE_SIZE])

    require(len(finding_ids) == len(metadata.rows), "Unmatched finding evidence rows")
    for title, faults in expected_faults.items():
        for name in faults:
            require(faults[name] == observed[title, name], f"CSV rows disagree with {title}'s {name} Lean theorem")
    require(sum(len(law["sections"]) for law in laws.values()) == counts["sections"], "Section count mismatch")
    extra = counts["executable"]
    expected_counts = {
        "external-faults": kernel["external_faults"],
        "internal-faults": kernel["internal_faults"],
        "internal-unchecked": kernel["internal_refs_in_instruments_without_numbered_sections"],
        "cross-faults": extra["cross_section_faults"],
        "subdivision-faults": extra["subdivision_faults"],
        "ambiguous-sections": extra["ambiguous_section_refs"],
        "duplicates": sum(extra[key] for key in ("duplicate_sections_same_heading",
                                                 "duplicate_sections_numbering_restarts",
                                                 "duplicate_sections_schedules")),
        "not-in-force-refs": extra["pairs_citing_law_not_in_force"],
        "registry-in-force-without-text": counts["knesset_registry"]["in_force_without_text_here"],
    }
    require(kind_counts == expected_counts and status_references == extra["refs_to_laws_not_in_force"],
            "CSV findings disagree with results/counts.json")

    defined = validate_definitions(rows, revisions, ROOT / DEFINITIONS)
    for name in defined["hashes"]:
        write(f"definitions/{name}", read_json(f"{DEFINITIONS}/{name}"))
    # Definition rows use the catalog position. Tools use Wikisource page IDs.
    write("definitions/laws.json", [[law["id"], law["title"], law["display_title"], law["revision"]]
                                    for law in laws.values()])

    title_offset = 0
    # UTF-16LE lets the Worker search using V8 strings without decoding UTF-8
    # across the entire index, and gives predictable string offsets.
    with (directory / "titles.bin").open("w", encoding="utf-16-le", newline="\n") as titles, \
         (directory / "excerpts.bin").open("w", encoding="utf-16-le", newline="\n") as excerpts:
        for title, law in laws.items():
            id, display_title = law["id"], law["display_title"]
            keys = list(dict.fromkeys([normalize(title), normalize(display_title)]))
            title_fields = [id, title, display_title, law["areas"], law["areas_from"], law["areas_method"]]
            title_line = compact(title_fields) + "\t" + "|".join(keys) + "\n"
            titles.write(title_line)
            locations = defaultdict(list)
            for site, field, text in fragments[title]:
                excerpts.write(compact([title_offset, site, field, text]) + "\t" + normalize(text) + "\n")
                locations[site].append([field, text])
            title_offset += len(title_line.encode("utf-16-le")) // 2
            section_sites = Counter(f"{context}:{label}" for context, label, _ in law["sections"])
            for section in law["sections"]:
                site = f"{section[0]}:{section[1]}"
                if section_sites[site] == 1 and site in locations:
                    section.append(locations[site])
            write(f"laws/{id}.json", {
                **law, "registry_status": statuses.get(title), "has_findings": id in per_law,
            })
    for id, entries in per_law.items():
        write(f"law-findings/{id}.json", entries)
    categories = {item["csv"][:-4]: {**item, "unit": item.get("csv_unit", item["unit"])}
                  for item in read_json("tools/finding_categories.json").values()}
    require(set(categories) == set(KINDS), "Missing or unexpected report descriptions")
    write("snapshot.json", {
        "finding_categories": categories,
        "csv_commit": metadata.csv_commit or commit, "proof_digest": metadata.proof_digest,
        "commit": commit, "commit_date": commit_date, "counts": counts,
        "upstream_reports_proofs_verified": proof_record_matches,
        "areas": areas["areas"], "areas_source": areas["source"], "areas_retrieved": areas["retrieved"],
        "finding_counts": kind_counts, "finding_page_size": PAGE_SIZE,
    })
    sizes = [path.stat().st_size for path in directory.rglob("*") if path.is_file()]
    require(len(sizes) <= 20_000 and max(sizes) <= 25 * 1024 * 1024, "Workers Free asset limits exceeded")
    print(f"{commit} (data revision {counts['latest_revision']})")
    print(f"{len(laws):,} instruments, {counts['sections']:,} sections, {sum(kind_counts.values()):,} CSV rows")
    print(f"{len(sizes):,} assets, {sum(sizes):,} bytes, largest {max(sizes):,} bytes")


def main():
    assets = WORKER / "assets"
    with tempfile.TemporaryDirectory(prefix=".snapshot-", dir=WORKER) as temp:
        staging = Path(temp) / "next"
        previous = Path(temp) / "previous"
        staging.mkdir()
        build(staging)
        if assets.exists():
            assets.rename(previous)
        try:
            staging.rename(assets)
        except OSError:
            if previous.exists() and not assets.exists():
                previous.rename(assets)
            raise


if __name__ == "__main__":
    main()
