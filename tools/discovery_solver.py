"""Optional Z3 analysis of the same closed expressions used by the Lean compiler."""
import ast
import operator
import re

import z3

from rule_drafts import expression


_OPERATORS = {
    ast.Add: operator.add, ast.Mult: operator.mul,
    ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Eq: operator.eq, ast.NotEq: operator.ne,
}
_FLIPS = {ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Lt: ast.LtE, ast.LtE: ast.Lt}


def translate(text, facts, variables):
    """Translate a typed predicate. Callers constrain every Nat symbol to be >= 0."""
    expression(text, facts)  # Reject anything outside the draft compiler's language.

    def emit(node):
        if isinstance(node, ast.Name):
            return variables[node.id]
        if isinstance(node, ast.Constant):
            return z3.IntVal(node.value)
        if isinstance(node, ast.BoolOp):
            combine = z3.And if isinstance(node.op, ast.And) else z3.Or
            return combine(*(emit(child) for child in node.values))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return z3.Not(emit(node.operand))
        if isinstance(node, ast.BinOp):
            return _OPERATORS[type(node.op)](emit(node.left), emit(node.right))
        if isinstance(node, ast.Compare):
            return _OPERATORS[type(node.ops[0])](emit(node.left), emit(node.comparators[0]))
        raise ValueError("Unsupported discovery expression")

    return emit(ast.parse(text, mode="eval").body)


def _variants(text):
    tree = ast.parse(text, mode="eval").body
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and type(node.ops[0]) in _FLIPS:
            old = node.ops[0]
            node.ops[0] = _FLIPS[type(old)]()
            variant = ast.unparse(tree)
            if len(variant) > 512:
                # unparse inserts spaces. Shrink only if the entire parsed tree is identical.
                compact = re.sub(r" *([<>=!+*]+) *", r"\1", variant)
                if ast.dump(ast.parse(compact, mode="eval").body) == ast.dump(tree):
                    variant = compact
            yield variant
            node.ops[0] = old


def _constant(value):
    if z3.is_true(value) or z3.is_false(value):
        return z3.is_true(value)
    return value.as_long()


def _inputs(model, variables):
    return {name: _constant(model.eval(symbol, model_completion=True))
            for name, symbol in variables.items()}


def _requirement(solver, when, necessary, variables):
    status = solver.check(when, z3.Not(necessary))
    result = {"necessary": str(status), "requirement_kind": "unknown"}
    if status == z3.sat:
        result.update(requirement_kind="invalid", counterexample=_inputs(solver.model(), variables))
    elif status == z3.unsat:
        nontrivial = solver.check(z3.Not(necessary))
        if nontrivial == z3.unsat:
            result["requirement_kind"] = "tautology"
        elif nontrivial == z3.sat:
            reverse = solver.check(necessary, z3.Not(when))
            if reverse == z3.unsat:
                result["requirement_kind"] = "equivalent"
            elif reverse == z3.sat:
                result["requirement_kind"] = "weaker"
    return result


def _witness(when, changed, variables, domain, examples, timeout_ms):
    search = z3.Optimize()
    search.set(timeout=timeout_ms)
    search.add(*domain, when != changed)
    # Minimize the number of facts changed from the closest supplied example.
    # Break ties by total magnitude, then in declaration order for stable reports.
    distance = z3.Int("distance")
    search.add(z3.Or(*[
        distance == z3.Sum([z3.If(symbol == row[name], 0, 1)
                            for name, symbol in variables.items()])
        for row in examples
    ]))
    search.minimize(distance)
    sizes = [z3.If(symbol, 1, 0) if z3.is_bool(symbol) else symbol
             for symbol in variables.values()]
    search.minimize(z3.Sum(sizes))
    for size in sizes:
        search.minimize(size)
    status = search.check()
    if status == z3.unsat:
        return {"status": "equivalent"}
    if status != z3.sat:
        return {"status": "unknown"}
    model = search.model()
    return {"status": "witness", "input": _inputs(model, variables),
            "original": _constant(model.eval(when))}


def analyze(draft, timeout_ms=5000):
    """Analyze one validated rule over all nonnegative integers and Boolean facts."""
    facts = draft["facts"]
    variables = {name: (z3.Bool if kind == "Bool" else z3.Int)(f"f{i}")
                 for i, (name, kind) in enumerate(facts.items())}
    domain = [symbol >= 0 for symbol in variables.values() if z3.is_int(symbol)]
    when = translate(draft["when"], facts, variables)
    necessary = translate(draft["requires"], facts, variables)
    solver = z3.Solver()
    solver.set(timeout=timeout_ms)
    solver.add(*domain)
    result = {**_requirement(solver, when, necessary, variables),
              "inactive": [], "unknown_facts": [], "mutations": []}

    # Hold all other facts fixed and ask whether changing just this one can
    # ever change support. No additional relationships between facts are assumed.
    other = z3.Int("other")
    solver.add(other >= 0)
    for name, symbol in variables.items():
        replacement = z3.Not(symbol) if z3.is_bool(symbol) else other
        status = solver.check(when != z3.substitute(when, (symbol, replacement)))
        if status == z3.unsat:
            result["inactive"].append(name)
        elif status == z3.unknown:
            result["unknown_facts"].append(name)

    examples = [example["input"] for example in draft["examples"]]
    bindings = []
    for example, row in zip(draft["examples"], examples):
        pairs = [(symbol, (z3.BoolVal if z3.is_bool(symbol) else z3.IntVal)(row[name]))
                 for name, symbol in variables.items()]
        expected = example["supports"]
        if _constant(z3.simplify(z3.substitute(when, *pairs))) != expected:
            raise ValueError("Original rule disagrees with a supplied example")
        bindings.append((pairs, expected))

    for text in _variants(draft["when"]):
        # A generated condition can expand during unparsing. Stay inside the
        # compiler's limits even when the input itself was a valid draft.
        if len(text) > 512:
            result["mutations"].append({"variant": text, "status": "unknown",
                                        "reason": "variant exceeds the draft expression length limit"})
            continue
        changed = translate(text, facts, variables)
        if any(_constant(z3.simplify(z3.substitute(changed, *pairs))) != expected
               for pairs, expected in bindings):
            outcome = {"status": "covered"}
        elif expression(text, facts)[0] == expression(draft["requires"], facts)[0]:
            outcome = {"status": "unknown", "reason": "variant duplicates the required condition"}
        else:
            outcome = _witness(when, changed, variables, domain, examples, timeout_ms)
            if outcome["status"] == "witness":
                outcome["necessary"] = str(solver.check(changed, z3.Not(necessary)))
        result["mutations"].append({"variant": text, **outcome})
    return result
