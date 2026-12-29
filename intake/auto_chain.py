"""Compose typed judicial proposals over an unchanged, versioned statute."""
from . import ROOT, gantz, opinions, rolling, ruling_ai
from .auto_read import GANTZ
from .validation import lean
from rule_drafts import compile_rule

CORE = ROOT / "tools/Discovered.lean"
OPS = {"require":"requireFact", "exclude":"exclude", "separate":"separate",
       "unclear":"keep", "keep":"keep", "scope":"keep"}
VALUE = {True:"(some true)", False:"(some false)", None:"none"}


def base(service, info, draft, cited):
    if cited == GANTZ and info["target"] == opinions.KEY:
        program = gantz.compile_candidate(service)[0]
        return program, """
def start (positive : Bool) : State :=
  let g := Gantz.overlay Gantz.ordinary (if positive then Gantz.findings else Gantz.withoutPossession)
  ⟨g.secondPrioritySupported, some (g.enforcementAgainstSecond == .barSupported), []⟩
""", [False,False], []
    key = info["target"]
    baseline = compile_rule(key,service.queue[key],draft)
    pair = ruling_ai.witnesses(draft, "")
    calls = ["Draft."+key+".supports "+" ".join(str(x[f]).lower() for f in draft["facts"]) for x in pair]
    # A prior court ground without a maintained implementation is a separate
    # human assumption. It must never be inferred from statutory support.
    statutory = calls[0] if cited else f"if positive then {calls[0]} else {calls[1]}"
    target = "positive" if cited else "law"
    return "import Std\n"+baseline, f"""
def start (positive : Bool) : State :=
  let law := {statutory}
  ⟨law, some {target}, []⟩
""", [True,bool(cited)], pair


def apply(state, effect, value):
    ground, branches = state
    if effect == "separate":
        return ground, branches+[value]
    if effect in ("require","exclude"):
        ok = value if value is None or effect=="require" else not value
        ground = False if False in (ok,ground) else None if None in (ok,ground) else True
    return ground, branches


def build(service, info, draft, cited, plans):
    program, start, statutes, pair = base(service,info,draft,cited)
    source = [program, CORE.read_text(), "namespace Review", "open Discovered", start,
              "def v0 (_ : List Discovered.Finding) : List (Op × Discovered.Finding) := []"]
    neutral = []
    probes = [(True,None,None),(False,None,None)]
    frames = []
    for i,plan in enumerate(plans):
        op = plan["effect"]
        symbol = OPS[op]
        neutral.append({"require":True,"exclude":False}.get(op))
        if symbol != "keep":
            probes.extend((True,i,v) for v in (True,False,None) if v != neutral[i])
        source.append("-- Proposal " + rolling.digest(plan))
        source.append(f"def v{i+1} (xs : List Discovered.Finding) := v{i} xs ++ [(.{symbol}, xs[{i}]?.join)]")
        examples = []
        for positive, axis, value in probes:
            inputs = neutral.copy()
            if axis is not None:
                inputs[axis] = value
            statute = statutes[int(not positive)]
            state = (positive, [])
            for old, finding in zip(plans[:i], inputs):
                state = apply(state,old["effect"],finding)
            after = apply(state,op,inputs[i])
            examples.append(dict(positive=positive,axis=axis,value=value,statute=statute,
                                 before=state,after=after))
            xs = "[" + ", ".join(VALUE[x] for x in inputs) + "]"
            for version,answer in ((i,state),(i+1,after)):
                branch = "["+", ".join(VALUE[b] for b in answer[1])+"]"
                source.append(f"example : run (start {str(positive).lower()}) (v{version} {xs}) = "
                              f"⟨{str(statute).lower()}, {VALUE[answer[0]]}, {branch}⟩ := by decide +kernel")
        frames.append(examples)
    source.append("end Review\n")
    code = "\n".join(source)
    return code, dict(frames=frames, checks=2*sum(map(len,frames)), witnesses=pair,
                      program=rolling.digest(code))


def verify(service, info, draft, cited, plans):
    code, run = build(service,info,draft,cited,plans)
    if lean(code):
        raise ValueError("Lean disagrees with generated checkpoints")
    return run
