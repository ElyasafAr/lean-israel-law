"""Check discovery witnesses against the existing rule compiler in a fresh Lean process."""
import json
from pathlib import Path
import subprocess

from rule_drafts import compile_rule, expression
from validation import ROOT, require


def _arguments(facts, inputs):
    require(isinstance(inputs, dict) and inputs.keys() == facts.keys(), "Incomplete witness")
    values = []
    for name, kind in facts.items():
        value = inputs[name]
        # Solver-generated Nat witnesses can exceed the limit on hand-written examples.
        require((kind == "Nat" and type(value) is int and value >= 0) or
                (kind == "Bool" and type(value) is bool), f"Invalid witness fact {name}")
        values.append(str(value).lower())
    return " ".join(values)


def _source(cases, rejected):
    lines = ["import Std", "", "-- Hypothetical variants. The final pair of checks in each",
             "-- case proves opposite results for exactly the same input.", ""]
    proof_lines = {}
    for i, (key, packet, draft, change) in enumerate(cases):
        original = compile_rule(key, packet, draft)
        variant = compile_rule(key, packet, {**draft, "when": change["variant"]})
        values = _arguments(draft["facts"], change["input"])
        result = change["original"]
        require(type(result) is bool, "Invalid witness outcome")
        lines.append(f"namespace Discovery.Case{i}")
        lines.extend(original.splitlines())
        lines.append("namespace Variant")
        # Track only the compiler's variant proof tactic. Never suppress errors in a
        # definition, an existing example, an original proof or a witness check.
        block = variant.splitlines()
        start = next(j for j, line in enumerate(block) if line.startswith("theorem necessary "))
        end = block.index("  grind", start)
        if i in rejected:
            block[start:end+1] = ["-- Variant necessary-condition proof failed in the first pass."]
        else:
            proof_lines[len(lines) + end + 1] = i
        lines.extend(block)
        lines.extend(["end Variant",
                      f"example : Draft.{key}.supports {values} = {str(result).lower()} := by decide +kernel",
                      f"example : Variant.Draft.{key}.supports {values} = {str(not result).lower()} := by decide +kernel",
                      f"end Discovery.Case{i}", ""])
    return "\n".join(lines), proof_lines


def _check(lean, source, proof_lines):
    run = subprocess.run([lean, "--stdin", "--json", "-DwarningAsError=true"],
                         input=source, cwd=ROOT, capture_output=True, text=True, timeout=300)
    if run.returncode == 0:
        return set()
    failure = f"Lean discovery replay failed ({run.returncode})\n{run.stderr}{run.stdout}"
    require(run.returncode == 1 and not run.stderr.strip(), failure)
    rejected = set()
    for line in run.stdout.splitlines():
        message = json.loads(line)
        if message["severity"] == "information":
            continue
        index = proof_lines.get(message["pos"]["line"])
        require(index is not None and message["severity"] == "error" and
                message["data"].startswith(("`grind` failed", "`grind` has failed")), failure)
        rejected.add(index)
    require(rejected, failure)
    return rejected


def replay(cases, output_dir, lean="lean"):
    """Return one status per case and save only a fully checked, standalone Lean file."""
    cases = list(cases)
    source, proof_lines = _source(cases, set())
    rejected = _check(lean, source, proof_lines)
    if rejected:
        source, _ = _source(cases, rejected)
        _check(lean, source, {})
    _save(output_dir, "Discovery.lean", source)
    return ["variant_rejected" if i in rejected else "verified" for i in range(len(cases))]


def replay_inactive(cases, output_dir, lean="lean"):
    """Prove that each identified fact can vary freely with all other inputs fixed."""
    lines = ["import Std", "", "-- The replaced input is universally quantified twice.", ""]
    for i, (key, packet, draft, fact) in enumerate(cases):
        original = compile_rule(key, packet, draft)
        facts = draft["facts"]
        require(fact in facts, f"Unknown fact for {key}")
        index = list(facts).index(fact)
        params = " ".join(f"(f{j} : {kind})" for j, kind in enumerate(facts.values()))
        args = [f"f{j}" for j in range(len(facts))]
        before = " ".join(args)
        args[index] = "other"
        after = " ".join(args)
        lines.extend([f"namespace Inactive.Case{i}", original.rstrip(),
                      f"theorem independent{index} {params} (other : {facts[fact]}) :",
                      f"    Draft.{key}.supports {before} = Draft.{key}.supports {after} := by",
                      f"  unfold Draft.{key}.supports", "  grind", f"end Inactive.Case{i}", ""])
    source = "\n".join(lines)
    _check(lean, source, {})
    _save(output_dir, "Inactive.lean", source)


def _save(output_dir, name, source):
    path = Path(output_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")

def replay_requirements(cases, output_dir, lean="lean"):
    """Prove reverse implications and tautologies found by the solver."""
    lines = ["import Std", ""]
    for i, (key, packet, draft, kind) in enumerate(cases):
        original = compile_rule(key, packet, draft)
        facts = draft["facts"]
        necessary, _ = expression(draft["requires"], facts)
        params = " ".join(f"(f{j} : {typ})" for j, typ in enumerate(facts.values()))
        args = " ".join(f"f{j}" for j in range(len(facts)))
        lines.extend([f"namespace Requirement.Case{i}", original.rstrip()])
        if kind == "equivalent":
            lines.extend([f"theorem reverseImplication {params} :",
                          f"    {necessary} → Draft.{key}.supports {args} = true := by",
                          f"  unfold Draft.{key}.supports", "  grind"])
        else:
            require(kind == "tautology", "Unexpected requirement kind")
            lines.append(f"example {params} : {necessary} := by grind")
        lines.extend([f"end Requirement.Case{i}", ""])
    source = "\n".join(lines)
    _check(lean, source, {})
    _save(output_dir, "Requirements.lean", source)
