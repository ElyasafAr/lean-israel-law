"""Independent interpretation of the decimal draft language in this snapshot.

The reference path has its own lexer and precedence parser. It never evaluates
source as Python or emits contributor text into Lean. Production translation
enters only as the system under test in analyze(). These checks start at the
typed draft. They make no claim about its fidelity to the Hebrew provision.
"""
from dataclasses import dataclass
from itertools import chain
import re

import z3

import discovery_solver


_TOKEN = re.compile(r"[a-z][A-Za-z0-9_]*|[0-9]+|==|!=|<=|>=|[()<>+*]")
_PREC = {"or": 1, "and": 2, "not": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
         "==": 4, "!=": 4, "+": 5, "*": 6}
_CONVERSE = {"<": "<=", "<=": "<", ">": ">=", ">=": ">",
             "==": "!=", "!=": "==", "and": "or", "or": "and"}
_LEAN = {"or": "∨", "and": "∧", "==": "=", "!=": "≠", "<=": "≤", ">=": "≥"}


@dataclass(frozen=True)
class Term:
    op: str
    kind: str
    value: object = None
    args: tuple = ()


def _tokens(text):
    result = []
    end = 0
    for token in _TOKEN.finditer(text):
        if text[end:token.start()].strip():
            raise ValueError("Unknown reference token")
        result.append(token)
        end = token.end()
    if text[end:].strip():
        raise ValueError("Unknown reference token")
    return result


def _parse(text, facts):
    """Bind not below comparison, and above or. Only arithmetic associates left."""
    stream = [t.group() for t in _tokens(text)] + [None]
    pos = 0

    def parse(minimum):
        nonlocal pos
        atom = stream[pos]
        if atom is None:
            raise ValueError("Missing operand")
        pos += 1
        if atom == "(":
            left = parse(1)
            if stream[pos] != ")":
                raise ValueError("Unbalanced parentheses")
            pos += 1
        elif atom == "not":
            child = parse(_PREC["not"])
            if child.kind != "Bool":
                raise ValueError("Expected Boolean negation")
            left = Term("not", "Bool", args=(child,))
        elif atom.isdecimal():
            if int(atom) > 10**9:
                raise ValueError("Numeral too large")
            left = Term("number", "Nat", int(atom))
        elif atom in facts and facts[atom] in ("Bool", "Nat") and atom not in _PREC:
            left = Term("fact", facts[atom], atom)
        else:
            raise ValueError(f"Unknown operand {atom!r}")
        while _PREC.get(stream[pos], 0) >= minimum:
            op = stream[pos]
            pos += 1
            if op == "not":
                raise ValueError("Unexpected infix negation")
            logical = op in ("or", "and")
            right = parse(_PREC[op] if logical else _PREC[op] + 1)
            expected = "Bool" if logical else "Nat"
            if left.kind != expected or right.kind != expected:
                raise ValueError(f"Incorrect operand type for {op}")
            if op == "*" and right.op != "number":
                raise ValueError("Expected numeric multiplier")
            left = Term(op, "Nat" if op in ("+", "*") else "Bool", args=(left, right))
        return left

    result = parse(1)
    if stream[pos] is not None or result.kind != "Bool":
        raise ValueError("Expected complete Boolean condition")
    return result


def lean(text, facts):
    """Render the reference expression as a proposition over indexed arguments."""
    index = {name: f"f{i}" for i, name in enumerate(facts)}

    def render(term):
        if term.op == "fact":
            var = index[term.value]
            return f"({var} = true)" if term.kind == "Bool" else var
        if term.op == "number":
            return f"({term.value} : Nat)"
        if term.op == "not":
            return f"(¬ {render(term.args[0])})"
        a, b = term.args
        return f"({render(a)} {_LEAN.get(term.op, term.op)} {render(b)})"

    return render(_parse(text, facts))


def _interpret(term, env, symbolic=False):
    op = term.op
    if op == "fact":
        return env[term.value]
    if op == "number":
        return z3.IntVal(term.value) if symbolic else term.value
    a = _interpret(term.args[0], env, symbolic)
    if op == "not":
        return z3.Not(a) if symbolic else not a
    b = _interpret(term.args[1], env, symbolic)
    # Use conditional selection and integer successor in the reference encoding.
    if op == "and":
        return z3.If(a, b, False) if symbolic else a and b
    if op == "or":
        return z3.If(a, True, b) if symbolic else a or b
    if op == "<":
        return a + 1 <= b
    if op == ">":
        return b + 1 <= a
    if op == "<=":
        return a <= b
    if op == ">=":
        return b <= a
    if op == "==":
        return a == b
    if op == "!=":
        return z3.Not(a == b) if symbolic else a != b
    if op == "+":
        return a + b
    if op == "*":
        return b * a
    raise ValueError(f"Unknown operator {op}")


