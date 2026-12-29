"""Trusted candidate and expected outputs. Never translate a submission into executable code."""
import hashlib
import json

import contribute
from rule_drafts import compile_rule

from . import ROOT, opinions
from .validation import lean

# Inputs are maintained here, never drawn from submissions. The UI displays
# the same case list that is used to generate kernel-checked examples.
CASES = (
    ("all", "ordinary", "findings", False, "barSupported"),
    ("possession", "ordinary", "withoutPossession", False, "notEstablished"),
    ("unable", "ordinary", "{ findings with couldRecord := .no }", False, "notEstablished"),
    ("uncertain", "ordinary", "{ findings with causedConflictWithoutSecondFault := .unknown }",
     False, "needsFinding"),
    ("registered", "{ ordinary with secondRegistered := true }", "findings", True, "outsideSlice"),
    ("goodFaith", "ordinary", "{ findings with enforcementInBadFaith := .no }", False, "notEstablished"),
    ("scope", "ordinary", "{ findings with applicable := .unknown }", False, "needsFinding"),
)


def compile_candidate(service):
    opinions.context(service)
    raw = (contribute.DRAFTS / (opinions.KEY + ".json")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != opinions.DRAFT:
        raise ValueError("Changed statutory draft")
    record = json.loads(raw)
    baseline = compile_rule(opinions.KEY, service.queue[opinions.KEY], record)
    candidate = (ROOT / "tools/Gantz.lean").read_text(encoding="utf-8")
    tests = [
        f"example : overlay ({deal}) ({facts}) = ⟨{str(priority).lower()}, .{result}⟩ := by decide +kernel"
        for _, deal, facts, priority, result in CASES
    ]
    for case, deal, facts, priority, result in CASES:
        alternative = "barSupported" if case == "possession" else result
        tests.append(f"example : evidenceReading ({deal}) ({facts}) = "
                     f"⟨{str(priority).lower()}, .{alternative}⟩ := by decide +kernel")
    source = "\n".join(["import Std", baseline, candidate, "open Gantz", *tests, ""])
    return source, len(record["examples"])


def verify(service):
    source, count = compile_candidate(service)
    errors = lean(source)
    if errors:
        raise ValueError("Candidate failed Lean. " + " ".join(errors))
    cases = [dict(id=k, priority=p, result=r, alternative="barSupported" if k == "possession" else r)
             for k, _, _, p, r in CASES]
    # A different question, example or proof needs fresh contributor feedback.
    identity = json.dumps([opinions.QUESTION, opinions.SOURCE, opinions.DRAFT,
                           opinions.CASE, source, cases,
                           (ROOT / "intake/static/legaleffects.js").read_text(encoding="utf-8")], sort_keys=True).encode()
    return dict(digest=hashlib.sha256(identity).hexdigest(), cases=cases, baselineExamples=count)


if __name__ == "__main__":
    from types import SimpleNamespace
    from validation import verify as check_axioms
    service = SimpleNamespace(queue=contribute.inventory())
    program, _ = compile_candidate(service)
    check_axioms(program, ["Draft.R2962156L47.necessary", "Gantz.preservesPriority",
                           "Gantz.barRequiresFindings", "Gantz.registrationOutside",
                           "Gantz.omissionAloneInsufficient", "Gantz.noStatutoryShortcut",
                           "Gantz.possessionSeparates", "Gantz.evidenceStillRequiresCausation"])
    print(json.dumps(verify(service), indent=2))
