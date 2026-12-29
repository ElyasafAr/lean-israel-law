"""Stress boolean conditions while preserving each draft's own necessary condition."""
import re

import z3

from discovery_solver import translate
from rule_drafts import expression
from validation import require


def run(drafts, packets, parsed, payload, code):
    rows = {}
    s = z3.Solver()
    s.set(timeout=5000)
    for k,d in drafts.items():
        v,domain,start = parsed[k]
        flags = [x for x in v.values() if z3.is_bool(x)]
        r = rows[k] = dict(flags=len(flags))
        if not flags:
            continue
        s.reset()
        s.add(*domain,start)
        guard = translate(d["requires"],d["facts"],v)
        # Each step adds exactly one true flag, retaining every other value.
        def step(index):
            nxt = [z3.Bool(f"next{index}_{j}") for j in range(len(flags))]
            return nxt, z3.substitute(start,*zip(flags,nxt)), z3.substitute(guard,*zip(flags,nxt))

        def adds(a,b):
            return z3.And(*(z3.Implies(x,y) for x,y in zip(a,b)),
                          z3.PbEq([(x!=y,1) for x,y in zip(a,b)],1))

        mid,off,g1 = step(1)
        s.add(guard, adds(flags,mid), z3.Not(off), g1)
        status = s.check()
        require(status!=z3.unknown,f"Unknown exclusion {k}")
        if status==z3.unsat:
            continue
        model, stages = s.model(), [flags,mid]
        if len(flags)>=2:
            end,on,g2 = step(2)
            status = s.check(adds(mid,end),on,g2)
            require(status!=z3.unknown,f"Unknown restoration {k}")
            if status==z3.sat:
                model, stages = s.model(), [flags,mid,end]
        conditions = []
        previous = None
        switches = []
        prop,_ = expression(d["requires"],d["facts"])
        for i,stage in enumerate(stages):
            names = iter(stage)
            vals = {n:(z3.is_true(model.eval(next(names),model_completion=True)) if z3.is_bool(x)
                       else model.eval(x,model_completion=True).as_long()) for n,x in v.items()}
            if previous is None:
                r["inputs"]=vals
            else:
                changed, = [n for n in vals if previous[n]!=vals[n]]
                require(previous[changed] is False and vals[changed] is True, f"Bad switch {k}")
                switches.append(changed)
            previous=vals
            args=[str(x).lower() for x in vals.values()]
            conditions.append(re.sub(r"\bf(\d+)\b",lambda m:args[int(m[1])],prop))
            conditions.append(f"Draft.{k}.supports {' '.join(args)} = {'false' if i==1 else 'true'}")
        r.update(switches=switches,proof="switch"+k)
        code.append(f"theorem switch{k} : " + " ∧\n    ".join(conditions) + " := by decide +kernel")
    key = "R2968536L78"
    require(rows[key]["switches"] == ["mainClaimFiled","mainClaimWithdrawn"],"Claim control changed")
    examples = [dict(keys=[key],proofs=["switch"+key],
        title="Filing and withdrawing the main claim have different effects",
        titleHe="הגשת התביעה העיקרית וביטולה פועלים בכיוונים שונים",
        reason="Road Accident Victims Compensation Law §5ב(b). Compare three scenarios after the filing deadline with the same payment order. Failure to file stops the interim payment. A timely filing still pending avoids that ground. Withdrawal after filing triggers a separate stop. These are alternatives, not a sequence that cures a missed deadline.",
        reasonHe="סעיף 5ב(ב) לחוק פיצויים לנפגעי תאונות דרכים. אחרי המועד האחרון ובאותו צו תשלום, אי־הגשה מפסיקה את התשלום התכוף. הגשה במועד של תביעה שעדיין תלויה ועומדת מונעת את העילה הזו. ביטול התביעה לאחר הגשתה מפעיל עילה אחרת להפסקת התשלום. אלה חלופות ולא תיקון של איחור בהגשה.")]
    return dict(rows=rows,findings=examples,summary=dict(drafts=len(rows),
        eligible=sum(bool(r["flags"]) for r in rows.values()),
        disabled=sum("switches" in r for r in rows.values()),
        restored=sum(len(r.get("switches",[]))==2 for r in rows.values())))
