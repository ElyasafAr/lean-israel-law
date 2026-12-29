"""Second-pass hypotheses and cross-instrument citations for the 9,425-draft cohort."""
from collections import Counter, defaultdict
import json
import math
import subprocess

from consequence_audit import NEW_STAGES, read_catalog
from contribute import SOURCES, catalog
from corpus_interactions import bridges, canonical, features, local_modes, mode_screen, probe
from interaction_screen import read_all, terms
from parse import parse_page
from refs import decode
from rule_drafts import compile_rule
from validation import ROOT, require


def cross_references(drafts, packets):
    """Only admit decoded named section links to unique drafted anchors."""
    source = {k:int(k[1:].split("L")[0]) for k in drafts}
    revisions = sorted(set(source.values()))
    names = catalog()
    pages = [parse_page(r, "מקור:"+names[r][0], (SOURCES/f"{r}.txt").read_text(encoding="utf-8"))
             for r in revisions]
    sections, lines = defaultdict(list), defaultdict(list)
    for key in drafts:
        p = packets[key]
        sections[source[key], p["context"], p["label"]].append(key)
        for offset, line in enumerate(p["text"].splitlines()):
            if "[[" in line:
                lines[source[key],p["line"]+offset].append((key,line))

    edges = defaultdict(list)
    def observe(i, j, state, emitted):
        if not emitted["cross"]:
            return
        link = pages[i]["links"][j]
        raw = "[[" + (link["target"]+"|" if link["target"] is not None else "") + link["text"] + "]]"
        for ref in emitted["cross"]:
            target = revisions[ref["to"]]
            peers = sections[target,ref["target_ctx"],ref["label"]]
            if len(peers)!=1 or ref["heur"] or target == revisions[i]:
                continue
            for key,line in lines[revisions[i],link["line"]]:
                if raw in line:
                    edges[tuple(sorted([key, peers[0]]))].append(
                        dict(source=key,line=link["line"],citation=raw,sub=ref["sub"]))
    decode(pages, {}, observe=observe)
    return edges


def select_more(drafts, subjects, seen, cross, modes, polarity):
    """Choose an unused comparison for each subject. No inference of legal identity."""
    vocabulary = {k:features(d) for k,d in drafts.items()}
    terms_index = defaultdict(list)
    names = defaultdict(list)
    src = {k:k.split("L")[0] for k in drafts}
    line = {k:int(k.split("L")[1]) for k in drafts}
    for k, d in drafts.items():
        for word in vocabulary[k]:
            terms_index[word].append(k)
        for field,kind in d["facts"].items():
            if field != "otherArrangement":
                names[canonical(field),kind].append(k)
    weight = {t: math.log(len(drafts)/len(v))**2 for t,v in terms_index.items() if 1<len(v)<=180}
    norm = {k:math.sqrt(sum(weight[t] for t in sorted(v & weight.keys()))) or 1 for k,v in vocabulary.items()}
    cross_peers = defaultdict(set)
    for a,b in cross:
        cross_peers[a].add(b)
        cross_peers[b].add(a)

    # Keep every resolved cross-source pinpoint in the cohort, even if it was
    # previously tested as a lexical hypothesis without the citation evidence.
    chosen = {pair:[] for pair in sorted(cross)}
    for k in sorted(subjects):
        shared = Counter()
        for term in sorted(vocabulary[k] & weight.keys()):
            for q in terms_index[term]:
                shared[q] += weight[term]
        fields = Counter()
        for name,kind in drafts[k]["facts"].items():
            if name != "otherArrangement":
                fields.update(names[canonical(name),kind])
        def eligible(q):
            return k != q and tuple(sorted((k,q))) not in seen
        def rank(q):
            # A potential common input and a citation are stronger than proximity.
            return (q in cross_peers[k], bool(fields[q]), bool(polarity[modes[k],modes[q]]),
                    src[k] == src[q], fields[q], shared[q]/norm[q], -abs(line[k]-line[q]),q)
        pool = (fields.keys() | shared.keys() | cross_peers[k]) - {k}
        peer = max((q for q in pool if eligible(q)),key=rank,default=None)
        if peer is None:
            peer = min((q for q in drafts if eligible(q)),key=lambda q:(src[k]!=src[q],abs(line[k]-line[q]),q))
        chosen.setdefault(tuple(sorted((k,peer))),[]).append(k)
    for (a,b), nominators in sorted(chosen.items()):
        signals = sorted(vocabulary[a] & vocabulary[b] & weight.keys(),key=lambda t:(-weight[t],t))
        yield (a,b),nominators,signals[:4]


