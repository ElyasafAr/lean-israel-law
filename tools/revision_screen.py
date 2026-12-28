"""Compare both versions under explicitly recorded, name-and-type input matches."""
from collections import Counter
from hashlib import sha256
import json
import subprocess

from consequence_audit import DIRECTORY
from corpus_interactions import probe
from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require


def restore(drafts, wave):
    added, revised = set(wave["added"]), wave["revised"]
    require(len(added) == len(wave["added"]) == 3024 and len(revised) == 193
            and added.isdisjoint(revised) and added.union(revised) <= drafts.keys(), "Invalid delta")
    old = {k:{**d, **revised.get(k,{})} for k,d in drafts.items() if k not in added}
    require(all(old[k] != drafts[k] for k in revised), "Empty revision")
    digest = sha256(json.dumps(old, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    require(digest == wave["previousDigest"] == "ef525c90eecd75992bffa6e59515a71088396db9cd6593c10778585c74e00a2a",
            "Could not reproduce the published 7,615 drafts")
    return old


def run(dest):
    dest.mkdir(exist_ok=True, parents=True)
    wave = json.loads((DIRECTORY/"wave.json").read_bytes())
    drafts, packets = read_all()
    old = restore(drafts, wave)
    code = ["import Std", "namespace Revision"]
    rows = {}
    for i,key in enumerate(sorted(wave["revised"])):
        versions = {"Prior":old[key], "Current":drafts[key]}
        code.append(f"namespace {key}")
        expressions = {}
        for label, record in versions.items():
            code.append(compile_rule(key, packets[key], record).replace("Draft."+key,"Draft."+label))
            expressions[label] = terms(label, record)
        left, right = old[key]["facts"], drafts[key]["facts"]
        links = [[n,n] for n in sorted(left) if right.get(n) == left[n]]
        models = probe(tuple(versions), versions, expressions, links, i, code)
        lost, gained = models["10"] is not None, models["01"] is not None
        outcome = {(True,True):"both", (True,False):"narrower", (False,True):"broader",
                   (False,False):"equivalent"}[lost,gained]
        rows[key] = dict(proof=i, outcome=outcome, links=links, models=models,
                         removed=sorted(left.keys()-right.keys()), added=sorted(right.keys()-left.keys()))
        code.append(f"end {key}")
    code.append("end Revision")
    path = dest/"Revisions.lean"
    path.write_text("\n".join(code)+"\n",encoding="utf-8")
    summary = Counter(r["outcome"] for r in rows.values())
    print(summary, flush=True)
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=600)
    (dest/"revisions.json").write_text(json.dumps(dict(summary=summary,rules=rows),indent=2)+"\n")


if __name__ == "__main__":
    run(ROOT/"build/revisions")
