"""A small, closed language for testing one sufficient condition from a provision.

Only typed operators, indexed variables and bounded numerals enter the Lean source.
Contributor prose, quotes and identifiers are data, never executable Lean.
"""
import ast
import json
import re

from validation import require

MAX_EXAMPLES = 24


def unique_fields(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON field")
    return result


def read_draft(path):
    require(path.stat().st_size <= 32768, "Draft exceeds 32 KiB")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


def expression(text, facts):
    """Typecheck the expression and emit a Lean proposition with no source interpolation."""
    require(isinstance(text, str) and 0 < len(text) <= 512, "Expected a short condition")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Invalid condition: {text}") from exc
    require(sum(1 for _ in ast.walk(tree)) <= 100, "Split this condition into smaller rules")
    used = set()

    def emit(node, kind):
        if isinstance(node, ast.Name):
            require(facts.get(node.id) == kind, f"Unknown or mistyped {kind} fact: {node.id}")
            used.add(node.id)
            name = "f" + str(list(facts).index(node.id))
            return f"({name} = true)" if kind == "Bool" else name
        if kind == "Bool":
            if isinstance(node, ast.BoolOp):
                op = " ∧ " if isinstance(node.op, ast.And) else " ∨ "
                return "(" + op.join(emit(child, kind) for child in node.values) + ")"
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
                return "(¬ " + emit(node.operand, kind) + ")"
            if isinstance(node, ast.Compare) and len(node.ops) == 1:
                op = {ast.Gt: ">", ast.GtE: "≥", ast.Lt: "<", ast.LtE: "≤",
                      ast.Eq: "=", ast.NotEq: "≠"}.get(type(node.ops[0]))
                if op:
                    return f"({emit(node.left, 'Nat')} {op} {emit(node.comparators[0], 'Nat')})"
        if kind == "Nat":
            if isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value <= 10**9:
                return f"({node.value} : Nat)"
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mult)):
                if isinstance(node.op, ast.Mult):
                    require(isinstance(node.right, ast.Constant), "Multiply only by a constant on the right")
                op = "+" if isinstance(node.op, ast.Add) else "*"
                return f"({emit(node.left, kind)} {op} {emit(node.right, kind)})"
        raise ValueError(f"Unsupported {kind} expression: {text}")

    prop = emit(tree.body, "Bool")
    require(used, "A condition must use a fact")
    return prop, used


def compile_rule(key, packet, record):
    require(re.fullmatch(r"R[1-9][0-9]*L[1-9][0-9]*", key), "Invalid source key")
    require(isinstance(record, dict) and record.keys() == template(packet).keys(),
            "Use the exact draft fields. Approval belongs in the separate review process")
    require(record["source"] == packet["source"], "Source changed. Read the new text before redrafting")
    for field in ("quote", "effect", "limits"):
        value = record[field]
        require(isinstance(value, str) and len(value.strip()) >= 5, f"Missing {field}")
    require(record["quote"] in packet["text"], "Quote must be copied from the assigned section")
    facts = record["facts"]
    require(isinstance(facts, dict) and 1 <= len(facts) <= 12, "Use between 1 and 12 facts")
    for name, kind in facts.items():
        require(re.fullmatch(r"[a-z][A-Za-z0-9_]{0,63}", name) and kind in ("Bool", "Nat"),
                f"Invalid fact or type: {name}")
    condition, used = expression(record["when"], facts)
    require(used == set(facts), "Use every declared fact in the condition")
    necessary, _ = expression(record["requires"], facts)
    require(necessary != condition, "Give a separate necessary condition for the proof")
    params = " ".join(f"(f{i} : {kind})" for i, kind in enumerate(facts.values()))
    args = " ".join(f"f{i}" for i in range(len(facts)))
    lines = [f"namespace Draft.{key}",
             f"def supports {params} : Bool := decide {condition}",
             f"theorem necessary {params} : supports {args} = true → {necessary} := by",
             "  simp only [supports, decide_eq_true_eq]",
             "  grind"]
    examples = record["examples"]
    require(isinstance(examples, list) and 2 <= len(examples) <= MAX_EXAMPLES,
            f"Supply 2–{MAX_EXAMPLES} examples")
    outcomes = set()
    for example in examples:
        require(isinstance(example, dict) and example.keys() == {"input", "supports"} and
                isinstance(example["input"], dict) and example["input"].keys() == facts.keys() and
                type(example["supports"]) is bool, "Each example needs every input and a boolean supports")
        values = []
        for name, kind in facts.items():
            x = example["input"][name]
            require((kind == "Bool" and type(x) is bool) or
                    (kind == "Nat" and type(x) is int and 0 <= x <= 10**9), f"Bad input for {name}")
            values.append(str(x).lower())
        outcomes.add(example["supports"])
        lines.append(f"example : supports {' '.join(values)} = {str(example['supports']).lower()} := by decide +kernel")
    require(outcomes == {True, False}, "Include both a case and a counterexample")
    lines.append(f"end Draft.{key}")
    return "\n".join(lines) + "\n"


def template(packet):
    return dict(source=packet["source"], quote="", effect="", limits="", facts={},
                when="", requires="", examples=[])
