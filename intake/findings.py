"""Resolve only published evidence IDs. Browsers cannot specify issue targets or source metadata."""
from functools import cache
import json
import re

from . import ROOT


@cache
def catalog():
    data = ROOT / "docs/data"
    reports = json.loads((data / "results.json").read_text(encoding="utf-8"))
    categories = json.loads((ROOT / "tools/finding_categories.json").read_text(encoding="utf-8"))
    result = {}
    for kind, report in reports.items():
        if not isinstance(report, dict) or "rows" not in report:
            continue
        category = categories[kind]
        page = index = 0
        while index < report["total"]:
            part = data / "evidence" / f"{kind}-{page}.json"
            meta = json.loads(part.read_text(encoding="utf-8"))
            if (meta["version"] != 1 or meta["type"] != kind or meta["page"] != page
                    or meta["snapshot"] != reports["counts"]["latest_revision"] or not meta["groups"]):
                raise ValueError("Wrong evidence page")
            page += 1
            for group in meta["groups"]:
                row = dict(zip(report["head"], report["rows"][index], strict=True))
                index += 1
                if len(group) != (row["references"] if kind == "external" else 1):
                    raise ValueError("Incomplete citation group")
                for item in group:
                    key = item["id"]
                    if (not re.fullmatch("[a-f0-9]{64}", key) or key in result
                            or ("instrument" in row and row["instrument"] != item["instrument"])
                            or ("cited_name" in row and row["cited_name"] != item["citation"])):
                        raise ValueError("Invalid evidence binding")
                    result[key] = dict(item, type=kind, label=category["label"], row=row,
                                       title=item["instrument"] or row["name"], csv=category["csv"],
                                       commit=meta["csv_commit"] or "main", snapshot=meta["snapshot"])
        if index != report["total"] or index != len(report["rows"]):
            raise ValueError("Wrong evidence count")
    return result


def marker(job, version):
    return f"<!-- finding-review:{job['id']}:{version} -->"


def quoted(value):
    # Only literal, indented code. No volunteer-supplied Markdown, mentions or images.
    return "\n".join("    " + line for line in value.splitlines())


def message(job, repo):
    """Append corrections as comments so the original review remains visible."""
    f, report, version = job["finding"], job["report"], job["version"]
    parts = [marker(job, version)]
    if version == 1:
        url = f"https://github.com/{repo}/blob/{f['commit']}/results/{f['csv']}#L{f['line']}"
        parts += ["Volunteer evidence for human review. No legal conclusion has been recorded.",
                  f"**{f['label'][1]}** · {f['snapshot']} · [CSV line {f['line']}]({url})",
                  f"Finding ID: {f['id']}"]
        if f["revision"]:
            parts.append(f"https://he.wikisource.org/w/index.php?oldid={f['revision']}")
        fields = dict(f["row"], **{k: f[k] for k in ("instrument", "site", "source_line", "citation",
                                                     "candidates", "result", "explanation") if f[k]})
        parts.append(quoted("\n".join(f"{k}: {v}" for k, v in fields.items())))
        if job["credit"]:
            parts.extend(["Public credit requested (self-reported)", quoted(job["credit"])])
    else:
        parts.append(f"**Updated volunteer report · revision {version}**")
    parts.extend(["**What I checked**", quoted(report["text"]), "**Source**", quoted(report["source"])])
    return "\n\n".join(parts)
