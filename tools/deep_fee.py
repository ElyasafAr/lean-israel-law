"""2026 single-relief filings. Court capacity follows the primary remedy."""
import z3

from validation import require


def append_checks(parsed, code):
    # No fee exemption, transitional provision, fee displacement or joined claim.
    # Cases are selected on the substantive relief, independently of the fee.
    # For para 6 the underlying competence is an input (Arbitration Law §1).
    # Only the §194 application actually in District Court is priced here.
    scenarios = [
        ("companyLiquidation", 4, False),
        ("individualOpening", 5, False),
        ("individualArrangement", 5, False),
        ("corporateOpening", 5, False),
        ("corporateArrangement", 5, False),
        ("bondEnforcement", 5, False),
        ("awardChallenge", 6, None),
        ("protectedRent", 9, True),
    ]

    def instantiate(line, *args):
        variables, domain, trigger = parsed[f"R2996634L{line}"]
        pairs = [(x, z3.BoolVal(a) if type(a) is bool else z3.IntVal(a) if type(a) is int else a)
                 for x, a in zip(variables.values(), args, strict=True)]
        return z3.substitute(z3.And(*domain, trigger), *pairs)

    amount, choice = z3.Ints("fee_amount fee_subject")
    competence = z3.Bool("fee_award_competence")
    solver = z3.Solver()
    solver.add(amount >= 0, choice >= 0, choice < len(scenarios))
    para = z3.Sum([z3.If(choice == i, p, 0) for i, (_, p, _) in enumerate(scenarios)])
    tribunal = z3.Or(*(z3.And(choice == i, competence if c is None else c)
                       for i, (_, _, c) in enumerate(scenarios)))
    text = z3.And(tribunal, amount == 285, para >= 1, para <= 15)
    draft = instantiate(281, 2026, tribunal, para, amount, False, False)
    require(solver.check(para == 5) == z3.sat and solver.check(tribunal, para <= 5) == z3.unsat
            and solver.check(text != draft) == z3.unsat,
            "Fee jurisdiction or carve-out drift")
    for i, (_, p, _) in enumerate(scenarios):
        require(solver.check(choice == i, para == p) == z3.sat, "Unreachable fee scenario")
    for p, available in [(4, False), (5, False), (6, True), (9, True)]:
        require(solver.check(para == p, draft) == (z3.sat if available else z3.unsat),
                f"Unexpected tribunal branch {p}")
    require(solver.check(para == 6, z3.Not(competence), draft) == z3.unsat,
            "Unqualified award challenge")
    code.append("""
-- One competent primary application. A case heard by a magistrate acting
-- as the rental tribunal is distinguished from a Magistrates' Court filing.
inductive FeeSubject where
    | companyLiquidation | individualOpening | individualArrangement
    | corporateOpening | corporateArrangement | bondEnforcement
    | awardChallenge (tribunalCompetent : Bool) | protectedRent

def feeParagraph : FeeSubject → Nat
    | .companyLiquidation => 4
    | .awardChallenge _ => 6
    | .protectedRent => 9
    | _ => 5

def feeTribunalSubject : FeeSubject → Bool
    | .protectedRent => true
    | .awardChallenge competent => competent
    | _ => false

-- Counterfactual: remove only the draft's express paragraph-five guard.
def feeItemFiveText (s : FeeSubject) (nis : Nat) : Bool :=
  feeTribunalSubject s && decide (1 ≤ feeParagraph s ∧ feeParagraph s ≤ 15 ∧ nis = 285)

theorem feeNoTribunalRoute (s : FeeSubject)
    (h : feeParagraph s = 4 ∨ feeParagraph s = 5) :
    feeTribunalSubject s = false := by
  cases s <;> simp [feeParagraph, feeTribunalSubject] at *

theorem feeGuardRedundant (s : FeeSubject) (nis : Nat) :
    Draft.R2996634L281.supports 2026 (feeTribunalSubject s) (feeParagraph s) nis false false =
    feeItemFiveText s nis := by
  cases s <;> simp [feeItemFiveText, feeTribunalSubject, feeParagraph, Draft.R2996634L281.supports]

theorem feeEndpointsAndRent (competent : Bool) :
    feeItemFiveText .companyLiquidation 285 = false ∧
    feeItemFiveText (.awardChallenge competent) 285 = competent ∧
    feeItemFiveText .protectedRent 285 = true := by
  cases competent <;> decide +kernel
""")
    # Check tariff uniqueness over arbitrary amounts at the proper courts.
    # Paragraph 4 liquidation, paragraph 5 alternatives, and para 9 control.
    routes = [
        (290, [True, True, False, 2026, amount], 1363),
        (276, [2026, True, True, False, False, False, amount, False, False], 1656),
        (277, [2026, True, True, True, amount, False, False], 1065),
        (291, [True, True, 2026, amount], 1656),
        (281, [2026, True, 9, amount, False, False], 285),
    ]
    claims = []
    for line, args, nis in routes:
        pred = instantiate(line, *args)
        require(solver.check(pred) == z3.sat and solver.check(pred != (amount == nis)) == z3.unsat,
                f"Schedule amount drift in line {line}")
        inputs = " ".join("n" if a is amount else str(a).lower() for a in args)
        claims.append(f"(Draft.R2996634L{line}.supports {inputs} = true ↔ n = {nis})")
    defs = ", ".join(f"Draft.R2996634L{line}.supports" for line, _, _ in routes)
    code.append("theorem feeCourtAmounts (n : Nat) :\n    " + " ∧\n    ".join(claims)
                + " := by\n  simp [" + defs + "]")
    return {"gap_R2996634L281_2": ["feeNoTribunalRoute", "feeGuardRedundant",
                                  "feeEndpointsAndRent", "feeCourtAmounts"]}
