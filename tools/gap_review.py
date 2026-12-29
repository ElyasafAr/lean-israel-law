"""Reproduce each original gap and prove the entire intervening silent interval."""
from collections import Counter
import importlib
import json
import re
import subprocess

import z3

from consequence_audit import DIRECTORY
from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require

GROUPS = ("social","road","civil","buildings")
BASELINE = "3a651bc2d4141c63977f22bcf837d887108f9e6f"


def witnesses():
    rows=json.loads((DIRECTORY/"gap-baseline.json").read_bytes())
    require(len(rows)==len({r["proof"] for r in rows})==146,"Duplicate or missing gap")
    require(all((r["values"][2]-r["values"][0]==2)==(i<110) for i,r in enumerate(rows)),
            "Single-unit cases must be reviewed first")
    return rows


def refine(r, parsed, code):
    key,field,inputs=r["key"],r["field"],r["inputs"]
    v,domain,t=parsed[key]
    x=v[field]
    require(inputs.keys()==v.keys()-{field} and z3.is_int(x),"Stale baseline "+key)
    lo,mid,hi=r["values"]
    s=z3.Solver()
    s.set(timeout=10000)
    s.add(*domain,*(v[n]==val for n,val in inputs.items()))
    require(0<=lo<mid<hi and all(s.check(x==n,t==on)==z3.sat
            for n,on in [(lo,True),(mid,False),(hi,True)]),"Cannot replay "+key)
    # Binary search for the nearest true point on each side. No monotonicity
    # assumption about the rule. Each query tests existence on a subinterval.
    def nearest(hit,missing):
        while abs(hit-missing)>1:
            pivot=(hit+missing)//2
            status=s.check(t,x>=min(missing,pivot),x<=max(missing,pivot))
            require(status!=z3.unknown,"Unresolved boundary search")
            if status==z3.sat:
                hit=s.model().eval(x).as_long()
            else:
                missing=pivot
        return hit
    a,b=nearest(lo,mid),nearest(hi,mid)
    require(s.check(t,x>a,x<b)==z3.unsat and s.check(t,x==a)==s.check(t,x==b)==z3.sat,
            "Incomplete interval proof "+key)
    def call(n):
        args=" ".join(str(inputs[f]).lower() if f!=field else str(n) for f in v)
        return f"Draft.{key}.supports {args}"
    name="band_"+r["proof"]
    code.append(f"""theorem {name} :
    {call(a)} = true ∧ {call(b)} = true ∧
    (∀ n : Nat, {a} < n → n < {b} → {call("n")} = false) := by
  refine ⟨by decide +kernel, by decide +kernel, ?_⟩
  intro n lower upper
  simp [Draft.{key}.supports] <;> omega""")
    r.update(bounds=[a,b],band=name)


def verify(rows, dest, groups):
    drafts,packets=read_all()
    parsed={k:terms(k,d) for k,d in drafts.items()}
    code=[]
    for r in rows:
        refine(r,parsed,code)
    print("Gap intervals",len(rows),sum(r["bounds"][1]-r["bounds"][0]==2 for r in rows),flush=True)
    checks={}
    for part in groups:
        extra=importlib.import_module("gap_"+part).append_checks(parsed,code)
        require(not checks.keys() & extra.keys(),"Duplicate scoped check")
        checks.update(extra)
    body="\n".join(code)
    names=set(re.findall(r"(?m)^theorem (\w+)",body))
    require(checks.keys()<={r["proof"] for r in rows} and
            all(refs and set(refs)<=names for refs in checks.values()),"Bad proof reference")
    path = check_lean(body, dest, "GapReview", drafts, packets)
    for r in rows:
        r["checks"]=checks.get(r["proof"],[])
    return path


def check_lean(body, dest, namespace, drafts, packets):
    header=[(ROOT/"tools/Consequences.lean").read_text(),f"namespace {namespace}"]
    for k in sorted(set(re.findall(r"Draft\.(R\d+L\d+)\.",body))):
        header.extend(compile_rule(k,packets[k],drafts[k]).splitlines()[:2])
        header.append(f"end Draft.{k}")
    dest.mkdir(parents=True,exist_ok=True)
    path=dest/f"{namespace}.lean"
    path.write_text("\n".join(header+[body,f"end {namespace}","end Consequences",""]),encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=900)
    return path


def integrate(payload, dest):
    rows = witnesses()
    hits = {(key, h["field"], h["proof"]) for key, rule in payload["rules"].items()
            for h in rule["risks"]["gaps"]["hits"]}
    require(len(hits) == payload["risks"]["gaps"]["summary"]["hits"] == 146 and
            hits == {(r["key"], r["field"], r["proof"]) for r in rows}, "Gap coverage changed")
    notes = {}
    for part in GROUPS:
        batch = json.loads((DIRECTORY/f"gap-{part}.json").read_bytes())
        require(not notes.keys() & batch.keys(), "Duplicate review")
        notes.update(batch)
    require(notes.keys() == {r["proof"] for r in rows}, "Missing or stale review")
    for r in rows:
        note = notes[r["proof"]]
        require(set(note) == {"reason","sources","decision"} and note["reason"].strip()
                and note["decision"] in {"boundary","scope","model","open"}
                and note["sources"] and all(s["title"] and s["note"] and
                s["kind"] in {"case","history","statute","regulation","guidance"} and
                s["url"].startswith(("http://","https://")) for s in note["sources"]),
                "Incomplete review "+r["proof"])
        r.update(note)
    path = verify(rows, dest, GROUPS)
    data = dict(baseline=BASELINE, digest=payload["digest"], rows=rows,
                counts=Counter(r["decision"] for r in rows),
                single=sum(b-a==2 for a,b in (r["bounds"] for r in rows)),
                supplemental=sum(bool(r["checks"]) for r in rows),
                controls=len({c for r in rows for c in r["checks"]}))
    from deep_review import follow_up
    followup_files = follow_up(data, dest)
    payload["gapReview"] = data
    report = dest/"gap-review.json"
    report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return [path, report, *followup_files]


if __name__=="__main__":
    import sys
    rows=witnesses()
    out=ROOT/"build/interval-preview"
    verify(rows,out,sys.argv[1:])
    (out/"bands.json").write_text(json.dumps(rows))
