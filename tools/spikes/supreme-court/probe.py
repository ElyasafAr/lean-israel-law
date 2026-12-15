"""Run with python probe.py path/to/cases.parquet path/to/lean-israel-law"""

import json
import re
import sys
from collections import Counter
from datetime import datetime
import duckdb
from pathlib import Path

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
[j] = query(
    """select FileName,document_hash,Pages,VerdictDt,meta_verdict_dt,text
 from docs where CaseDesc=? and Type='פסק-דין'""",
    docket,
)
aliases = query(
    "select distinct CaseDesc from docs where document_hash=? order by CaseDesc",
    j["document_hash"],
)
body = j.pop("text")
date = re.search(
    r"ניתן היום.{0,100}?([0-9]{1,2}\.[0-9]{1,2}\.20\d\d)", body[-2500:], re.S
)
j["printed_date"] = datetime.strptime(date[1], "%d.%m.%Y").date().isoformat()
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
assert len(aliases) == 15 and len(hits) == 57
assert sum(row["records"] for row in types) == 25
assert j["printed_date"] == "2021-07-08" and j["Pages"] == 201
assert {"1", "4", "7"} <= {h["section"] for h in hits}
assert all(body[h["start"] : h["end"]] == h["match"] for h in hits)
out = dict(
    stats=stats,
    docket=docket,
    types=types,
    judgment=j,
    linked_dockets=aliases,
    law_id=law["id"],
    mentions=Counter(h["section"] for h in hits),
    candidates=hits,
)
print(
    {k: v for k, v in out.items() if k not in ("candidates", "linked_dockets")},
    len(aliases),
)
Path("results.json").write_text(
    json.dumps(out, ensure_ascii=False, default=str, indent=2)
)
