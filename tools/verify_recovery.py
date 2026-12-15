"""Verify the recovered historical files offline, separately from the proof record."""
import argparse
import hashlib
import json
from pathlib import Path

from finding_audit import BASELINE, agree, differences, inventory, read
from finding_evidence import catalog
from proof_inputs import ROOT, record_matches

PINS = ROOT / "tools/fixtures/recovered-sources.json"


def verify_file(path, expected):
    # Keep memory bounded even when verifying the compressed dump.
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != expected:
        raise ValueError(f"Input SHA-256 mismatch for {path.name}")
    return h.hexdigest()


def verify_pages(wiki, pins, expected):
    manifest = read(wiki / "manifest.json")
    agree("raw page count", len(manifest), pins["page_files"])
    pages, skipped, included = set(), [], []
    h = hashlib.sha256()
    for item in manifest:
        pageid = item["pageid"]
        if type(pageid) is not int or pageid <= 0 or pageid in pages:
            raise ValueError("Invalid or repeated page identifier")
        pages.add(pageid)
        name = f"{pageid}.txt"
        content = (wiki / "pages" / name).read_bytes()
        agree(name, len(content), item["bytes"])
        h.update(name.encode() + b"\0" + hashlib.sha256(content).digest())
        if content.decode("utf-8").strip():
            included.append((item["title"], pageid, item["revid"]))
        else:
            skipped.append(pageid)
    agree("page files", {p.name for p in (wiki / "pages").glob("*.txt")}, {f"{n}.txt" for n in pages})
    agree("page inventory", h.hexdigest(), pins["pages_sha256"])
    agree("empty pages", skipped, pins["empty_page_ids"])
    agree("catalog size", len(included), pins["instruments"])
    agree("ordered source titles, page IDs and revisions", included, expected)
    return len(included)


def verify_registry(folder, pins):
    # Hash the sorted SHA-256 checksum list, including filenames and final LF.
    h = hashlib.sha256()
    for name, spec in sorted(pins["files"].items()):
        digest = verify_file(folder / name, spec["sha256"])
        agree(name, len(read(folder / name)), spec["rows"])
        h.update(f"{digest}  {name}\n".encode())
    agree("registry inventory", h.hexdigest(), pins["checksums_sha256"])
    return h.hexdigest()


def verify_fresh_log(path, root=ROOT):
    text = path.read_text(encoding="utf-8")
    if not record_matches(text, root) or "(already checked)" in text:
        raise ValueError("Incomplete, cached or mismatched reference proof log")
    if text == (root / "results/build-log.txt").read_text(encoding="utf-8"):
        raise ValueError("Supply the separate replay record, not the historical log")
    return hashlib.sha256(text.encode()).hexdigest()


def verify(source, proof_log=None, root=ROOT):
    pins = read(PINS)
    wiki = source / "wikisource"
    known = pins["wikisource"]
    verify_file(wiki / "hewikisource-pages-articles.xml.bz2", known["dump_sha256"])
    verify_file(wiki / "manifest.json", known["manifest_sha256"])
    verify_file(wiki / "redirects.json", known["redirects_sha256"])
    registry = verify_registry(source / "knesset", pins["knesset"])
    current = inventory(root)
    agree("published exports and proof record", differences(current, read(BASELINE)), [])
    agree("counts", current["counts_sha256"], pins["counts_sha256"])
    agree("Lean inputs", current["proof_record"]["inputs_sha256"], pins["proof_inputs_sha256"])
    data = root / "docs/data"
    index = data / "search/manifest.json"
    verify_file(index, pins["search_manifest_sha256"])
    records, _ = catalog(root, read(data / "laws.json"), read(index)["revisions"])
    expected = [("מקור:" + name, row["native_id"], row["revision"]) for name, row in records.items()]
    count = verify_pages(wiki, known, expected)
    return dict(publication=pins["publication"], instruments=count, page_files=known["page_files"],
                source_manifest_sha256=known["manifest_sha256"], registry_checksums_sha256=registry,
                local_registry_save_date_utc=pins["knesset"]["local_save_date_utc"],
                registry_as_of=None, proof_inputs_sha256=pins["proof_inputs_sha256"],
                replay_log_sha256=verify_fresh_log(proof_log, root) if proof_log else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "source")
    parser.add_argument("--proof-log", type=Path, help="also check a separate, uncached full replay log")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.source, args.proof_log), indent=2))
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
