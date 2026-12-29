"""Source-ranked cross-rule hypotheses for every draft, independent of legal links.

A shared label is a question for reviewers. It never changes the priority graph.
"""
from collections import Counter, defaultdict
from itertools import combinations_with_replacement, product
import csv
import json
import math
import re
import subprocess

import z3
from consequence_audit import NEW_STAGES, PAIR_STAGES, BITS, GROUPS, DIRECTORY, read_catalog
from interaction_screen import read_all, terms
from rule_drafts import compile_rule
from validation import ROOT, require
from expansion_catalog import BASE

# Only surface variants and units. No conversion or implicit negation.
SPELLING = {"kilograms":"kg", "kilogram":"kg", "kilogrammes":"kg",
            "kilometers":"km","kilometres":"km","meters":"m","metres":"m",
            "centimeters":"cm","centimetres":"cm","millimeters":"mm","millimetres":"mm",
            "years":"years","yrs":"years","sqm":"sqm","shekels":"nis","ils":"nis"}
STOPS = set("the and shall this with when has have not only that for from under its any may can all must "
            "other arrangement applies section regulation rule paragraph item than such does which "
            "את על אלא של ולא לפי כל אם הוא סעיף תקנה היא או היה אדם יהיה רשאי לא עד כפי בתקנה בסעיף".split())


