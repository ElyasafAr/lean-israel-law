#!/usr/bin/env python3
"""Executable checks and the results files.

Everything here is a program's output, not a proof. The two kernel-proved
fault lists (internal references, references to other instruments) come
from build/lean-faults.json, which tools/generate.py writes and the Lean
shards prove; this file only classifies and tabulates them.

Executable checks made here:
  E1  duplicate section numbers inside one instrument
  E2  a section cited in another instrument that has no such section
  E3  a cited subdivision that the cited section does not have
  E4  references to laws the Knesset registry marks as not in force
  E5  registry IDs without a local ID match, and the reverse
"""
import collections
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from refs import check_alignment, norm, split_year  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "build")
RES = os.path.join(ROOT, "results")
KN = os.path.join(ROOT, "source", "knesset")


def write_csv(name, header, rows):
    with open(os.path.join(RES, name), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return len(rows)


def subpath(sub):
    """"(א)(1)" -> ["(א)", "(א)/(1)"]"""
    parts = re.findall(r"\([^()]+\)", sub)
    return ["/".join(parts[:n + 1]) for n in range(len(parts))]


def section_index(inst):
    """Legacy CSV check pools occurrences. Use occurrence_checks for as-of review."""
    index = {}
    for s in inst["sections"]:
        if s["label"]:
            index.setdefault((s["ctx"], s["label"]), set()).update(s["subs"])
    return index


def occurrence_checks(inst, as_of=None):
    """Report each heading path and any explicitly bounded witness separately."""
    from section_versions import groups, lookup
    rows = inst["occurrences"]
    repeated = groups(rows)
    for group in repeated:
        group["lookup"] = lookup(rows, group["ctx"], group["label"], as_of=as_of)
    return repeated


def schedule_headings(inst):
    def display(text):
        text = re.sub(r"__(?:NOSUB|NOTOC)__|<s>.*?</s>|<[^>]+>", "", text)
        text = text.replace("((", "").replace("))", "").replace("()", "")
        return " ".join(text.split())

    return {h["schedule_ctx"]: display(h["text"])
            for h in inst["headings"] if "schedule_ctx" in h}


def main():
    insts = json.load(open(os.path.join(B, "instruments.json"), encoding="utf-8"))
    R = json.load(open(os.path.join(B, "refs.json"), encoding="utf-8"))
    classes = json.load(open(os.path.join(B, "ref-classes.json"), encoding="utf-8"))
    lean = json.load(open(os.path.join(B, "lean-faults.json"), encoding="utf-8"))
    check_alignment(insts, R)
    titles, refs = R["titles"], R["refs"]
    laws = json.load(open(os.path.join(KN, "KNS_IsraelLaw.json"), encoding="utf-8"))
    names = json.load(open(os.path.join(KN, "KNS_IsraelLawName.json"), encoding="utf-8"))
    reg = {x["IsraelLawID"]: x for x in laws}
    os.makedirs(RES, exist_ok=True)

    secs = [section_index(i) for i in insts]
    headings = [schedule_headings(i) for i in insts]

    def contexts(k, to, ref):
        source = ref["site"].partition(":")[0]
        target = ref["target_ctx"] if "target_ctx" in ref else "|".join(ref["candidates"])
        return [target, headings[k].get(source, ""), headings[to].get(target, "")]

    context_cols = ["target_context", "site_heading", "target_heading"]
    numbered = [sum(1 for s in i["sections"] if s["label"]) for i in insts]

    def status(k):
        kid = insts[k]["knesset_id"]
        return reg[kid]["LawValidityDesc"] if kid in reg else ""

    def kindof(title):
        w = title.split(" ")[0].rstrip(":")
        for key, name in (("חוק-יסוד", "basic law"), ("חוק", "law"), ("פקוד", "ordinance"), ("תקנ", "regulations"),
                          ("צו", "order"), ("כלל", "rules")):
            if w.startswith(key):
                return name
        return "other"

    # ---- kernel-proved lists, tabulated
    internal_rows, nosec_rows, ambiguous_rows = [], [], []
    for k, (inst, rec) in enumerate(zip(insts, refs)):
        # Compare actual missing keys against the generator's ordered fault list.
        # This also detects an invalid witness for a section that exists elsewhere.
        missing = [r for r in rec["internal"] if (r["target_ctx"], r["label"]) not in secs[k]]
        faults = [[r["site"], r["target_ctx"], r["label"]] for r in missing]
        if faults != lean[str(inst["pageid"])]["internal"]:
            raise ValueError(f"Section targets disagree with the generated proofs for {titles[k]}")
        for r in missing:
            row = [titles[k], r["site"], r["label"], r["text"], r["line"]] + contexts(k, k, r)
            (internal_rows if numbered[k] else nosec_rows).append(row)
        for r in rec["ambiguous"]:
            if not all((ctx, r["label"]) in secs[k] for ctx in r["candidates"]):
                raise ValueError(f"Ambiguous citation is missing a candidate in {titles[k]}")
            ambiguous_rows.append([titles[k], r["site"], r["label"], r["text"], r["line"]] + contexts(k, k, r))
    columns = ["instrument", "site", "cited_section", "reference_text", "source_line"] + context_cols
    n_int = write_csv("internal-faults.csv", columns, internal_rows)
    n_int_nosec = write_csv("internal-unchecked.csv", columns, nosec_rows)
    n_ambiguous = write_csv("ambiguous-sections.csv", columns, ambiguous_rows)

    reg_names = collections.defaultdict(set)
    for x in laws:
        reg_names[norm(x["Name"])].add(x["IsraelLawID"])
        reg_names[split_year(norm(x["Name"]))[0]].add(x["IsraelLawID"])
    for x in names:
        if x.get("Name"):
            reg_names[norm(x["Name"])].add(x["IsraelLawID"])
            reg_names[split_year(norm(x["Name"]))[0]].add(x["IsraelLawID"])

    ext_rows = []
    ext_class = collections.Counter()
    ext_total = 0
    for k, (inst, rec) in enumerate(zip(insts, refs)):
        for r in rec["external"]:
            ext_total += 1
            if r["to"] is not None:
                continue
            n = norm(r["name"])
            _, year = split_year(n)
            if r["status"] == "year":
                cls = "same name as a corpus instrument, different year"
            elif r["status"] == "ambiguous":
                cls = "name fits more than one corpus instrument"
            elif reg_names.get(n):
                cls = "in the Knesset registry, no text in the corpus"
            elif year:
                cls = "full citation, instrument not in the corpus"
            else:
                cls = "short name, not resolved"
            ext_class[cls] += 1
            ext_rows.append([titles[k], r["site"], r["name"], cls,
                             titles[r["near"]] if r.get("near") is not None else "", r["line"]])
    n_ext = write_csv("external-faults.csv", ["instrument", "site", "cited_name", "class", "nearest_corpus_title", "source_line"], ext_rows)
    if (n_ext != sum(len(v["external"]) for v in lean.values()) or
            n_int + n_int_nosec != sum(len(v["internal"]) for v in lean.values())):
        raise ValueError("Results disagree with the generated reference counts")

    # ---- E1 duplicates
    dup_rows = []
    for k, i in enumerate(insts):
        groups = collections.defaultdict(list)
        for s in i["sections"]:
            if s["label"]:
                groups[(s["ctx"], s["label"])].append(" > ".join(s["path"]))
        for (ctx, lb), paths in groups.items():
            if len(paths) > 1:
                # the same number twice under one heading is the strong case; under
                # different headings the numbering usually restarts per part
                same = len(set(paths)) < len(paths)
                dup_rows.append([titles[k], ctx, lb, len(paths), "same heading" if same else "different headings"])
    n_dup_body = sum(1 for r in dup_rows if r[1] == "body" and r[4] == "same heading")
    n_dup_restart = sum(1 for r in dup_rows if r[1] == "body" and r[4] != "same heading")
    write_csv("duplicates.csv", ["instrument", "context", "section", "times", "where"], dup_rows)

    # ---- E2 cross-instrument sections, E3 subdivisions
    cross_rows, sub_rows = [], []
    n_cross = n_cross_unchecked = n_sub_checked = 0
    for k, rec in enumerate(refs):
        for kind in ("cross", "internal"):
            for r in rec[kind]:
                to = r.get("to", k)
                key = (r["target_ctx"], r["label"])
                if kind == "cross":
                    n_cross += 1
                    if not numbered[to]:
                        n_cross_unchecked += 1
                        continue
                    if key not in secs[to]:
                        cross_rows.append([titles[k], r["site"], titles[to], r["label"], r["text"],
                                           r["heur"] or "", r["line"]] + contexts(k, to, r))
                have = secs[to].get(key)
                if r["sub"] and have:
                    n_sub_checked += 1
                    p = subpath(r["sub"])
                    if p and p[0] not in {h.rsplit("/", 1)[-1] for h in have}:
                        sub_rows.append([titles[k], r["site"], titles[to], r["label"], r["sub"],
                                         r["text"], r["line"]] + contexts(k, to, r))
    write_csv("cross-faults.csv", ["instrument", "site", "cited_instrument", "cited_section",
                                   "reference_text", "attribution", "source_line"] + context_cols, cross_rows)
    write_csv("subdivision-faults.csv", ["instrument", "site", "cited_instrument", "cited_section",
                                         "cited_subdivision", "reference_text", "source_line"] + context_cols, sub_rows)

    # ---- E4 references to laws not in force
    notinforce = collections.Counter()
    citing_status = {"in_force": 0, "unknown": 0}
    nif_rows_c = collections.Counter()
    for k, rec in enumerate(refs):
        source_status = status(k)
        if source_status not in ("", "תקף"):
            continue    # the citing instrument is itself no longer in force
        for r in rec["external"]:
            if r["to"] is not None and r["to"] != k and status(r["to"]) not in ("", "תקף", "טרם נכנס לתוקף"):
                nif_rows_c[(titles[k], titles[r["to"]], status(r["to"]))] += 1
                notinforce[status(r["to"])] += 1
                citing_status["in_force" if source_status else "unknown"] += 1
    nif_rows = [[a, b, c, n] for (a, b, c), n in sorted(nif_rows_c.items(), key=lambda x: -x[1])]
    write_csv("not-in-force-refs.csv", ["instrument", "cited_law", "registry_status", "references"], nif_rows)

    # ---- E5 coverage
    have_ids = {i["knesset_id"] for i in insts if i["knesset_id"]}
    cov_rows = [[x["IsraelLawID"], x["Name"], x["LawValidityDesc"]] for x in laws
                if x["IsraelLawID"] not in have_ids and x["LawValidityDesc"] == "תקף"]
    write_csv("registry-in-force-without-text.csv", ["knesset_id", "name", "status"], cov_rows)
    corpus_status = collections.Counter(status(k) or "no registry entry (secondary legislation and others)" for k in range(len(insts)))

    # ---- counts
    all_secs = [s for i in insts for s in i["sections"]]
    with open(os.path.join(ROOT, "source", "wikisource", "manifest.json"), encoding="utf-8") as f:
        latest = max(page["timestamp"] for page in json.load(f))
    counts = {
        "latest_revision": latest[:10],
        "instruments": len(insts),
        "by_kind": dict(collections.Counter(kindof(i["title"]) for i in insts).most_common()),
        "sections": sum(numbered),
        "unnumbered_items": len(all_secs) - sum(numbered),
        "subdivisions": sum(len(s["subs"]) for s in all_secs if s["label"]),
        "headings": sum(len(i["headings"]) for i in insts),
        "references_marked": sum(len(i["links"]) for i in insts),
        "reference_classes": classes,
        "kernel_proved": {
            "theorems": 2 * len(insts),
            "internal_refs_checked": sum(len(r["internal"]) for r in refs),
            "internal_faults": n_int,
            "internal_refs_in_instruments_without_numbered_sections": n_int_nosec,
            "external_refs_checked": ext_total,
            "external_faults": n_ext,
            "external_fault_classes": dict(ext_class.most_common()),
        },
        "executable": {
            "ambiguous_section_refs": n_ambiguous,
            "duplicate_sections_same_heading": n_dup_body,
            "duplicate_sections_numbering_restarts": n_dup_restart,
            "duplicate_sections_schedules": len(dup_rows) - n_dup_body - n_dup_restart,
            "cross_section_refs": n_cross,
            "cross_section_refs_unchecked_target_unnumbered": n_cross_unchecked,
            "cross_section_faults": len(cross_rows),
            "subdivision_refs_checked": n_sub_checked,
            "subdivision_faults": len(sub_rows),
            "refs_to_laws_not_in_force": sum(notinforce.values()),
            "refs_to_laws_not_in_force_by_source": citing_status,
            "refs_to_laws_not_in_force_by_status": dict(notinforce),
            "pairs_citing_law_not_in_force": len(nif_rows),
        },
        "knesset_registry": {
            "laws": len(laws),
            "by_status": dict(collections.Counter(x["LawValidityDesc"] for x in laws)),
            "in_force_with_text_here": sum(1 for x in laws if x["LawValidityDesc"] == "תקף" and x["IsraelLawID"] in have_ids),
            "in_force_without_text_here": len(cov_rows),
            "corpus_by_registry_status": dict(corpus_status),
        },
    }
    json.dump(counts, open(os.path.join(RES, "counts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(counts, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
