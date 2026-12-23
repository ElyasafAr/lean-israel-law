"""Build the translation review only after replaying the full compiler audit."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import z3
from consequence_audit import Effect, constructor, SOURCE_COMMIT
from discovery_solver import translate
from interaction_screen import read_all
from rule_drafts import compile_rule, expression
from translation_audit import DEST, INPUTS, literal, save, verify, run
from translation_numbers import scan
import translation_reference as reference
from validation import ROOT, require

SITE = ROOT / "site-src"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_screen(drafts, packets):
    """Literal review cues. A reference can point to a different subsection or instrument."""
    pages = {}
    patterns = {
        "negative": r"\b(?:ו?לא|אין|אינ[הוםן]|אסור|י?אסר|בלא|ללא|שלא)\b",
        "exception": r"\b(?:אלא אם|זולת אם|למעט|לא יחולו?|לא תחול|על אף האמור|להוציא|בכפוף|ובלבד)\b",
        "enumeration": r"^:+\s*\([א-ת\d]{1,3}\)",
        "alternative": r"\bאו\b",
        "conjunction": r"\b(?:וכן|ו?גם)\b|\sו[א-ת]{2}",
    }
    for key,draft in drafts.items():
        rev = key[1:].split("L")[0]
        if rev not in pages:
            lines = (ROOT/"contributions/sources"/(rev+".txt")).read_text().splitlines()
            pages[rev] = [(n,t) for n,t in enumerate(lines,1)
                          if re.search("לא יחול|לא תחול|על אף האמור",t)]
        p = packets[key]
        start, text = p["line"], p["text"]
        end = start + text.count("\n")
        label = re.compile(r"(?:סעי(?:ף|פים)|תקנ(?:ה|ות)|תת.סעיף|פרט)\s*"+re.escape(p["label"])+r"(?=\W|$)")
        refs = [n for n,t in pages[rev] if not start<=n<=end and label.search(t)]
        flags = [name for name,pat in patterns.items() if re.search(pat,text,re.M)]
        yield key, dict(cues=flags, references=refs, numbers=scan(key,draft))


def check_reading(item, drafts, rows, lines):
    key = item["key"]
    d = drafts[key]
    case = item["inputs"]
    extra = item["extraFacts"]
    facts = {**d["facts"], **extra}
    require(d["facts"].keys() == case.keys() and not set(case).intersection(extra), key)
    require(all(re.fullmatch("[a-z][a-zA-Z0-9_]*",n) and t in ("Nat","Bool") for n,t in extra.items()), key)
    require(item["sources"] and all(s["url"].startswith("https://") for s in item["sources"]),key)
    rev = item.get("revision",key[1:].split("L")[0])
    a,b = item["source_lines"]
    page = (ROOT/"contributions/sources"/(rev+".txt")).read_text().splitlines()
    require(1 <= a <= b <= len(page), "Bad passage range")
    item["scopeQuote"] = "\n".join(page[a-1:b])
    item["revision"] = rev
    spec = item["refined"]
    prop,used = expression(spec,facts)
    require(set(facts)==used, "Missing fact in reading")
    args = {n:f"f{i}" for i,n in enumerate(facts)}
    params = " ".join(f"({args[n]} : {t})" for n,t in facts.items())
    old = f"Draft.{key}.supports"
    local = old+" "+" ".join(args[n] for n in d["facts"])
    edited = "reviewed "+" ".join(args.values())
    lines.extend([f"namespace Check.{key}",f"def reviewed {params} : Bool := decide {prop}",
                  f"theorem reference {params} : {edited} = decide {reference.lean(spec,facts)} := by rfl"])
    z = {n:(z3.Bool if t=="Bool" else z3.Int)(n) for n,t in facts.items()}
    solver = z3.Solver()
    solver.set(timeout=10000)
    solver.add(*(v>=0 for v in z.values() if z3.is_int(v)))
    left, right = translate(d["when"],d["facts"],z), translate(spec,facts,z)
    other = item.get("other")
    if other:
        sibling = drafts[other]
        require(extra==sibling["facts"], "Exclusion schema drift")
        guard = f"Draft.{other}.supports "+" ".join(args[n] for n in sibling["facts"])
        require(solver.check(right != z3.And(left,z3.Not(translate(sibling["when"],extra,z)))) == z3.unsat,
                "Cross-reference differs")
        lines.append(f"theorem linked {params} : {edited} = ({local} && !({guard})) := by "
                     f"apply Bool.eq_iff_iff.mpr; simp [reviewed, {old}, Draft.{other}.supports]")
    if item.get("atom"):
        effects = [Effect(key,m,t) for m,t in rows[key]["conclusions"]]
        require(len(effects)==2 and item["atom"] in [e.atom for e in effects], "Unknown consequence")
        for e in effects:
            lines.append(constructor(e,d))
    wider = item["kind"] in ("boundary","citation")
    p,q = (local,edited) if wider else (edited,local)
    require(solver.check(z3.And(left,z3.Not(right)) if wider else z3.And(right,z3.Not(left)))==z3.unsat,
            "Unexpected change direction")
    lines.append(f"theorem direction {params} : {p} = true → {q} = true := by "
                 f"simp only [reviewed, {old}, decide_eq_true_eq] <;> grind")
    for i,addition in enumerate([item["additional"],*item["controls"]]):
        inputs = {**case, **addition}
        before = reference.evaluate(d["when"],d["facts"],case)
        after = reference.evaluate(spec,facts,inputs)
        require((before != after) == (i==0) and (i!=0 or after==wider), "Invalid witness or control")
        require(solver.check(*(v==inputs[n] for n,v in z.items()),left==before,right==after)==z3.sat,
                "Z3 and reference disagree")
        call = " ".join(literal(case[n]) for n in d["facts"])
        full = " ".join(literal(inputs[n]) for n in facts)
        goals = [f"{old} {call} = {literal(before)}", f"reviewed {full} = {literal(after)}"]
        if item.get("atom"):
            goals.extend(f"({e.name} {call}).triggered = true" for e in effects)
        tag = "witness" if not i else f"control{i}"
        item[tag] = dict(before=before,after=after)
        lines.append(f"theorem {tag} : "+" ∧ ".join(goals)+" := by decide +kernel")
    lines.append(f"end Check.{key}")


def package():
    data = load(DEST/"verified.json")
    drafts,packets = read_all()
    rows,stats = data["rules"], data["stats"]
    require(data["revision"]==SOURCE_COMMIT and data["digest"]==sha256(json.dumps(
        drafts,sort_keys=True,ensure_ascii=False).encode()).hexdigest(), "Stale draft audit")
    for name,digest in data["proofs"].items():
        require(sha256((DEST/name).read_bytes()).hexdigest()==digest, "Stale proof shard")
    catalog = load(SITE/"consequences-data.json")
    require(rows.keys()==catalog["rules"].keys()==drafts.keys(), "Rule inventory differs")
    counts = Counter()
    regressions = defaultdict(list)
    for k,screen in source_screen(drafts,packets):
        row = rows[k]
        require(row["conclusions"] == catalog["rules"][k]["conclusions"], f"Stale effects {k}")
        row.update(screen)
        row.update({field:drafts[k][field] for field in ("quote","effect","when","requires","limits")})
        counts.update(n["status"] for n in row["numbers"])
        for g in row["gaps"]:
            ex = dict(input=g["input"], supports=g["supports"])
            if ex not in regressions[k]:
                regressions[k].append(ex)
        if row["gaps"]:
            augmented = dict(drafts[k], examples=drafts[k]["examples"]+regressions[k])
            require(reference.analyze(augmented)["missed"] == 0, "Regression set misses a mutant")
    readings = load(INPUTS/"readings.json")
    lines = [Path(__file__).with_name("Consequences.lean").read_text(), "end Consequences", "open Consequences"]
    for key in sorted({r[k] for r in readings for k in ("key","other") if k in r}):
        lines.append(compile_rule(key,packets[key],drafts[key]))
    for item in readings:
        check_reading(item,drafts,rows,lines)
    path = DEST/"Readings.lean"
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    verify(path)
    stats.update(numbers=counts,numericRules=sum(bool(r["numbers"]) for r in rows.values()),
                 references=sum(len(r["references"]) for r in rows.values()),
                 regressionInputs=sum(map(len,regressions.values())),
                 readings=Counter(r["kind"] for r in readings))
    data["readings"] = readings
    save(DEST/"regressions.json",regressions)
    save(DEST/"drafts.json",drafts)
    save(DEST/"translation-data.json",data)
    archive = DEST/"translation-evidence.zip"
    files = [DEST/name for name in [*data["proofs"],"Readings.lean","drafts.json","regressions.json","translation-data.json"]]
    files += [INPUTS/"README.md",INPUTS/"readings.json",ROOT/"lean-toolchain",ROOT/"NOTICE.md",ROOT/"LICENSE"]
    with ZipFile(archive,"w") as zf:
        for file in files:
            zf.writestr(ZipInfo(file.name),file.read_bytes(),compress_type=ZIP_DEFLATED)
    for file in (DEST/"translation-data.json",archive):
        shutil.copyfile(file,SITE/file.name)
    print(stats)


if __name__ == "__main__":
    run()
    package()