def tokens(name):
    return re.findall(r"[a-z]+|[0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name).lower())


def canonical(name):
    parts = tokens(name)
    if parts[:1] == ["is"] and len(parts) > 1:
        parts = parts[1:]
    return tuple(SPELLING.get(v,v) for v in parts)


def bridges(a,b):
    """Prefer literal matches. Admit only unambiguous one-to-one aliases."""
    fields = []
    for d in (a,b):
        names = defaultdict(list)
        for n,kind in d["facts"].items():
            if n != "otherArrangement":
                names[canonical(n),kind].append(n)
        fields.append(names)
    left,right = fields
    links = []
    for key in sorted(left.keys() & right.keys()):
        if len(left[key]) == len(right[key]) == 1:
            links.append([left[key][0],right[key][0]])
        else:
            links.extend([n,n] for n in sorted(set(left[key]) & set(right[key])))
    return links


def local_modes(drafts):
    """Keep scoped projections out of the hypothetical comparison."""
    result = defaultdict(set)
    for name in (*BASE,"expansion"):
        with (DIRECTORY/(name+".tsv")).open(encoding="utf-8") as f:
            for row in csv.DictReader(f,delimiter="\t"):
                result[row["key"]].add(row["mode"])
    require(result.keys() == drafts.keys(), "Missing primary model")
    return {k:tuple(sorted(v)) for k,v in result.items()}


def mode_screen(modes, code):
    # The decision may be joined only as a hypothesis, never as a legal finding.
    table = {}
    for domain in GROUPS:
        for a,b in combinations_with_replacement(sorted(domain),2):
            v = z3.Int("decision")
            s = z3.Solver()
            s.add(*(z3.Or(*(v==x for x in BITS[m])) for m in (a,b)))
            outcome = s.check()
            require(outcome != z3.unknown, "Unresolved mode check")
            opposite = outcome == z3.unsat
            table[a,b] = table[b,a] = opposite
            code.append(f"example : compatible .{a} .{b} = {str(not opposite).lower()} := by decide +kernel")
    sizes = Counter(modes.values())
    totals = Counter()
    polarities = {}
    for a,b in combinations_with_replacement(sorted(sizes),2):
        comparable = [(m,n) for m in a for n in b if (m,n) in table]
        opposed = [(m,n) for m,n in comparable if table[m,n]]
        polarities[a,b] = opposed
        polarities[b,a] = [(n,m) for m,n in opposed]
        count = sizes[a]*sizes[b] if a!=b else sizes[a]*(sizes[a]-1)//2
        if count:
            totals["opposed" if opposed else "compatible" if comparable else "different_domains"] += count
    n = len(modes)
    require(sum(totals.values()) == n*(n-1)//2, "Incomplete decision screen")
    return polarities,totals


def features(d):
    # Exact original words and adjacent Hebrew words, plus the input vocabulary.
    def words(text):
        return [x for x in re.findall(r"[א-ת]{2,}|[a-z]{3,}",text.lower()) if x not in STOPS]
    quote = words(d["quote"])[:160]
    fs = set(quote + words(d["effect"])[:80])
    fs.update(x+" "+y for x,y in zip(quote,quote[1:]))
    for name in d["facts"]:
        if name != "otherArrangement":
            fs.update(t for t in canonical(name) if len(t)>2 and t not in STOPS and not t.isdigit())
    return fs


def select(drafts, modes, polarities, *, followup_keys=None):
    index = defaultdict(list)
    vocab = {}
    sources = defaultdict(list)
    for key,d in drafts.items():
        sources[key.split("L")[0]].append(key)
        vocab[key] = features(d)
        for t in vocab[key]:
            index[t].append(key)
    weight = {t:math.log(len(drafts)/len(keys))**2 for t,keys in index.items() if 1<len(keys)<=250}
    norm = {k:math.sqrt(sum(weight[t] for t in sorted(ts) if t in weight)) or 1 for k,ts in vocab.items()}
    line = {k:int(k.split("L")[1]) for k in drafts}
    src = {k:k.split("L")[0] for k in drafts}
    # Freeze the pre-review nominations. Additional comparisons never displace them.
    if followup_keys is None:
        _, _, edges = read_catalog(drafts)
        wave = json.loads((DIRECTORY/"wave.json").read_bytes())
        unmatched = drafts.keys() - {e[f] for e in edges if not e["atom"].startswith(("ydeep.","zwave.") + PAIR_STAGES + NEW_STAGES)
                                     for f in ("winner","loser")}
        unmatched.update(wave["revised"])
    else:
        unmatched = set(followup_keys)
        require(unmatched <= drafts.keys(), "Unknown follow-up key")
    choices = defaultdict(list)
    alternatives = {}
    for k in drafts:
        scores = Counter()
        for t in sorted(vocab[k] & weight.keys()):
            for other in index[t]:
                if k!=other:
                    scores[other] += weight[t]
        best = {}
        for peer,value in scores.items():
            same = src[k] == src[peer]
            rank = (value/(norm[k]*norm[peer]),peer)
            for label in (["same"] if same else ["cross"]) + (["opposite"] if polarities[modes[k],modes[peer]] else []):
                if label not in best or rank>best[label]:
                    best[label] = rank
        if k in unmatched:
            # Rank by opposing modes first, then an unambiguous input match and lexical score.
            ranked = sorted(scores, key=lambda q: (bool(polarities[modes[k],modes[q]]),
                            scores[q]/norm[q], q), reverse=True)[:64]
            alternatives[k] = sorted(ranked, key=lambda q: (
                bool(polarities[modes[k],modes[q]]), bool(bridges(drafts[k], drafts[q])),
                scores[q]/norm[q], q), reverse=True)
        if "same" not in best:
            # Transparent adjacency control when no lexical overlap exists.
            other = min((q for q in sources[src[k]] if q!=k), key=lambda q:(abs(line[k]-line[q]),q))
            best["adjacent"] = (0,other)
        for label,(score,peer) in best.items():
            choices[tuple(sorted((k,peer)))].append([k,label,round(score,5)])
    extra = defaultdict(list)
    for k, peers in alternatives.items():
        def unused(q):
            return q != k and tuple(sorted((k,q))) not in choices

        peer = next((q for q in peers if unused(q)), None)
        label = "followup"
        if peer is None:
            label = "control"
            peer = min((q for q in drafts if unused(q)),
                       key=lambda q: (src[k] != src[q],abs(line[k]-line[q]),q))
        pair = tuple(sorted((k,peer)))
        score = sum(weight[t] for t in sorted(vocab[k] & vocab[peer] & weight.keys()))
        extra[pair].append([k,label,round(score/(norm[k]*norm[peer]),5)])
    for a,b in sorted(choices):
        signals = sorted(vocab[a] & vocab[b] & weight.keys(),key=lambda t:(-weight[t],t))
        yield a,b,choices[a,b],signals[:5]
    for a,b in sorted(extra):
        signals = sorted(vocab[a] & vocab[b] & weight.keys(),key=lambda t:(-weight[t],t))
        yield a,b,extra[a,b],signals[:5]


def probe(keys, drafts, expressions, links, i, code):
    a,b = keys
    left,dl,p = expressions[a]
    right,dr,q = expressions[b]
    s = z3.Solver()
    s.set(timeout=5000)
    s.add(*dl,*dr,*(left[n] == right[m] for n,m in links))
    names = {}
    calls = []
    linked = {m:n for n,m in links}
    for key in keys:
        args = []
        for name,kind in drafts[key]["facts"].items():
            field = (a,linked[name]) if key==b and name in linked else (key,name)
            sym,_ = names.setdefault(field,(f"x{len(names)}",kind))
            args.append(sym)
        calls.append(f"Draft.{key}.supports "+" ".join(args))
    params = " ".join(f"({n} : {t})" for n,t in names.values())
    models = {}
    for x,y in product((True,False),repeat=2):
        state = str(int(x))+str(int(y))
        status = s.check(p==x,q==y)
        require(status!=z3.unknown, f"Unknown for {keys}")
        title = f"pair{i}_{state}"
        if status==z3.unsat:
            code.append(f"theorem {title} {params} : ¬ ({calls[0]} = {str(x).lower()} ∧ {calls[1]} = {str(y).lower()}) := by\n"
                        f"  unfold Draft.{a}.supports Draft.{b}.supports\n  grind")
            models[state] = None
        else:
            model = s.model()
            values = {k:{n:z3.is_true(model.eval(v,model_completion=True)) if z3.is_bool(v)
                         else model.eval(v,model_completion=True).as_long()
                         for n,v in expressions[k][0].items()} for k in keys}
            require(all(values[a][n] == values[b][m] for n,m in links), "Broken bridge")
            tests = []
            for k,state_value in zip(keys,(x,y)):
                args = " ".join(str(values[k][n]).lower() for n in drafts[k]["facts"])
                tests.append(f"Draft.{k}.supports {args} = {str(state_value).lower()}")
            code.append(f"theorem {title} : {' ∧ '.join(tests)} := by decide +kernel")
            models[state] = values
    return models


def run(dest):
    dest.mkdir(parents=True,exist_ok=True)
    drafts, packets = read_all()
    modes = local_modes(drafts)
    code = [(ROOT/"tools/Consequences.lean").read_text(), "namespace Candidates"]
    polarities,totals = mode_screen(modes,code)
    print("Decision screen",totals,flush=True)
    expressions = {}
    for k,d in drafts.items():
        expressions[k] = terms(k,d)
        code.extend(compile_rule(k, packets[k], d).splitlines()[:2])
        code.append(f"end Draft.{k}")
    records = []
    for i,(a,b,selected,signals) in enumerate(select(drafts,modes,polarities)):
        links = bridges(drafts[a],drafts[b])
        models = probe((a,b),drafts,expressions,links,i,code)
        records.append(dict(keys=[a,b],proof=i,links=links,selected=selected,signals=signals,
                            opposing=polarities[modes[a],modes[b]],models=models))
    summary = dict(drafts=len(drafts),pairs=len(records),mode_pairs=totals,
                   selected=Counter(s[1] for r in records for s in r["selected"]),
                   linked=sum(bool(r["links"]) for r in records),
                   linked_rules=len({k for r in records if r["links"] for k in r["keys"]}),
                   alias=sum(any(n!=m for n,m in r["links"]) for r in records),
                   excluded=sum(r["models"]["11"] is None for r in records),
                   opposed_joint=sum(bool(r["opposing"]) and r["models"]["11"] is not None for r in records))
    require({s[0] for r in records for s in r["selected"]} == drafts.keys(),"Untested draft")
    extra = [r for r in records if r["selected"][0][1] in ("followup","control")]
    summary["followup"] = dict(pairs=len(extra), linked=sum(bool(r["links"]) for r in extra),
                               excluded=sum(r["models"]["11"] is None for r in extra))
    print(summary,flush=True)
    code.extend(["end Candidates", "end Consequences"])
    path = dest/"Candidates.lean"
    path.write_text("\n".join(code)+"\n",encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=1800)
    (dest/"candidates.json").write_text(json.dumps(dict(summary=summary,pairs=records),
                                                   ensure_ascii=False,separators=(",",":"))+"\n")


if __name__ == "__main__":
    run(ROOT/"build/candidates")
