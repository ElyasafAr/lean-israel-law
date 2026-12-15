"""Emit one audit row per marked link without changing the production decoder."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
import platform
import tempfile

from checks import section_index, subpath
from parse import parse_page
from refs import decode, norm
from section_versions import pages

TOOLS = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(obj):
    return sha(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def checks(k, state, emitted, instruments, sections):
    """Record structural lookup outcomes, including unsupported links and exclusions."""
    for kind, targets in emitted.items():
        for ref in targets:
            target = ref.get("to", k)
            label = ref.get("label", ref.get("name"))
            ctx = ref.get("target_ctx")
            entry = dict(kind=kind, label=label, sub=ref.get("sub"), context=ctx,
                         target=instruments[target]["pageid"] if target is not None else None)
            if kind == "external":
                yield dict(entry, result="matched" if target is not None else "unmatched",
                           reason=ref["status"], nearest=instruments[ref["near"]]["pageid"]
                           if ref.get("near") is not None else None)
            elif kind == "ambiguous":
                yield dict(entry, result="ambiguous", candidates=ref["candidates"])
            else:
                have = sections[target].get((ctx, label))
                result = "matched" if have is not None else "unmatched" if sections[target] else "unchecked"
                yield dict(entry, result=result, attribution=ref.get("heur"))
                # Mirror the historical pooled subdivision check, never claim as-of applicability.
                path = subpath(ref["sub"])
                if have and path:
                    present = path[0] in {p.rsplit("/", 1)[-1] for p in have}
                    yield dict(entry, kind="subdivision", result="matched" if present else "unmatched")
    if state["cls"] == "struct" or not any(emitted.values()):
        yield dict(kind=state["cls"], label=None, context=None, sub=None, target=None,
                   result="unsupported" if state["cls"] == "struct" else "unchecked")


def export(output, *, source=None, sample=None, experimental=False, registry=None):
    if bool(source) == bool(sample):
        raise ValueError("select a sample or a pinned source directory")
    if any(p and p.resolve() == output.resolve() for p in (sample, registry)):
        raise ValueError("output would replace a trace input")
    if source and source.resolve() in output.resolve().parents:
        raise ValueError("keep trace files outside the snapshot")
    redirects = {} if sample else json.loads((source / "redirects.json").read_bytes())
    instruments, origins, seen = [], [], set()
    for pid, title, rev, _, text in pages(source, sample):
        if pid in seen or not all(type(i) is int and i > 0 for i in (pid, rev)):
            raise ValueError("invalid or duplicate page or revision")
        seen.add(pid)
        if not text.strip():
            continue
        origins.append(dict(provider="Wikisource", native_id=pid, revision=rev, digest=sha(text.encode()),
                            source_url=f"https://he.wikisource.org/w/index.php?oldid={rev}", title=title))
        instruments.append(parse_page(pid, title, text, trace=True))
    sections = [section_index(i) for i in instruments]
    count = sum(len(i["links"]) for i in instruments)
    if not count:
        raise ValueError("empty trace")
    code = {name: sha((TOOLS / name).read_bytes()) for name in
            ("refs.py", "parse.py", "checks.py", "link_trace.py")}
    manifest = dict(type="manifest", schema_version=1, links=count, documents=len(origins),
                    snapshot=fingerprint([origins, redirects]), normalization=sha(inspect.getsource(norm).encode()),
                    toolchain=platform.python_version(), registry=sha(registry.read_bytes()) if registry else "unused",
                    decoder=fingerprint([code, experimental]), experimental=experimental,
                    input_files=code, sample=bool(sample), redirects=len(redirects))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        tmp = Path(directory) / "links"
        with tmp.open("w", encoding="utf-8") as stream:
            print(json.dumps(manifest), file=stream)
            visited = 0

            def record(k, n, state, emitted):
                nonlocal visited
                anchor = instruments[k]["links"][n]
                origin = origins[k]
                link_id = fingerprint([origin, anchor["line"], anchor["ordinal"]])
                row = dict(origin, link_id=link_id, site=anchor["site"], line=anchor["line"],
                           registry_id=instruments[k]["knesset_id"] or None,
                           end_line=anchor["line"], ordinal=anchor["ordinal"], raw_target=anchor["target"],
                           text=anchor["text"], heading_path=anchor["heading_path"],
                           section_occurrence=anchor["section_occurrence"], before=anchor["before"],
                           after=anchor["following"], classification=state["cls"],
                           checks=list(checks(k, state, emitted, instruments, sections)))
                print(json.dumps(row, ensure_ascii=False), file=stream)
                visited += 1

            decode(instruments, redirects, observe=record, experimental=experimental)
            if visited != count:
                raise ValueError("incomplete link trace")
        tmp.replace(output)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--sample", type=Path, help="MediaWiki revisions response, no external titles or redirects")
    source.add_argument("--source", type=Path, help="Wikisource snapshot with pages, manifest and redirects")
    parser.add_argument("--registry", type=Path, help="optional frozen registry file to fingerprint")
    parser.add_argument("--experimental", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(export(**vars(parser.parse_args())), indent=2))
