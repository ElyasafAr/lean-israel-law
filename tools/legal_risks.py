"""Replay risk searches against exactly the same drafts as the consequence audit."""
import importlib
import json
import re
import subprocess
from pathlib import Path

from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require

SCANS = ("duties","gaps","cycles","loopholes","facts")


def verify(section, payload, dest, drafts, packets, parsed):
    scan = importlib.import_module("risk_"+section)
    checks = []
    result = scan.run(drafts, packets, parsed, payload, checks)
    require(result["rows"].keys()==drafts.keys(), "Missing rule in "+section)
    body = "\n".join(checks)
    names = set(re.findall(r"(?m)^theorem (\w+)",body))
    for f in result["findings"]:
        require(f["keys"] and set(f["keys"])<=drafts.keys() and f["proofs"] and
                set(f["proofs"])<=names and all(f[x].strip() for x in ("title","titleHe","reason","reasonHe")),
                "Incomplete finding "+str(f["keys"]))
    file = dest/("Risk"+section.capitalize()+".lean")
    code = [(ROOT/"tools/Consequences.lean").read_text(), "namespace LegalRisk"]
    for k in sorted(set(re.findall(r"Draft\.(R\d+L\d+)\.",body))):
        code.extend(compile_rule(k,packets[k],drafts[k]).splitlines()[:2])
        code.append(f"end Draft.{k}")
    code.extend([body,"end LegalRisk","end Consequences"])
    file.write_text("\n".join(code)+"\n",encoding="utf-8")
    result.update(file=file.name,theorems=len(names))
    print(section, result["summary"],len(result["findings"]),len(names),flush=True)
    subprocess.run(["lean","-DwarningAsError=true",str(file)],cwd=ROOT,check=True,timeout=1200)
    return result


def integrate(payload,dest,sections=SCANS):
    dest.mkdir(parents=True,exist_ok=True)
    drafts,packets = read_all()
    require(drafts.keys()==payload["rules"].keys() and all(
        d["when"]==payload["rules"][k]["when"] for k,d in drafts.items()),"Stale triggers")
    parsed = {k:terms(k,d) for k,d in drafts.items()}
    scans = {}
    for section in sections:
        scans[section] = verify(section,payload,dest,drafts,packets,parsed)
    risks = dest/"risks.json"
    risks.write_text(json.dumps(dict(digest=payload["digest"],scans=scans),ensure_ascii=False,separators=(",",":"))+"\n")
    payload["risks"] = {name:{k:v for k,v in scan.items() if k not in ("rows","issues")}
                        for name,scan in scans.items()}
    # Keep full models in risks.json and a compact, per-rule index in the explorer.
    for name,scan in scans.items():
        for key,row in scan["rows"].items():
            data = dict(row)
            if name=="loopholes":
                data["witnesses"] = [{k:v for k,v in w.items() if k!="inputs"} for w in row["witnesses"]]
            if name=="gaps":
                data["hits"] = [{k:v for k,v in w.items() if k!="inputs"} for w in row["hits"]]
            if name=="duties":
                data["proofs"] = sorted({scan["issues"][i]["proof"] for i in row["issues"]})
            if name=="facts":
                data.pop("inputs",None)
            if name=="cycles":
                data.pop("out",None)
            payload["rules"][key].setdefault("risks",{})[name] = data
    return [risks]+[dest/scan["file"] for scan in scans.values()]


if __name__=="__main__":
    import sys
    data = json.loads((ROOT/"site-src/consequences-data.json").read_bytes())
    integrate(data,ROOT/"build/risk-preview",sys.argv[1:] or SCANS)
