"""Build the translation review only after replaying the full compiler audit."""
from collections import Counter

import semantic_logic
import semantic_scope
import semantic_values
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import z3
from consequence_audit import PROJECTIONS, Effect, constructor, TRANSLATION_COMMIT as SOURCE_COMMIT, historical_drafts
from discovery_solver import translate
from interaction_screen import read_all
from rule_drafts import compile_rule, expression
from translation_audit import DEST, INPUTS, literal, save, verify, run
from translation_numbers import scan
import translation_reference as reference
from validation import ROOT, require

SITE = ROOT / "site-src"
DISPOSITIONS = ("payments.json", "local.json", "other.json")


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
    item["priorWhen"] = d["when"]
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
    if item["applied"]:
        lines.append(f"theorem applied {params} : {edited} = Updated.Draft.{key}.supports "
                     + " ".join(args.values()) + " := by rfl")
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


def semantic_review(drafts, packets, rows):
    reviews = {label: module.review(drafts, packets) for label, module in
               (("scope", semantic_scope), ("logic", semantic_logic), ("values", semantic_values))}
    counts = Counter()
    examined = set()
    for filename in DISPOSITIONS:
        for key, disposition in load(INPUTS / filename).items():
            require(key not in examined and key in drafts, f"Unknown or repeated scope decision {key}")
            examined.add(key)
            notes = reviews["scope"][key]
            related = [n for n in notes if n["status"] == "review"]
            if not related:
                related = [n for n in notes if n["status"] == "covered"]
                require(disposition["status"] == "covered" and related, f"Reassess scope decision {key}")
            lines = sorted({n for note in related for n in note["lines"]})
            notes[:] = [dict(**disposition, lines=lines, closeReading=True),
                        *(n for n in notes if n not in related)]
    counts["scopeReadings"] = len(examined)
    for key, row in rows.items():
        row["semantic"] = {label: report[key] for label, report in reviews.items()}
        for label, notes in row["semantic"].items():
            require(notes and all(note["note"] and note["status"] in
                    ("info", "review", "limited", "covered") for note in notes), f"Incomplete {label} {key}")
            counts[label] += int(any(note["status"] == "review" for note in notes))
        # Cross-check both independent cofactor passes with concrete Lean witnesses.
        logic = row["semantic"]["logic"][0]["polarity"]
        values = row["semantic"]["values"][0]["influence"]
        require(set(logic).isdisjoint(values) and set(logic) | set(values) == set(row["changes"]), key)
        for name, changes in row["changes"].items():
            actual = ["blocks" if c["before"] else "enables" for c in changes]
            if name in logic:
                expected = {"inert": [], "both": ["enables", "blocks"]}.get(logic[name], [logic[name]])
            else:
                expected = values[name]
            require(actual == expected, f"Direction mismatch {key} {name}")
        row["review"] = any(note["status"] == "review" for notes in row["semantic"].values() for note in notes)
        counts["open"] += int(row["review"])
    return counts