def complementary(parsed, code):
    """Non-opposing cross-law interactions. Never promote a failed trigger to permission."""
    import z3
    x, dx, cap = parsed["R3099035L1693"]
    y, dy, outside = parsed["R3084725L978"]
    s = z3.Solver()
    n = x["memberCount"]
    s.add(*dx,*dy,n==y["memberCount"],x["creditorsOrRepresentatives"],z3.Not(x["courtVariedLimit"]),
          y["isSection263CreditorsCommittee"],z3.Not(y["courtDirectedOtherwise"]))
    require(s.check(z3.And(cap,z3.Not(outside)) != z3.And(n>=3,n<=5))==z3.unsat and
            s.check(cap,outside,n==2)==z3.sat and s.check(cap,z3.Not(outside),n==3)==z3.sat,
            "Committee size checks changed")
    x, dx, special = parsed["R3073764L331"]
    y, dy, general = parsed["R3103918L2917"]
    s = z3.Solver()
    s.add(*dx,*dy,x["targetIsBenefitUnderThisLaw"],z3.Not(x["alreadyPaidOut"]),
          z3.Not(x["actIsTransfer"]),z3.Not(x["actIsGivingAsGuarantee"]),x["actIsAttachment"],
          y["cashBenefitRight"],y["transferPledgeOrAttach"],z3.Not(y["otherArrangement"]))
    require(s.check(z3.Or(z3.Not(special), general==y["forMaintenanceJudgment"]))==z3.unsat and
            all(s.check(y["forMaintenanceJudgment"]==m)==z3.sat for m in (False,True)),
            "Maintenance controls changed")
    x, dx, regulator = parsed["R2961827L46"]
    y, dy, registry = parsed["R3099010L64"]
    s = z3.Solver()
    s.add(*dx,*dy,x["motionFiled"]==y["applicationFiled"],y["isApplicant"])
    require(s.check(regulator,z3.Not(registry))==z3.unsat and
            s.check(regulator,registry)==z3.sat and
            s.check(registry,z3.Not(regulator),x["schedule2Item"]==2)==z3.sat,
            "Filing notice checks changed")
    code.append("""
-- Same committee, qualified creditors or representatives, no court variation.
theorem committeeRange (n : Nat) :
    (Draft.R3099035L1693.supports true false n = true ∧
     Draft.R3084725L978.supports true false n = false) ↔ (3 ≤ n ∧ n ≤ 5) := by
  simp [Draft.R3099035L1693.supports, Draft.R3084725L978.supports]

theorem committeeBoundary :
    Draft.R3099035L1693.supports true false 2 = true ∧
    Draft.R3084725L978.supports true false 2 = true ∧
    Draft.R3084725L978.supports true false 3 = false := by decide +kernel

-- Unpaid income-support cash benefit, attachment only. The general test
-- falling silent on a maintenance judgment is not a grant of permission.
theorem maintenanceAttachment (judgment : Bool) :
    Draft.R3073764L331.supports true false false false true = true ∧
    (Draft.R3103918L2917.supports true true judgment false = true ↔ judgment = false) := by
  cases judgment <;> decide +kernel

-- Same applicant and certification motion. An item-2 application can have other duties.
theorem twoNotices (filed : Bool) (item : Nat) :
    Draft.R2961827L46.supports filed item = true →
    Draft.R3099010L64.supports filed true = true := by
  simp [Draft.R2961827L46.supports, Draft.R3099010L64.supports]
  grind

theorem noticeControls :
    Draft.R3099010L64.supports true true = true ∧
    Draft.R2961827L46.supports true 1 = true ∧
    Draft.R2961827L46.supports true 2 = false := by decide +kernel
""")


