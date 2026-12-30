#!/usr/bin/env python3
"""Render README.md and the bilingual site. Use --readme-only or --ui-only in a fresh clone."""
import argparse
import csv
import hashlib
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from proof_inputs import record_matches, shards
from refs import check_alignment
from validation import progress
from model_index import models, search_models
import definitions
import law_areas
import search_index

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
BUILD = ROOT / "build"
SITE = ROOT / "docs"
SRC = ROOT / "site-src"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


CATEGORIES = read_json(ROOT / "tools/finding_categories.json")


def report_guide():
    return "\n".join(
        f'| [{c["label"][1]}](results/{c["csv"]}) | {c.get("csv_unit", c["unit"])[1]} | {c["method"][1]} |'
        for c in CATEGORIES.values())


def rows(name):
    with (RES / name).open(encoding="utf-8", newline="") as f:
        r = list(csv.reader(f))
    return {"head": r[0], "rows": r[1:], "total": len(r) - 1}


def verify_rule_tables(tables):
    """Check the serialized answers against the functions, including their input ordering."""
    statements = ["import IlLaw.Rules", "open IlLaw.Rules"]

    def check(expression, value):
        if type(value) is not int or value < 0:
            raise ValueError(f"Expected a natural number for {expression}")
        statements.append(f"example : {expression} = {value} := by decide +kernel")

    flags = ("false", "true")
    for n in range(31):
        for option, flag in enumerate(flags):
            check(f"childAllowance {n} {flag}", tables["children"][n][option])
    for years in range(26):
        check(f"seniorityPct {years}", tables["pension"][years])
    for i, first in enumerate(flags):
        quarters, credit = tables["tax"][i]
        check(f"residentQuarters {first}", quarters)
        check(f"annualCredit {first}", credit)
        for j, second in enumerate(flags):
            for n in range(3):
                amount = tables["support"][i][j][n]
                check(f"coupleSupport {first} {second} {n}", amount)
                if first == second:
                    check(f"coupleRate {first} {n}", amount)
    proof = "\n".join(statements) + "\n"
    subprocess.run(["lake", "env", "lean", "--stdin"], cwd=ROOT,
                   input=proof, text=True, check=True)
    return proof


def rule_data():
    subprocess.run(["lake", "build", "IlLaw.Rules"], cwd=ROOT, check=True)
    raw = subprocess.check_output(["lake", "env", "lean", "--run", "tools/ExportRules.lean"],
                                  cwd=ROOT, text=True)
    tables = json.loads(raw)
    return json.dumps(tables, separators=(",", ":")), verify_rule_tables(tables)


def findings(counts, verified):
    # external faults, grouped by the cited name
    ext = rows("external-faults.csv")
    grouped = {}
    for r in ext["rows"]:
        g = grouped.setdefault((r[2], r[3]), [0, set()])
        g[0] += 1
        g[1].add(r[0])
    ext_grouped = sorted(([n, c, v[0], len(v[1])] for (n, c), v in grouped.items()), key=lambda x: -x[2])

    duplicates = rows("duplicates.csv")
    duplicates["rows"] = [r for r in duplicates["rows"] if r[1] == "body" and r[4] == "same heading"]
    duplicates["total"] = len(duplicates["rows"])
    return {
        "counts": counts,
        "verified": verified,
        "internal": rows("internal-faults.csv"),
        "cross": rows("cross-faults.csv"),
        "ambiguous": rows("ambiguous-sections.csv"),
        "subdivision": rows("subdivision-faults.csv"),
        "duplicates": duplicates,
        "notinforce": rows("not-in-force-refs.csv"),
        "coverage": rows("registry-in-force-without-text.csv"),
        "external": {"head": ["cited_name", "class", "references", "citing_instruments"],
                     "rows": ext_grouped, "total": len(ext_grouped)},
    }


def law_rows():
    insts = read_json(BUILD / "instruments.json")
    refs = read_json(BUILD / "refs.json")
    lean = read_json(BUILD / "lean-faults.json")
    check_alignment(insts, refs)
    laws = []
    for k, (i, rec) in enumerate(zip(insts, refs["refs"])):
        f = lean[str(i["pageid"])]
        laws.append([refs["titles"][k], i["title"], i["knesset_id"] or 0,
                     sum(1 for s in i["sections"] if s["label"]),
                     len(rec["internal"]) + len(rec["external"]),
                     len(f["internal"]), len(f["external"])])
    return laws


