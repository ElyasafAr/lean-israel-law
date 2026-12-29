"""Four-outcome comparison against the 10,639-rule release with one clock alignment."""
from collections import Counter

import z3

from corpus_interactions import probe
from interaction_screen import terms
from rule_drafts import compile_rule
from validation import require


CLOCK = "R3079892L118"
USUAL = "businessDaysFromUsualDeliveryToAction"
PERSONAL = "businessDaysFromPersonalDeliveryToAction"
ELAPSED = "businessDaysFromDeliveryToAction"
U = "deliveredInUsualManner"
P = "deliveredPersonallyToRegisteredAddress"


def clock_alignment(versions, formulas, matches, lines):
    """Old notice tested both deliveries plus one elapsed-day count. Align to the later delivery."""
    old, new = versions.values()
    prior, prior_domain, p = formulas["Prior"]
    current, current_domain, q = formulas["Current"]
    require(prior.keys() - current.keys() == {U, P, ELAPSED} and
            current.keys() - prior.keys() == {USUAL, PERSONAL}, "Changed delivery schema")
    solver = z3.Solver()
    solver.set(timeout=5000)
    solver.add(*prior_domain, *current_domain, *(prior[a] == current[b] for a, b in matches))
    u, v, days = current[USUAL], current[PERSONAL], prior[ELAPSED]
    # Compare in both directions. Missing delivery is encoded as zero days in the new schema.
    push_back = [prior[U], prior[P], days == z3.If(u <= v, u, v)]
    forward = [u == z3.If(prior[U], days, 0), v == z3.If(prior[P], days, 0)]
    for mapping in (push_back, forward):
        require(solver.check(*mapping, p != q) == z3.unsat, "Change under aligned delivery clocks")
    for outcome in (True, False):
        require(solver.check(*push_back, p == outcome, q == outcome) == z3.sat,
                "Missing delivery outcome")
    # Generate the argument order from names rather than relying on JSON member order.
    def theorem(name, domain, before, after):
        variables = {k:f"x{i}" for i, k in enumerate(domain["facts"])}
        params = " ".join(f"({variables[k]} : {kind})" for k, kind in domain["facts"].items())
        left = " ".join((variables | before(variables))[k] for k in old["facts"])
        right = " ".join((variables | after(variables))[k] for k in new["facts"])
        lines.append(f"theorem {name} {params} : Draft.Prior.supports {left} = "
                     f"Draft.Current.supports {right} := by")
    theorem("laterDelivery", new,
            lambda x: {U: "true", P: "true", ELAPSED: f"(min {x[USUAL]} {x[PERSONAL]})"},
            lambda x: {})
    lines.append("  simp [Draft.Prior.supports, Draft.Current.supports, Nat.le_min]")
    theorem("missingDelivery", old, lambda x: {},
            lambda x: {USUAL: f"(if {x[U]} then {x[ELAPSED]} else 0)",
                       PERSONAL: f"(if {x[P]} then {x[ELAPSED]} else 0)"})
    lines.append(f"  cases x{list(old['facts']).index(U)} <;> cases x{list(old['facts']).index(P)} <;> "
                 "simp [Draft.Prior.supports, Draft.Current.supports]")
    return dict(assumption="The earlier elapsed-day count starts at the later delivery. "
                           "A missing delivery has zero elapsed days in the two-clock model.",
                proof=["laterDelivery", "missingDelivery"])


def compare(drafts, packets, previous, revised):
    lines = ["import Std", "namespace Revision29"]
    rows = {}
    for i, key in enumerate(sorted(revised)):
        left, right = previous[key], drafts[key]
        versions = {"Prior": left, "Current": right}
        lines.append(f"namespace {key}")
        formulas = {}
        for label, record in versions.items():
            source = compile_rule(key, packets[key], record)
            lines.append(source.replace("Draft." + key, "Draft." + label))
            formulas[label] = terms(label, record)
        matches = [[n, n] for n, t in sorted(left["facts"].items()) if right["facts"].get(n) == t]
        models = probe(tuple(versions), versions, formulas, matches, i, lines)
        lost, gained = models["10"] is not None, models["01"] is not None
        outcome = {(True, True): "both", (True, False): "narrower", (False, True): "broader",
                   (False, False): "equivalent"}[lost, gained]
        row = dict(proof=i, outcome=outcome, links=matches, models=models,
                   removed=sorted(left["facts"].keys() - right["facts"].keys()),
                   added=sorted(right["facts"].keys() - left["facts"].keys()))
        if key == CLOCK:
            # Preserve the unconstrained same-name screen as a control. Its day counts are independent.
            row["clock"] = clock_alignment(versions, formulas, matches, lines)
            row["nameOnly"] = dict(outcome=outcome, models=models)
            row["outcome"] = "equivalent"
            row.pop("models")
        else:
            require(len(matches) == len(left["facts"]) == len(right["facts"]),
                    f"Review changed input mapping for {key}")
        rows[key] = row
        lines.append(f"end {key}")
    lines.append("end Revision29")
    return dict(summary=Counter(r["outcome"] for r in rows.values()), rules=rows), lines
