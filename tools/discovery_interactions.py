"""Query only the shared scenarios defined in RuleInteractions.lean.

A SAT result is an example of the specified combination, including expected
overlaps. An UNSAT core refers to query assumptions within that fixture, not
to contradictory laws. No fact identities are inferred from contributor text.
"""
import z3

from discovery_solver import translate
from rule_interactions import RULES, bind, interaction_code
from validation import require


SICK = ("dayFour", "paidWork", "suitableOffer")
HIRING = ("hotelException", "refusal")
LEAVE = ("redemptionDue", "wagePayment")
FIELDS = {
    SICK: ("covered absent day withinLimit sameIllness worked wages otherPay "
           "medicalFinding partialAbility offered samePlace committee consulted").split(),
    HIRING: "hotel otherExemption voidNotice".split(),
    LEAVE: "stopped days leaveGiven paid".split(),
}


def _rule(drafts, alias, *args):
    key, signature = RULES[alias]
    draft = drafts[key]
    bind(alias, key, signature, draft)  # Fail on interface drift, as in the Lean tests.
    fields = signature.split()
    require(len(args) == len(fields), f"Check arguments for {alias}")
    for field, arg in zip(fields, args):
        kind = draft["facts"][field]
        require((kind == "Nat" and z3.is_int(arg)) or (kind == "Bool" and z3.is_bool(arg)),
                f"{key}: check interaction type for {field}")
    return translate(draft["when"], draft["facts"], dict(zip(fields, args)))


def _sick(drafts, f):
    base = _rule(drafts, "dayFour", f["covered"], f["absent"], f["day"], f["withinLimit"])
    work = _rule(drafts, "paidWork", f["covered"], f["sameIllness"], f["worked"],
                 f["wages"], f["otherPay"])
    offer = _rule(drafts, "suitableOffer", f["medicalFinding"], f["partialAbility"],
                  f["offered"], f["samePlace"], f["committee"], f["consulted"])
    outputs = dict(base=base, workExclusion=work, offerExclusion=offer,
                   sickGate=z3.And(base, z3.Not(work), z3.Not(offer)))
    for name, description, paid, offered in (
            ("neither", "neither exclusion", False, False),
            ("work", "only the paid-work exclusion", True, False),
            ("offer", "only the alternative-work offer exclusion", False, True),
            ("both", "both exclusions", True, True)):
        yield (f"sick-{name}", f"The day-four sick pay condition holds with {description}.",
               outputs, {"day-four condition": base, f"work exclusion = {paid}": work == paid,
                         f"offer exclusion = {offered}": offer == offered})


def _hiring(drafts, f):
    yes = z3.BoolVal(True)
    hotel = _rule(drafts, "hotelException", f["hotel"], yes)
    refusal = _rule(drafts, "refusal", yes, yes, yes, yes,
                    z3.Or(hotel, f["otherExemption"]), f["voidNotice"])
    outputs = dict(hotelException=hotel, hiringCase=refusal)
    yield ("hiring-control", "The hiring prohibition applies without a hotel exception.", outputs,
           {"no hotel exception": z3.Not(hotel), "hiring prohibition": refusal})
    yield ("hiring-exempt", "Hotel exception with no other exemption or void notice.", outputs,
           {"hotel exception": hotel, "no other exemption": z3.Not(f["otherExemption"]),
            "notice valid": z3.Not(f["voidNotice"])})
    yield ("hiring-overlap", "Can both the hotel exception and the hiring prohibition apply "
           "under the shared hiring assumptions?", outputs,
           {"hotel exception": hotel, "hiring prohibition": refusal})


def _leave(drafts, f):
    yes, no = z3.BoolVal(True), z3.BoolVal(False)
    due = _rule(drafts, "redemptionDue", f["stopped"], f["days"], f["leaveGiven"])
    wage = _rule(drafts, "wagePayment", f["paid"], no, yes, no)
    outputs = dict(redemptionDue=due, wagePayment=wage)
    for name, paid in (("unpaid", False), ("paid", True)):
        yield (f"leave-{name}", f"Leave redemption due and {name}. Check wage classification.",
               outputs, {"redemption due": due, f"paid = {paid}": f["paid"] == paid})


def _values(model, terms):
    values = {}
    for name, term in terms.items():
        value = model.eval(term, model_completion=True)
        values[name] = z3.is_true(value) if z3.is_bool(term) else value.as_long()
    return values


def scan(drafts, timeout_ms=5000):
    """Skip incomplete groups for subset scans. Return one record per query."""
    results = []
    for group, queries in ((SICK, _sick), (HIRING, _hiring), (LEAVE, _leave)):
        keys = [RULES[alias][0] for alias in group]
        if not all(key in drafts for key in keys):
            continue
        facts = {n: z3.Int(n) if n in ("day", "days") else z3.Bool(n) for n in FIELDS[group]}
        for name, description, outputs, assumptions in queries(drafts, facts):
            solver = z3.Solver()
            solver.set(timeout=timeout_ms)
            for term in facts.values():
                if z3.is_int(term):
                    solver.add(term >= 0)
            for label, condition in assumptions.items():
                solver.assert_and_track(condition, label)
            status = solver.check()
            row = dict(name=name, keys=keys, description=description, status=str(status))
            if status == z3.sat:
                model = solver.model()
                row.update(input=_values(model, facts), outputs=_values(model, outputs))
            elif status == z3.unsat:
                row["core"] = sorted(label.decl().name() for label in solver.unsat_core())
            else:
                row["reason"] = solver.reason_unknown()
            results.append(row)
    return results


def _literal(value):
    require(type(value) is bool or (type(value) is int and value >= 0),
            "Expected a Bool or Nat in interaction witness")
    return str(value).lower()


def lean_code(queue, drafts_path, results):
    """Replay SAT outputs and check the hotel exclusion over all Boolean inputs."""
    chunks = [interaction_code(queue, drafts_path), "namespace Interaction"]
    for i, row in enumerate(results):
        if row["name"] == "hiring-overlap" and row["status"] == "unsat":
            chunks.append("""example (hotel otherExemption voidNotice : Bool) :
    ¬ (hotelException hotel true = true ∧ hiringCase hotel otherExemption voidNotice = true) := by
  cases hotel <;> cases otherExemption <;> cases voidNotice <;> decide +kernel""")
        if row["status"] != "sat":
            continue
        facts, outputs = row["input"], row["outputs"]
        group = next(g for g in FIELDS if [RULES[alias][0] for alias in g] == row["keys"])
        args = [_literal(facts[field]) for field in FIELDS[group]]
        if group == SICK:
            fields = ", ".join(f"{k} := {v}" for k, v in zip(FIELDS[group], args))
            chunks.append(f"def witness{i} : SickCase := {{ {fields} }}")
            for predicate in ("base", "workExclusion", "offerExclusion", "sickGate"):
                chunks.append(f"example : {predicate} witness{i} = {_literal(outputs[predicate])} "
                              ":= by decide +kernel")
        elif group == HIRING:
            chunks.append(f"example : hotelException {args[0]} true = "
                          f"{_literal(outputs['hotelException'])} := by decide +kernel")
            chunks.append(f"example : hiringCase {' '.join(args)} = "
                          f"{_literal(outputs['hiringCase'])} := by decide +kernel")
        else:
            chunks.append(f"example : leaveCase {' '.join(args)} = "
                          f"({_literal(outputs['redemptionDue'])}, {_literal(outputs['wagePayment'])}) "
                          ":= by decide +kernel")
    return "\n".join([*chunks, "end Interaction", ""])