def check_totals(laws, counts):
    k = counts["kernel_proved"]
    expected = (counts["instruments"], counts["sections"],
                k["internal_refs_checked"] + k["external_refs_checked"],
                k["internal_faults"] + k["internal_refs_in_instruments_without_numbered_sections"],
                k["external_faults"])
    actual = (len(laws), *(sum(row[i] for row in laws) for i in range(3, 7)))
    if actual != expected:
        raise ValueError("Legislation table disagrees with results/counts.json. Rebuild the corpus.")


def render(text, counts, special):
    def fill(m):
        key = m.group(1)
        if key in special:
            return special[key]
        v = counts
        for part in key.split("."):
            v = v[part]
        return f"{v:,}"
    return re.sub(r"\{\{([^{}]+)\}\}", fill, text)


def lawyer_site(out):
    """Build the public Pages client from the same templates used on Railway."""
    source = ROOT / "intake/static"
    dest = out / "legal"
    for name, output in (("legal", "index"), ("overlay", "overlay")):
        html = (source / f"{name}.html").read_text(encoding="utf-8")
        html = html.replace('<title>', """<meta http-equiv="Content-Security-Policy" content="default-src 'self'; connect-src https://volunteer-production-9d45eae4.up.railway.app; base-uri 'none'; object-src 'none'; form-action 'none'">
<script defer src="/pages.js"></script>
<title>""")
        html = html.replace('<div class="brand">', '<a href="../" class="brand">').replace(
            '<bdi>Lean Israel Law</bdi></div>', '<bdi>Lean Israel Law</bdi></a>')
        html = html.replace('src="/mark.svg"', 'src="../mark.svg"')
        html = html.replace('</main>', '<footer><a id="direct" target="_blank" rel="noopener noreferrer"></a></footer>\n</main>')
        for asset in re.findall(r'(?:src|href)="/([a-z]+\.(?:js|css))"', html):
            if asset != "pages.js":
                content = (source / asset).read_text(encoding="utf-8")
                content = content.replace("url(/", "url(../fonts/")
                for quote in ('"', "'"):
                    content = content.replace(quote + "/legal?", quote + "./?")
                    content = content.replace(quote + "/legal/overlay?", quote + "overlay.html?")
                (dest / asset).write_text(content, encoding="utf-8")
            version = hashlib.sha256((dest / asset).read_bytes()).hexdigest()[:10]
            html = html.replace(f'"/{asset}"', f'"{asset}?v={version}"')
        (dest / f"{output}.html").write_text(html, encoding="utf-8")