def evaluate(text, facts, inputs):
    """Evaluate using exact Python integers and strict typed inputs."""
    if inputs.keys() != facts.keys():
        raise ValueError("Incorrect reference input fields")
    for name, value in inputs.items():
        if facts[name] == "Bool":
            if type(value) is not bool:
                raise ValueError("Invalid Boolean")
        elif type(value) is not int or value < 0:
            raise ValueError("Invalid natural number")
    return _interpret(_parse(text, facts), inputs)


def _variants(text, facts):
    """Change a single token occurrence. A repeated fact can have multiple sites."""
    for token in _tokens(text):
        old = token.group()
        if old in _CONVERSE:
            new = _CONVERSE[old]
            kind = "connective" if old in ("and", "or") else (
                "equality" if old in ("==", "!=") else "boundary")
        elif facts.get(old) == "Bool":
            new, kind = "not " + old, "polarity"
        else:
            continue
        yield kind, text[:token.start()] + new + text[token.end():]


class Counterexample(ValueError):
    """A concrete failure of an author-supplied assertion."""
    def __init__(self, field, message, inputs, expected, actual):
        super().__init__(message)
        self.field = field
        self.inputs = inputs
        self.expected = expected
        self.actual = actual


def analyze(draft, timeout_ms=5000, *, extra_variants=()):
    """Check production Z3 against the reference and return reproducible probes.

    Counts are per mutation site. A missed mutant differs on the full domain
    but agrees with every submitted example. Retain each such gap and prefer
    the first of them when selecting the representative witness.
    """
    facts, examples = draft["facts"], draft["examples"]
    symbols = {name: (z3.Bool if typ == "Bool" else z3.Int)(f"v{i}")
               for i, (name, typ) in enumerate(facts.items())}
    solver = z3.Solver()
    solver.set(timeout=timeout_ms)
    solver.add(*(x >= 0 for x in symbols.values() if z3.is_int(x)))

    def witness(*clauses):
        status = solver.check(*clauses)
        if status == z3.unknown:
            raise ValueError(f"Reference check indeterminate: {solver.reason_unknown()}")
        if status == z3.unsat:
            return None
        model = solver.model()
        return {name: z3.is_true(model.eval(x, model_completion=True)) if z3.is_bool(x)
                else model.eval(x, model_completion=True).as_long() for name, x in symbols.items()}

    predicates = {}
    for field in ("when", "requires"):
        text = draft[field]
        ref = _interpret(_parse(text, facts), symbols, True)
        production = discovery_solver.translate(text, facts, symbols)
        disagreement = witness(ref != production)
        if disagreement is not None:
            raise ValueError(f"Production mismatch in {field}: {disagreement}")
        predicates[field] = production

    text = draft["when"]
    original = predicates["when"]
    invalid = witness(original, z3.Not(predicates["requires"]))
    if invalid is not None:
        raise Counterexample("requires", "Claimed requirement is not necessary. "
                             "Here 'when' holds but 'requires' fails.", invalid, True, False)
    for i, example in enumerate(examples, 1):
        actual = evaluate(text, facts, example["input"])
        if actual is not example["supports"]:
            raise Counterexample("examples", f"Reference disagrees with a supplied example (#{i}).",
                                 example["input"], example["supports"], actual)
    probes = []
    for state in (True, False):
        inputs = witness(original == state)
        if inputs is None or evaluate(text, facts, inputs) is not state:
            raise ValueError(f"Missing or inconsistent probe for {state}")
        probes.append(dict(input=inputs, supports=state))

    result = dict(probes=probes, examples=len(examples), mutations=0, detected=0,
                  equivalent=0, missed=0, gaps=[], witness=None)
    for kind, variant in chain(_variants(text, facts), extra_variants):
        changed = _parse(variant, facts)
        result["mutations"] += 1
        inputs = witness(original != _interpret(changed, symbols, True))
        if inputs is None:
            result["equivalent"] += 1
            continue
        result["detected"] += 1
        expected, actual = evaluate(text, facts, inputs), _interpret(changed, inputs)
        if expected == actual:
            raise ValueError("Mutation witness failed concrete replay")
        missed = all(_interpret(changed, e["input"]) == e["supports"] for e in examples)
        result["missed"] += int(missed)
        case = dict(when=variant, input=inputs, supports=expected,
                    mutant=actual, kind=kind)
        if missed:
            result["gaps"].append(case)
        if result["witness"] is None or (missed and result["missed"] == 1):
            result["witness"] = case
    if result["witness"] is None:
        raise ValueError("No meaningful mutation found")
    return result
