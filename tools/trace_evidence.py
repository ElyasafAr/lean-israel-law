"""Convert a link_trace.py stream into versioned Python lookup evidence."""
from pathlib import Path
import re

from link_trace import fingerprint
from reconcile_links import records, require, validate


def sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def provenance(meta):
    require(meta.get("type") == "manifest" and meta.get("schema_version") == 1
            and type(meta.get("links")) is int and meta["links"] > 0
            and all(sha256(meta.get(k)) for k in ("snapshot", "decoder", "normalization"))
            and (meta.get("registry") == "unused" or sha256(meta.get("registry")))
            and isinstance(meta.get("toolchain"), str) and meta["toolchain"].strip()
            and type(meta.get("experimental")) is bool, "invalid link trace manifest")
    # The snapshot fingerprints the ordered origins and redirects. It does
    # not authenticate a raw provider manifest, a Git commit or a proof run.
    return dict(source_manifest_sha256=None, trace_snapshot_sha256=meta["snapshot"],
                trace_manifest_sha256=fingerprint(meta), decoder_sha256=meta["decoder"],
                normalization_sha256=meta["normalization"], toolchain=meta["toolchain"],
                registry_sha256=None if meta["registry"] == "unused" else meta["registry"],
                code_revision=meta.get("code_revision"), proof_inputs_sha256=None,
                experimental=meta["experimental"], sample=meta.get("sample"))


def citation(link, check, index, decoder):
    return dict(text=link["text"], raw_target=link["raw_target"], site=link["site"],
                heading_path=link["heading_path"], context=check["context"], label=check["label"],
                occurrence=link.get("section_occurrence"), ordinal=link["ordinal"], check_index=index,
                subdivision_path=re.findall(r"\([^()]+\)", check["sub"] or ""), sub=check["sub"],
                target=check["target"], candidates=check.get("candidates", []),
                nearest=check.get("nearest"), reason=check.get("reason"),
                rule=link["classification"], attribution=check.get("attribution"),
                decoder_version=decoder, before=link["before"], after=link["after"])


def trace_findings(path: Path):
    """Stream every check, including explicit exclusions. Exhaust before publishing.

    IDs bind the exact trace manifest, parent evidence and zero-based expansion
    index. Distinct anchors can share the same line and displayed wording.
    """
    stream = records(path)
    meta = next(stream, {})
    evidence = provenance(meta)
    seen = set()
    origins = {}
    for number, link in enumerate(stream, 2):
        where = f"{path}:{number}"
        validate(link, where)
        require(sha256(link.get("digest")) and sha256(link["link_id"]) and link["checks"]
                and isinstance(link.get("title"), str) and link["title"]
                and isinstance(link.get("source_url"), str) and link["source_url"]
                and type(link.get("end_line")) is int and link["end_line"] >= link["line"],
                f"{where} missing pinned source or check")
        require(link["link_id"] not in seen, f"{where} duplicate parent link")
        seen.add(link["link_id"])
        origin = {k: link[k] for k in ("provider", "native_id", "revision", "digest", "title")}
        origin.update(registry_id=link.get("registry_id"), url=link["source_url"])
        key = origin["provider"], origin["native_id"]
        require(origins.setdefault(key, origin) == origin, f"{where} inconsistent source revision")
        identity = fingerprint([1, evidence["trace_manifest_sha256"], link])
        for index, check in enumerate(link["checks"]):
            # Preserve the decoder's reported result even when its reason
            # describes an ambiguity within a failed title lookup.
            result = check["result"]
            yield dict(schema_version=1, category=check["kind"],
                       finding_id=fingerprint([identity, index]), link_id=link["link_id"],
                       source=dict(origin, line=link["line"], end_line=link["end_line"]),
                       citation=citation(link, check, index, meta["decoder"]),
                       machine_result=result,
                       check_method="python_classification" if result in ("unchecked", "unsupported")
                       else "python_lookup",
                       explanation="year_conflict" if check.get("reason") == "year" else "unknown",
                       provenance=dict(evidence))
    require(len(seen) == meta["links"], f"{path} incomplete link trace")
