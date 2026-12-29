"""Cross-text controls for specific legal fact patterns in the overlap review."""
from itertools import product

import z3

from validation import require


def append_checks(parsed, code):
    """Check all valuations of the named switches on the specified slices.

    Bind by field name for Z3 and use the draft's input order for the Lean calls.
    A false trigger establishes no permission or converse.
    """
    proofs = {}

    def check(number, name, switches, left, right):
        names = switches.split()
        solver = z3.Solver()
        calls = []
        checks = []
        flags = {n: z3.Bool(n) for n in names}
        for key, values, condition in (left, right):
            variables, domain, trigger = parsed[key]
            require(values.keys() == variables.keys(), f"Incomplete fact mapping in pair {number}")
            solver.add(*domain)
            args = []
            for field, var in variables.items():
                value = values[field]
                solver.add(var == (flags[value] if isinstance(value, str) else value))
                args.append(str(value).lower() if type(value) is bool else str(value))
            checks.append(trigger == flags[condition])
            calls.append(f"Draft.{key}.supports {' '.join(args)} = {condition}")
        require(solver.check(z3.Not(z3.And(*checks))) == z3.unsat, f"Counterexample in pair {number}")
        for values in product((False, True), repeat=len(names)):
            require(solver.check(*(flags[k] == v for k,v in zip(names, values))) == z3.sat,
                    f"Unreachable control in pair {number}")
        cases = " <;> ".join(f"cases {n}" for n in names)
        code.append(f"theorem {name} ({switches} : Bool) :\n    {calls[0]} ∧\n    {calls[1]} := by\n"
                    f"  {cases} <;> decide +kernel")
        proofs[number] = [name]

    def witness(number, name, left, right, expected):
        solver = z3.Solver()
        statements = []
        for (key, values), result in zip((left, right), expected):
            variables, domain, trigger = parsed[key]
            require(len(values) == len(variables), f"Input drift for {number}")
            solver.add(*domain, *(v == x for v,x in zip(variables.values(), values)), trigger == result)
            args = " ".join(str(x).lower() for x in values)
            statements.append(f"Draft.{key}.supports {args} = {str(result).lower()}")
        require(solver.check() == z3.sat, f"Unreachable scenario for {number}")
        code.append(f"theorem {name} :\n    {statements[0]} ∧\n    {statements[1]} := by decide +kernel")
        proofs.setdefault(number, []).append(name)

    for title, approval, rehab in (("debtorReportAndCredit", False, False),
                                    ("approvedCreditStillReports", True, False),
                                    ("rehabilitationCreditControl", False, True)):
        witness(4628, title,
                ("R3084725L748", [True, True, True, rehab, False, 2, False]),
                ("R3099035L806", [True, True, True, approval, False, 1, 0]),
                (not rehab, not approval))

    # One individual, one opening order, a fine imposed under Penal Law §71.
    check(4608, "insolvencyPleadingAndWarrant", "pleading warrant",
          ("R3084725L629", dict(pleadingUnderThisPart="pleading", openingOrderGiven=True,
                                insolvencyProceedingsOngoing=True), "pleading"),
          ("R3099035L791", dict(openingOrderGiven=True, warrantForImprisonmentInLieuOfFine="warrant",
                                fineImposedOnThisIndividual=True, underPenalLawSection71=True,
                                underCriminalProcedureSection129A=False), "warrant"))

    # The same permit may require an accessibility assessment and still preclude
    # a demand for an unlisted document when the application is submitted.
    check(3286, "permitDocumentsAndAssessment", "demand intended",
          ("R3024042L302", dict(isPermitApplication=True, demandMadeByLicensingAuthority="demand",
                                demandMadeAtSubmission=True, itemListedInRegulations=False), "demand"),
          ("R3098661L5967", dict(isPermitApplication=True, isPublicBuilding=True, isNewBuilding=True,
                                 whollyIntendedForPeopleWithDisabilities=False,
                                 partlyIntendedForPeopleWithDisabilities="intended"), "intended"))

    # The payment company definition is common. Schedule inclusion neither
    # supplies a cause of action nor proves certification.
    check(6545, "paymentCompanyCustomerSuit", "customer service",
          ("R3099010L359", dict(paymentCompany=True, basicInitiationLicense=False,
                                customerMatter="customer", claimIsSuit=True), "customer"),
          ("R3099043L1397", dict(isService="service", bankingCorporation=False, insurerOrAgent=False,
                                 financialServicesProvider=False, paymentCompany=True), "service"))

    # Consent to insurance on another competent adult's life. Assume §42 is
    # special relative to general contract law and no further rule displaces it.
    # First replay the unsafe shared-name hypothesis for comparison.
    for title, special, consent in (("insuranceSharedName", False, False),
                                    ("insuranceScopedConsent", True, False),
                                    ("insuranceWrittenConsent", True, True)):
        witness(2464, title, ("R2974734L253", [special, True]),
                ("R3081331L207", [True, False, False, consent, False, False, False, True]),
                (not special, not consent))
    # Same authority and a covered request for the measurements. Public access
    # and request processing have independent conditions, including timeliness.
    for title, timely in (("Late", False), ("Timely", True)):
        request = ("R3087122L46", [True, True, False, timely])
        witness(928, "withinLimit" + title, ("R2935152L28", [True]*5), request, (True, not timely))
        witness(930, "exceedance" + title, ("R2935152L31", [True]*5), request, (True, not timely))

    # One separable excess unit. Assume seven days was a reasonable rejection
    # period, no rejection and a missed due date. The dealer sends a debt notice
    # on day 10, a different event from any buyer rejection. Avoid day 14 itself.
    for title, day in (("excessGoodsCollectionEarly", 12), ("excessGoodsCollectionLater", 26)):
        witness(1013, title, ("R2935355L124", [1, True, False, 0, day, 7, False, False]),
                ("R3099043L289", [True, False, True, True, False, True, 10, day]),
                (True, day == 12))

    # Assume an applicable agreement specifies a method securing accumulation
    # and the right in question is conferred by a personal provision.
    for title, waived in (("severanceMethodAndWaiver", True), ("severanceNoWaiver", False)):
        witness(2951, title, ("R3001693L93", [True, True, waived]),
                ("R3008074L148", [True, True, True, 1, 2]), (waived, True))

    # These are conditional permit cases. The regulation-specific fact is
    # stipulated, never inferred from the general permit gate or vice versa.
    for title, included in (("Missing", False), ("Included", True)):
        permit = ("R3099041L2667", [True, True, True, included])
        witness(6198, "glassMarkingPermit" + title,
                ("R3098661L5649", [True, True, True, False, False, True]), permit, (True, not included))
        witness(6225, "additionalNeedsPermit" + title,
                ("R3098661L5967", [True, True, True, False, True]), permit, (True, not included))

    return proofs