def previous_inputs(drafts, rows, regressions):
    baseline = load(INPUTS/"baseline.json")
    prior = {**drafts, **baseline}
    digest = sha256(json.dumps(prior, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    require(digest == "2506f2569c571c66397d9259bad108e0132f0b0ee5206639ada047283d81c3b2", "Historical inputs differ from the published audit")
    for key, d in baseline.items():
        current = drafts[key]
        require(d["source"] == current["source"] and d["quote"] == current["quote"], "Changed source")
        rows[key]["correction"] = ("predicate" if d["when"] != current["when"]
                                   else "notes" if d["limits"] != current["limits"] else "examples")
        rows[key]["priorLimits"] = d["limits"]
        for example in d["examples"] + regressions.get(key, []):
            require(any(example["supports"] == e["supports"] and example["input"].items() <= e["input"].items()
                        for e in current["examples"]), f"Missing previous example {key}")
    missed = 0
    for key, tests in regressions.items():
        d = prior[key]
        gaps = reference.analyze(d)["missed"]
        require(gaps and not reference.analyze(dict(d, examples=d["examples"]+tests))["missed"], key)
        missed += gaps
        rows[key]["adopted"] = tests
    require(missed == 31, "Regression suite changed")
    return prior


def package():
    data = load(DEST/"verified.json")
    drafts,packets = read_all()
    drafts = historical_drafts(drafts)
    rows,stats = data["rules"], data["stats"]
    require(data["revision"]==SOURCE_COMMIT and data["digest"]==sha256(json.dumps(
        drafts,sort_keys=True,ensure_ascii=False).encode()).hexdigest(), "Stale draft audit")
    for name,digest in data["proofs"].items():
        require(sha256((DEST/name).read_bytes()).hexdigest()==digest, "Stale proof shard")
    # This translation report predates the current shared projections.
    with ZipFile(ROOT/"contributions/history/10639.zip") as prior_archive:
        catalog = json.loads(prior_archive.read("audit.json"))
    require(rows.keys()==drafts.keys() <= catalog["rules"].keys(), "Rule inventory differs")
    counts = Counter()
    require(data["digest"] == (ROOT / "contributions/consequences/snapshot.sha256").read_text().strip(), "Mismatched consequence snapshot")
    regressions = load(INPUTS/"regressions.json")
    prior = previous_inputs(drafts, rows, regressions)
    stats["semantic"] = semantic_review(drafts, packets, rows)
    for k,screen in source_screen(drafts,packets):
        row = rows[k]
        require(row["conclusions"] == [c for c in catalog["rules"][k]["conclusions"] if not c[1].startswith(PROJECTIONS)], f"Stale effects {k}")
        row.update(screen)
        row.update({field:drafts[k][field] for field in ("quote","effect","when","requires","limits")})
        counts.update(n["status"] for n in row["numbers"])
    readings = load(INPUTS/"readings.json")
    lines = [Path(__file__).with_name("Consequences.lean").read_text(), "end Consequences", "open Consequences"]
    applied = {r["key"] for r in readings if r["applied"]}
    require(applied == {k for k in rows if rows[k].get("correction") == "predicate"}, "Unreviewed change")
    lines.append("namespace Updated")
    for k in sorted(applied):
        lines.append(compile_rule(k, packets[k], drafts[k]))
    lines.append("end Updated")
    for item in readings:
        key = item["key"]
        require(item["applied"] == (drafts[key]["when"] == item["refined"]), "Wrong version")
        lines.append(compile_rule(key, packets[key], prior[key]))
        check_reading(item, prior, rows, lines)
    stats.update(applied=len(applied), priorExamples=sum(len(d["examples"]) for d in prior.values()),
                 notes=sum(r.get("correction") == "notes" for r in rows.values()))
    path = DEST/"Readings.lean"
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    verify(path)
    stats.update(numbers=counts,numericRules=sum(bool(r["numbers"]) for r in rows.values()),
                 references=sum(len(r["references"]) for r in rows.values()),
                 regressionInputs=sum(map(len,regressions.values())),
                 readings=Counter(r["kind"] for r in readings))
    data["readings"] = readings

    discovery = load(DEST / "discovery/discovery.json")
    require(discovery["summary"]["unknown"] == 0 and discovery["rules"].keys() == drafts.keys()
            and all(row["when"] == drafts[k]["when"] and row["examples"] == len(drafts[k]["examples"])
                    for k, row in discovery["rules"].items()), "Stale numeric discovery")
    data["discovery"] = discovery["summary"]
    save(DEST/"drafts.json",drafts)
    save(DEST/"translation-data.json",data)
    archive = DEST/"translation-evidence.zip"
    files = [DEST/name for name in [*data["proofs"],"Readings.lean","drafts.json","translation-data.json"]]
    files += [INPUTS / name for name in DISPOSITIONS]
    files += [INPUTS/"baseline.json",INPUTS/"regressions.json",INPUTS/"README.md",INPUTS/"readings.json",ROOT/"lean-toolchain",ROOT/"NOTICE.md",ROOT/"LICENSE"]
    files += [DEST / "discovery" / name for name in
              ("discovery.json", "Interactions.lean", "Requirements.lean", "Inactive.lean")]
    with ZipFile(archive,"w") as zf:
        for file in files:
            zf.writestr(ZipInfo(file.name),file.read_bytes(),compress_type=ZIP_DEFLATED)
    for file in (DEST/"translation-data.json",archive):
        shutil.copyfile(file,SITE/file.name)
    print(stats)


if __name__ == "__main__":
    from discover import run as discover
    run()
    require(discover(DEST / "discovery", 5000) == 0, "Numeric screen failed")
    package()