def run(dest, candidates):
    drafts, packets = read_all()
    _, _, edges = read_catalog(drafts)
    old = {tuple(sorted((l["winner"],l["loser"]))) for l in edges
           if not l["atom"].startswith(NEW_STAGES)}
    subjects = drafts.keys() - {k for pair in old for k in pair}
    require(len(old)==1179 and len(subjects)==9425, "Unexpected initial comparison set")
    seen = {tuple(p["keys"]) for p in candidates["pairs"]} | old
    cross = {pair:refs for pair,refs in cross_references(drafts,packets).items()
             if subjects.intersection(pair)}
    code = [(ROOT/"tools/Consequences.lean").read_text(), "namespace OpponentSearch"]
    modes = local_modes(drafts)
    polarity,_ = mode_screen(modes, code)
    parsed = {}
    for k,d in drafts.items():
        parsed[k] = terms(k,d)
        code.extend(compile_rule(k, packets[k], d).splitlines()[:2])
        code.append(f"end Draft.{k}")
    complementary(parsed, code)
    records = []
    for i,(keys,selected,signals) in enumerate(select_more(drafts,subjects,seen,cross,modes,polarity)):
        a,b = keys
        links = bridges(drafts[a], drafts[b])
        models = probe(keys,drafts,parsed,links,i,code)
        released = {}
        if None in models.values():
            control = probe(keys,drafts,parsed,[],"Independent"+str(i),code)
            require(all(v is not None for v in control.values()), "Independent control failed")
            released = {k:control[k] for k,v in models.items() if v is None}
        records.append(dict(keys=keys,proof=i,links=links,models=models,selected=selected,released=released,
                            citations=cross.get(keys,[]),previous=keys in seen,signals=signals,
                            opposing=polarity[modes[a],modes[b]]))
    require(Counter(k for r in records for k in r["selected"])==Counter(subjects), "Incomplete investigation")
    summary = dict(subjects=len(subjects),pairs=len(records),fresh=sum(not r["previous"] for r in records),
                   citations=len(cross),linked=sum(bool(r["links"]) for r in records),
                   releases=sum(len(r["released"]) for r in records),
                   excluded=sum(r["models"]["11"] is None for r in records),
                   implicated=sum(r["models"]["11"] is not None and
                                  any(r["models"][s] is None for s in ("01","10")) for r in records),
                   opposingOverlap=sum(bool(r["links"] and r["opposing"]) and
                                       r["models"]["11"] is not None for r in records))
    print("Opponent search",summary,flush=True)
    dest.mkdir(parents=True,exist_ok=True)
    code.extend(["end OpponentSearch","end Consequences"])
    path=dest/"OpponentSearch.lean"
    path.write_text("\n".join(code)+"\n",encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=1200)
    (dest/"opponents.json").write_text(json.dumps(dict(summary=summary,pairs=records),
                                                ensure_ascii=False,separators=(",",":"))+"\n")


def integrate(payload, path):
    search = json.loads(path.read_bytes())
    payload["unmatched"]["screen"] = search["summary"]
    for r in search["pairs"]:
        for position,key in enumerate(r["keys"]):
            if key not in r["selected"] and not r["citations"]:
                continue
            item = {f:r[f] for f in ("proof","links","signals","opposing","citations","previous")}
            item.update(released=list(r["released"]),peer=r["keys"][1-position],first=position==0,selected=key in r["selected"],
                        possible=[s for s,m in r["models"].items() if m is not None])
            payload["rules"][key].setdefault("opponents",[]).append(item)
    covered = {k for p in payload["pairs"][:1179] for k in p["keys"]}
    for k,rule in payload["rules"].items():
        require(sum(r["selected"] for r in rule.get("opponents",[]))==int(k not in covered),
                "Stale unmatched rule index")


if __name__=="__main__":
    run(ROOT/"build/opponents",json.loads((ROOT/"build/candidates/candidates.json").read_bytes()))
