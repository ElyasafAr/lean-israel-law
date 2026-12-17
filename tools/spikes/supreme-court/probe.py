"""Run with python probe.py path/to/cases.parquet path/to/lean-israel-law"""

import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# Frozen from the pinned archive and judgment documented in README.md.
EXPECTED_STATS = {
    "records": 751194,
    "docket_labels": 235271,
    "hashes": 733617,
    "judgments": 84339,
    "date_before_docket_year": 115,
}
EXPECTED_MENTIONS = {"1": 18, "3": 1, "4": 18, "6": 4, "7": 14, "10": 1, "11": 1}
SPAN_SHA256 = "91ce3b571ce36818160ba41270573304edf45cf4b009b5de272c24a0520d7e31"
DOCKET_SHA256 = "f15f1cb4376df95362cfedd710bc863c3b6f92dd51f85623706acb45dad3bdc8"


def fingerprint(rows):
    data = json.dumps(rows, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def find_hits(body, sections):
    pattern = r"סעיף\s+(\d{1,2})(\([א-ת]\))?\s+לחוק(?:[\s־-]+יסוד\s*:?)?\s+הלאום(?![א-ת])"
    hits = []
    for m in re.finditer(pattern, body):
        if m[1] in sections:
            hits.append(
                dict(
                    section=m[1],
                    label=sections[m[1]],
                    subsection=m[2],
                    start=m.start(),
                    end=m.end(),
                    match=m[0],
                    status="needs_review",
                )
            )
    return hits


def check_mentions(body, hits):
    mentions = Counter(h["section"] for h in hits)
    if mentions != EXPECTED_MENTIONS:
        raise ValueError(f"Unexpected section counts: {dict(mentions)}")
    spans = [[h["section"], h["subsection"], h["start"], h["end"]] for h in hits]
    if fingerprint(spans) != SPAN_SHA256:
        raise ValueError("Citation locations or subsections differ from the pinned judgment")
    if any(body[h["start"] : h["end"]] != h["match"] for h in hits):
        raise ValueError("Citation text does not match the original span")
    return mentions


def check_archive(stats, types):
    if stats != EXPECTED_STATS:
        raise ValueError(f"Unexpected archive counts: {stats}")
    if {row["Type"]: row["records"] for row in types} != {"החלטה": 24, "פסק-דין": 1}:
        raise ValueError(f"Unexpected lead docket records: {types}")


def check_dockets(aliases):
    labels = sorted(a["CaseDesc"] for a in aliases)
    if len(labels) != 15 or fingerprint(labels) != DOCKET_SHA256:
        raise ValueError("Linked dockets differ from the pinned judgment")


def main():
    import duckdb

    db = duckdb.connect(config={"threads": 2, "memory_limit": "2GB"})
    db.read_parquet(sys.argv[1]).create_view("docs")
    law = json.loads((Path(sys.argv[2]) / "blocks/validation/2073986.json").read_text())
    sections = {s["id"]: s["label"][0] for s in law["sections"]}

    def query(sql, *args):
        res = db.execute(sql, args)
        return [dict(zip([d[0] for d in res.description], row)) for row in res.fetchall()]

    stats = query("""select count(*) as records,count(distinct CaseDesc) as docket_labels,
    count(distinct document_hash) as hashes, count(*) filter(where Type='פסק-דין') as judgments,
    count(*) filter(where year(try_cast(meta_verdict_dt as date))<Year) as date_before_docket_year
    from docs""")[0]
    docket = 'בג"ץ 5555/18'
    types = query(
        "select Type,count(*) as records from docs where CaseDesc=? group by Type order by Type",
        docket,
    )
    check_archive(stats, types)
    [j] = query(
        """select FileName,document_hash,Pages,VerdictDt,meta_verdict_dt,text
        from docs where CaseDesc=? and Type='פסק-דין'""",
        docket,
    )
    aliases = query(
        "select distinct CaseDesc from docs where document_hash=? order by CaseDesc",
        j["document_hash"],
    )
    check_dockets(aliases)
    body = j.pop("text")
    date = re.search(
        r"ניתן היום.{0,100}?([0-9]{1,2}\.[0-9]{1,2}\.20\d\d)", body[-2500:], re.S
    )
    if date is None:
        raise ValueError("Missing printed judgment date")
    j["printed_date"] = datetime.strptime(date[1], "%d.%m.%Y").date().isoformat()
    if j["printed_date"] != "2021-07-08" or j["Pages"] != 201:
        raise ValueError("Unexpected printed date or page count")
    hits = find_hits(body, sections)
    out = dict(
        stats=stats,
        docket=docket,
        types=types,
        judgment=j,
        linked_dockets=aliases,
        law_id=law["id"],
        mentions=check_mentions(body, hits),
        candidates=hits,
    )
    print(
        {k: v for k, v in out.items() if k not in ("candidates", "linked_dockets")},
        len(aliases),
    )
    Path("results.json").write_text(
        json.dumps(out, ensure_ascii=False, default=str, indent=2)
    )


if __name__ == "__main__":
    main()