def write_site(out, counts, special, verified, laws):
    rules, proofs = rule_data()
    data = findings(counts, verified)
    shutil.copytree(SRC, out, ignore=shutil.ignore_patterns("layout.html", "task-controls.html"))
    catalog = json.dumps(CATEGORIES, ensure_ascii=False, separators=(",", ":"))
    browse = out / "browse.js"
    browse.write_text(f"window.FINDING_CATEGORIES = {catalog};\n" + browse.read_text(encoding="utf-8"),
                      encoding="utf-8")
    lawyer_site(out)
    (out / ".nojekyll").touch()
    (out / "data").mkdir()
    (out / "data/CalculatorChecks.lean").write_text(proofs, encoding="utf-8")
    (out / "data/results.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (out / "data/laws.json").write_text(json.dumps(laws, ensure_ascii=False), encoding="utf-8")

    k = counts["kernel_proved"]
    he = {"same name as a corpus instrument, different year": "אותו שם כמו דבר חקיקה במאגר, שנה אחרת",
          "short name, not resolved": "שם מקוצר שלא פוענח",
          "full citation, instrument not in the corpus": "ציטוט מלא ללא התאמה במאגר",
          "name fits more than one corpus instrument": "השם מתאים ליותר מדבר חקיקה אחד",
          "in the Knesset registry, no text in the corpus": "התאמת שם במאגר הכנסת בלבד"}
    en = {"full citation, instrument not in the corpus": "Full citation without a title match",
          "in the Knesset registry, no text in the corpus": "Registry name match only"}
    ext_rows = "\n  ".join(
        f'<tr class="sub"><td data-en="{en.get(c, c)}">{he.get(c, c)}</td><td class="n">{n:,}</td></tr>'
        for c, n in k["external_fault_classes"].items())
    registry = counts["knesset_registry"]
    coverage = 100 * registry["in_force_with_text_here"] / registry["by_status"]["תקף"]
    assets = hashlib.sha256()
    for name in ("style.css", "app.js", "browse.js", "hebrew-spelling.js", "rules.css", "rules.js", "review.js", "review.css"):
        assets.update((out / name).read_bytes())
    reviews = read_json(ROOT / "blocks/reviews.json")
    for contribution in reviews["accepted"]:
        if contribution.get("automated") and (contribution["resolved"] or not contribution["ai"]):
            raise ValueError("AI-only evidence cannot resolve a human review question")
    review_data = json.dumps(reviews, ensure_ascii=False).replace("<", "\\u003c")
    assets.update(review_data.encode("utf-8"))
    defined = read_json(SITE / "data/definitions/manifest.json")
    toolchain = (ROOT / "lean-toolchain").read_text(encoding="utf-8").strip()
    special.update({
        "brief_version": hashlib.sha256(b"".join((SRC / name).read_bytes() for name in
            ("brief.css", "bills.js", "claims.js", "pension-links.js", "pension-model.js"))).hexdigest()[:10],
        "impact_version": hashlib.sha256(b"".join((SRC / name).read_bytes() for name in
            ("impact.js", "impact.css", "pension-model.js", "pension-links.js"))).hexdigest()[:10],
        "translation_version": hashlib.sha256(b"".join((SRC / name).read_bytes() for name in
            ("translation.js","translation.css","translation-data.json","translation-evidence.zip"))).hexdigest()[:10],
        "consequences_version": hashlib.sha256(b"".join((SRC / name).read_bytes() for name in
            ("consequences.js", "consequences.css", "consequences-data.json", "consequences-evidence.zip"))).hexdigest()[:10],
        "discovery_version": hashlib.sha256(b"".join((SRC / name).read_bytes() for name in
            ("discovery.js", "discovery.css", "discovery-data.json", "discovery-evidence.zip"))).hexdigest()[:10],
        "definitions_version": hashlib.sha256(b"".join(
            [(SRC / name).read_bytes() for name in ("definitions.js", "definitions-core.js", "definitions.css")] +
            [(SITE / "data/definitions/manifest.json").read_bytes()])).hexdigest()[:10],
        "definition_count": f'{defined["definitions"]:,}',
        "definition_laws": f'{defined["instruments_with_definitions"]:,}',
        "definition_missed": f'{defined["skipped"].get("marked line without a recognized pattern", 0):,}',
        "title_groups": f'{data["external"]["total"]:,}',
        "review_data": review_data,
        "task_controls": (SRC / "task-controls.html").read_text(encoding="utf-8").strip(),
        "lean_version": escape(toolchain.removeprefix("leanprover/lean4:v")),
        "validation": progress(laws),
        "pension_catalog": json.dumps(read_json(SRC / "api/v1/pensions.json"),
                                      separators=(",", ":")).replace("<", "\\u003c"),
        "models": json.dumps(search_models(laws, SRC, models()), ensure_ascii=False,
                             separators=(",", ":")).replace("<", "\\u003c"),
        "rules_data": rules,
        "assets": assets.hexdigest()[:10],
        "coverage": f"{coverage:.1f}%",
        "external_classes": ext_rows,
        "badge": (
            '<a class="verification" href="https://github.com/matanpaul/lean-israel-law/blob/main/results/build-log.txt">'
            f'<span class="badge" data-en="Recorded run passed all {special["shards"]} proof files">בריצה המתועדת עברו כל {special["shards"]} קובצי ההוכחות</span>'
            '<svg class="small" aria-hidden="true"><use href="#out"/></svg></a>'
            if verified else
            '<span class="badge warn" data-en="Proof run unconfirmed">ריצת ההוכחות טרם אומתה</span>'
        ),
    })

    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    for path in out.glob("*.html"):
        page = path.stem
        content = path.read_text(encoding="utf-8")
        special["title"] = {"index": "", "claims": "Claim verification · ", "bills": "Legislative impact · ", "impact": "Pension simulator · ", "findings": "Findings · ", "laws": "Legislation · ", "definitions": "Definitions · ",
                            "translation": "Hebrew to Lean · ", "consequences": "Consequences and priorities · ", "discovery": "Z3 rule discovery · ", "review": "Review · ", "rules": "Calculators · "}[page] + "Lean Israel Law"
        special["page_css"] = (f'<link rel="stylesheet" href="{page}.css?v={special["assets"]}">'
                               if page in ("rules", "review") else "")
        if page in ("bills", "claims"):
            special["page_css"] = f'<link rel="stylesheet" href="brief.css?v={special["brief_version"]}">'
        if page == "definitions":
            special["page_css"] = f'<link rel="stylesheet" href="definitions.css?v={special["definitions_version"]}">'
        if page == "translation":
            special["page_css"] = f'<link rel="stylesheet" href="translation.css?v={special["translation_version"]}">'
        if page == "consequences":
            special["page_css"] = f'<link rel="stylesheet" href="consequences.css?v={special["consequences_version"]}">'
        if page == "discovery":
            special["page_css"] = f'<link rel="stylesheet" href="discovery.css?v={special["discovery_version"]}">'
        if page == "impact":
            special["page_css"] = f'<link rel="stylesheet" href="impact.css?v={special["impact_version"]}">'
        html = layout.replace("{{content}}", content).replace("{{page}}", page)
        html = html.replace(f'<a href="{path.name}" data-nav', f'<a href="{path.name}" aria-current="page" data-nav')
        path.write_text(render(html, counts, special), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--readme-only", action="store_true", help="Render only README.md with Python")
    modes.add_argument("--ui-only", action="store_true", help="Reuse the committed legislation table")
    args = parser.parse_args()
    counts = read_json(RES / "counts.json")
    log = RES / "build-log.txt"
    verified = record_matches(log.read_text(encoding="utf-8")) if log.exists() else False
    k = counts["kernel_proved"]
    special = {
        "shards": str(len(shards())),
        "proof_status": ("The recorded run matches the reference proof inputs in this checkout."
                         if verified else "**No matching proof record. Treat the reference results as unverified.**"),
        "refs_checked": f'{k["internal_refs_checked"] + k["external_refs_checked"]:,}',
        "report_guide": report_guide(),
        "dump_date": counts["latest_revision"],
    }
    template = (ROOT / "tools/README.template.md").read_text(encoding="utf-8")
    readme = render(template, counts, special)
    if not args.readme_only:
        if not args.ui_only and not (BUILD / "instruments.json").exists():
            parser.error("Missing corpus build. Use --ui-only to rebuild from the committed snapshot.")
        laws = read_json(SITE / "data/laws.json") if args.ui_only else law_rows()
        check_totals(laws, counts)
        # Finish all checks and rendering before replacing the published files.
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            out = Path(tmp) / "docs"
            write_site(out, counts, special, verified, laws)
            index = out / "data/search"
            if args.ui_only:
                shutil.copytree(SITE / "data/search", index)
            else:
                search_index.build(laws, index)
            search_index.validate(laws, index)
            revisions = read_json(index / "manifest.json")["revisions"]
            (out / "data/areas.json").write_text(
                json.dumps(law_areas.build(laws, revisions=revisions), ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8")
            # tools/definitions.py writes these from the raw pages. Never reuse them for another catalog.
            shutil.copytree(SITE / "data/definitions", out / "data/definitions")
            definitions.validate(laws, revisions, out / "data/definitions")
            from finding_evidence import write_pages
            write_pages(ROOT, out / "data")
            previous = Path(tmp) / "previous"
            if SITE.exists():
                SITE.rename(previous)
            try:
                out.rename(SITE)
            except OSError:
                if previous.exists():
                    previous.rename(SITE)
                raise
        print(f"Site written to {SITE}")
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    print(f"README written. Matching reference proof record: {verified}")


if __name__ == "__main__":
    main()
