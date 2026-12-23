"""Differential checks of the pinned source → draft → Lean and Z3 pipeline."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import z3
from consequence_audit import DIRECTORY, SOURCE_COMMIT, read_catalog, constructor
from interaction_screen import read_all
from rule_drafts import compile_rule, expression
import translation_reference as reference
from validation import ROOT, require

DEST = ROOT / "build/translation"
INPUTS = ROOT / "contributions/translation"


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")


def literal(value):
    require(type(value) in (bool,int) and int(value) >= 0, "Invalid literal")
    return str(value).lower()


def instantiate(prop, args):
    return re.sub(r"\bf(\d+)\b", lambda m: args[int(m[1])], prop)


def proof(key, packet, draft, result, effects):
    facts = draft["facts"]
    params = " ".join(f"(f{i} : {kind})" for i,kind in enumerate(facts.values()))
    args = " ".join(f"f{i}" for i in range(len(facts)))
    lines = [compile_rule(key,packet,draft), f"namespace Draft.{key}"]
    for field in ("when", "requires"):
        spec = reference.lean(draft[field], facts)
        target = f"supports {args}" if field == "when" else "decide " + expression(draft[field],facts)[0]
        involved = set(re.findall(r"\bf[0-9]+\b",spec))
        bind = " ".join(f"(f{i} : {kind})" for i,kind in enumerate(facts.values()) if f"f{i}" in involved)
        lines.append(f"theorem reference_{field} {bind} : {target} = decide {spec} := by rfl")
    for i,case in enumerate(result["probes"]):
        args = " ".join(literal(case["input"][n]) for n in facts)
        lines.append(f"theorem probe{i} : supports {args} = {literal(case['supports'])} := by decide +kernel")
    for i,case in enumerate(result["gaps"] or [result["witness"]]):
        args = [literal(case["input"][n]) for n in facts]
        spec = reference.lean(case["when"],facts)
        prop = expression(case["when"],facts)[0]
        require(case["mutant"] != case["supports"], "Indistinguishable witness")
        lines.append(f"theorem edited{i} {params} : decide {prop} = decide {spec} := by rfl")
        lines.append(f"theorem difference{i} : supports {' '.join(args)} = {literal(case['supports'])} ∧ "
                     f"decide {instantiate(prop,args)} = {literal(case['mutant'])} := by decide +kernel")
    lines.append(f"end Draft.{key}")
    args = " ".join(f"f{i}" for i in range(len(facts)))
    for e in effects:
        lines.append(constructor(e,draft))
        spec = reference.lean(draft["when"], facts)
        lines.append(f'theorem map_{e.name} {params} : {e.name} {args} = '
                     f'⟨"{e.atom}", .{e.mode}, decide {spec}⟩ := by rfl')

    return "\n".join(lines)


def source_location(key, draft, packet, pages):
    rev, start = key[1:].split("L")
    if rev not in pages:
        b = (ROOT / "contributions/sources" / (rev+".txt")).read_bytes()
        pages[rev] = (sha256(b).hexdigest(), b.decode().splitlines())
    digest, lines = pages[rev]
    require(draft["source"] == key+":"+digest, "Stale source fingerprint")
    section = packet["text"]
    segment = lines[int(start)-1:int(start)+section.count("\n")]
    require("\n".join(segment) == section, f"Section drift at {key}")
    require(lines[int(start)-1].startswith("@"), "Expected numbered section")
    quote = draft["quote"]
    offset = section.index(quote)
    first = int(start) + section[:offset].count("\n")
    last = first + quote.count("\n")
    require(quote in "\n".join(lines[first-1:last]), f"Quote range error {key}")
    # Distinguish an excerpt from a whole provision. A marker is a review cue only.
    tail = section[offset+len(quote):].split("\n",1)[0]
    boundary = re.match(r"^[ ,.;׃:–-]*(אלא אם|זולת אם|ואולם|אולם|ובלבד|למעט|פרט ל|בתנאי|כל עוד|בכפוף)",tail)
    return dict(first=first,last=last,occurrences=section.count(quote),
                continuation=tail if boundary else "", section=packet["label"],title=packet["title"])


def verify(path):
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=600)
    print(path.name, "checked", flush=True)


def run():
    drafts,packets = read_all()
    digest = sha256(json.dumps(drafts,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(digest == (DIRECTORY/"snapshot.sha256").read_text().strip(), "Unreviewed input snapshot")
    entries,_,_ = read_catalog(drafts)
    catalogue = {key:[] for key in drafts}
    for e in entries:
        catalogue[e.key].append(e)
    DEST.mkdir(parents=True,exist_ok=True)
    rows, pages, paths = {}, {}, []
    base = Path(__file__).with_name("Consequences.lean").read_text(encoding="utf-8") + "\nend Consequences\nopen Consequences\n"
    lines = []
    stats = Counter()
    for i,(key,d) in enumerate(drafts.items()):
        packet = packets[key]
        location = source_location(key,d,packet,pages)
        result = reference.analyze(d)
        part = f"Translation{i//270+1:02d}.lean"
        rows[key] = dict(**location, **result, file=part, conclusions=[[e.mode,e.atom] for e in catalogue[key]])
        lines.append(proof(key,packet,d,result,catalogue[key]))
        stats.update({k:result[k] for k in ("examples","mutations","detected","equivalent","missed")})
        stats.update(rules=1, expressions=2, probes=len(result["probes"]), gapRules=int(result["missed"]>0),
                     effects=len(catalogue[key]), continuations=int(bool(location["continuation"])),
                     compound=int(len(catalogue[key])>1), differences=max(1,result["missed"]))
        if (i+1)%270==0 or i+1==len(drafts):
            path = DEST / part
            path.write_text(base+"\n".join(lines)+"\n",encoding="utf-8")
            paths.append(path)
            print("Generated",part,flush=True)
            lines = []
    stats.update(revisions=len(pages))
    print(stats,flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(verify,paths))
    save(DEST/"verified.json",dict(stats=stats, rules=rows, digest=digest, revision=SOURCE_COMMIT,
        lean=(ROOT/"lean-toolchain").read_text().strip(), z3=z3.get_version_string(),
        proofs={p.name:sha256(p.read_bytes()).hexdigest() for p in paths}))


if __name__ == "__main__":
    run()
