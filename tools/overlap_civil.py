"""Paired scope checks for three complementary provisions in the overlap review."""
import z3

from validation import require


def append_checks(parsed, code):
    # 1027. Test the Sale Law default and both limbs of performance separately.
    a, da, default = parsed["R2935355L20"]
    b, db, incomplete = parsed["R2935355L34"]
    s = z3.Solver()
    s.add(*da, *db, a["sale"], b["sale"], b["performanceDue"])
    scope = z3.Not(z3.Or(a["specialProvisionElsewhere"], a["contraryIntention"]))
    missing = z3.Or(z3.Not(b["delivered"]), z3.Not(b["ownershipTransferred"]))
    require(s.check(z3.And(default, incomplete) != z3.And(scope, missing)) == z3.unsat,
            "Sale default and due performance mismatch")
    require(all(s.check(default, b["delivered"] == delivered, b["ownershipTransferred"] == title,
                        incomplete == (not (delivered and title))) == z3.sat
                for delivered in (False, True) for title in (False, True)) and
            s.check(z3.Not(default), incomplete) == z3.sat, "Missing sale controls")

    # 1575. The named-child permit removes one bar. It need not remove the weekly cap.
    a, da, over = parsed["R2963236L144"]
    b, db, permit = parsed["R2963236L46"]
    s = z3.Solver()
    age, minutes = a["ageYears"], a["weeklyMinutes"]
    s.add(*da, *db, age == b["ageYears"], a["coveredEmployment"], b["coveredActivity"],
          b["permitForThisChild"], b["permitTimeLimited"], b["workWithinPermitPeriod"],
          z3.Not(b["duringSchoolHours"]))
    require(s.check(z3.And(permit, over) != z3.And(age < 15, minutes > 2400)) == z3.unsat
            and s.check(age == 14, minutes == 2400, permit, z3.Not(over)) == z3.sat
            and s.check(age == 14, minutes == 2401, permit, over) == z3.sat,
            "Performance permit and weekly ceiling controls changed")

    # 3371. Section 23(a) application, recorded objection by a minor with an appointed guardian.
    a, da, barred = parsed["R3024225L111"]
    b, db, refer = parsed["R3024225L790"]
    s = z3.Solver()
    age, approval = a["minorAge"], a["approvalDay"]
    s.add(*da, *db, age == b["minorAge"], a["wordingGovernsUse"], a["supportedAtParentsTable"],
          a["hasIncome"], a["usesAssetNotIncome"], a["forFamilyHousehold"],
          z3.Not(a["forMinorsOwnNeeds"]), z3.Not(a["regulationAllows"]), z3.Not(a["takenOut"]),
          a["useDay"] == 10, b["requestFiledWithGuardianGeneral"], z3.Not(b["principalOrAdultWardObjection"]),
          b["minorWithGuardianObjects"])
    require(s.check(z3.And(refer, barred) != z3.And(age >= 16, age < 18,
                                                    z3.Or(approval == 0, approval > 10))) == z3.unsat
            and s.check(age == 15, approval == 0, z3.Not(refer), barred) == z3.sat
            and s.check(age == 16, approval == 0, refer, barred) == z3.sat
            and s.check(age == 17, approval == 9, refer, z3.Not(barred)) == z3.sat
            and s.check(age == 17, approval == 11, refer, barred) == z3.sat,
            "Referral and prior approval controls changed")

    code.append("""
-- One due sale. Failing the default test yields no conclusion about another source of duty.
theorem saleDefaultPerformance (special contrary delivered title : Bool) :
    (Draft.R2935355L20.supports true special contrary = true ∧
     Draft.R2935355L34.supports true true delivered title = true) ↔
    (special = false ∧ contrary = false ∧ (delivered = false ∨ title = false)) := by
  cases special <;> cases contrary <;> cases delivered <;> cases title <;> decide +kernel

-- Only the performance-permit and weekly-hours predicates. Other limits may be stricter.
theorem childPerformanceWeek (age minutes : Nat) :
    (Draft.R2963236L46.supports true age true true true false = true ∧
     Draft.R2963236L144.supports true age minutes = true) ↔
    (age < 15 ∧ minutes > 2400) := by
  simp [Draft.R2963236L46.supports, Draft.R2963236L144.supports]
  omega

theorem childPerformanceControls :
    Draft.R2963236L46.supports true 14 true true true false = true ∧
    Draft.R2963236L144.supports true 14 2400 = false ∧
    Draft.R2963236L144.supports true 14 2401 = true := by decide +kernel

-- The referral test concerns the objection at filing. Approval may come later from court.
-- A zero day means no approval. The asset draft makes no same-day ordering inference.
theorem minorAssetReferral (age approval : Nat) :
    (Draft.R3024225L790.supports true false true age = true ∧
     Draft.R3024225L111.supports true age true true true true false false false approval 10 = true) ↔
    (16 ≤ age ∧ age < 18 ∧ (approval = 0 ∨ approval > 10)) := by
  simp [Draft.R3024225L790.supports, Draft.R3024225L111.supports]
  omega

theorem minorAssetControls :
    Draft.R3024225L790.supports true false true 15 = false ∧
    Draft.R3024225L111.supports true 15 true true true true false false false 0 10 = true ∧
    Draft.R3024225L790.supports true false true 16 = true ∧
    Draft.R3024225L111.supports true 16 true true true true false false false 0 10 = true ∧
    Draft.R3024225L790.supports true false true 17 = true ∧
    Draft.R3024225L111.supports true 17 true true true true false false false 9 10 = false ∧
    Draft.R3024225L111.supports true 17 true true true true false false false 11 10 = true := by decide +kernel
""")
    return {
        **scenario_checks(parsed, code),
        1027: ["saleDefaultPerformance"],
        1575: ["childPerformanceWeek", "childPerformanceControls"],
        3371: ["minorAssetReferral", "minorAssetControls"],
    }


def scenario_checks(parsed, code):
    """All non-switch inputs are explicit. An input tuple gives the values in case order."""
    proofs = {}

    def check(number, name, description, left, right, outcomes):
        require(len(set(outcomes)) > 1 and number not in proofs, f"Missing control for {number}")
        goals = []
        for i, outcome in enumerate(outcomes):
            solver = z3.Solver()
            statements = []
            for (key, facts), expected in zip((left, right), outcome):
                variables, domain, trigger = parsed[key]
                require(variables.keys() == facts.keys(), f"Input drift for {number} {key}")
                solver.add(*domain)
                args = []
                for field, variable in variables.items():
                    value = facts[field]
                    if isinstance(value, tuple):
                        require(len(value) == len(outcomes), f"Control count for {number} {field}")
                        value = value[i]
                    solver.add(variable == value)
                    args.append(str(value).lower())
                solver.add(trigger == expected)
                statements.append(f"Draft.{key}.supports {' '.join(args)} = {str(expected).lower()}")
            require(solver.check() == z3.sat, f"Invalid control for pair {number}, case {i}")
            goals.append("(" + " ∧\n     ".join(statements) + ")")
        statement = " ∧\n    ".join(goals)
        code.append(f"-- {number}. {description}\ntheorem {name} :\n    {statement} := by decide +kernel")
        proofs[number] = [name]

    # The permitted disclosure is an input, not a finding that an entire file is publishable.
    disclosure = ("R2931004L230", dict(
        infoReachedPersonUnderThisLaw=True, reachedWhilePerformingRole=True, reachedInCourseOfWork=True,
        disclosesInfoToAnother=True, makesUseOfInfo=False, actPermittedByThisLaw=(True, False),
        actPermittedByOtherEnactment=False, actPermittedByCourtOrder=False,
        actPermittedByDiagnosisCommitteeDecision=False, actDay=12, commencementDay=1))
    check(73, "diagnosticReferralPrivacy", "Referral. Contrast an authorized disclosure with an unrelated disclosure.",
          ("R2931004L125", dict(byRecognizingFactor=True, forDecisionUnder14or15=True,
                                thinksMoreInfoNeeded=True, returnsToDiagnosingFactor=True,
                                forNewTestsAndRedetermination=True, instructsListedRecipient=False,
                                toCompleteInfoAndDocuments=False, stepDay=12, commencementDay=1)),
          disclosure, [(True, False), (True, True)])
    check(80, "appointmentNoticePrivacy", "Before publication. Contrast the notice with unrelated case details.",
          ("R2931004L166", dict(appointmentDay=10, commencementDay=1, appointedAsInspector=True,
                                underSupervisionChapter=True, noticeInReshumot=False)),
          disclosure, [(True, False), (True, True)])

    hold = ("R2934136L191", dict(
        securedPayment=True, delayedSupply=True, applicationFiled=True, publishedOrServed=True,
        providerAware=True, decided=False, providerPartyToPayment=True, courtOrderedReleaseForPart=False,
        providerReleaseAuthorizedForPart=False, excludedOrExemptedBySection48=False))
    check(584, "orderReceiptAndTransferHold", "Vary receipt information before the later insolvency hold.",
          ("R2934136L161", dict(directOrderFromPayer=True, infoGivenAtReceipt=(False, True),
                                excludedOrExemptedBySection48=False)),
          hold, [(True, True), (False, True)])
    check(589, "instrumentAndTransferHold", "A fourteen-day request and a fifteen-day request without an extension.",
          hold, ("R2934136L248", dict(payerRequestedFreezeFromIssuingProvider=True, requestedDays=(14, 15),
                                      providerAllowsLongerPeriod=False, excludedOrExemptedBySection48=False)),
          [(True, True), (True, False)])

    school = ("R2963236L286", dict(ageYears=16, compulsoryEducation=True, schoolNotice=(False, True),
                                   apprentice=False, educationLawDirection=False, earlyCompletion=False))
    check(1593, "artsPermitAndSchoolNotice", "Hold the arts permit criteria fixed and vary the school notice.",
          ("R2963236L199", dict(forArt=True, conditionsSecured=True, temporaryPermit=True,
                                ageYears=16, endMinuteFromMidnight=1440)),
          school, [(True, True), (True, False)])
    check(1606, "schoolAndYouthNotice", "An employed 16-year-old, with and without the school's notice.",
          school, ("R2963236L320", dict(worksForEmployer=True, ageYears=16, parentCarveOut=False)),
          [(True, True), (False, True)])
    check(2002, "equalPayClocks", "Timely filing. Contrast day 17 after judgment with day 16.",
          ("R2967518L50", dict(claimUnderThisLaw=True, monthsElapsed=59)),
          ("R2967518L53", dict(claimUnderThisLaw=True, sumsAreWageDifferences=True,
                               paymentDateSetByWageLaw=True, judgmentGiven=True, penalServiceWorker=False,
                               paymentDayAfterJudgment=8, determiningDayAfterJudgment=(17, 16))),
          [(True, True), (True, False)])
    check(3172, "complaintAndPayCut", "Six employees. A complaint may allege a pay cut even if no cut occurred.",
          ("R3023928L220", dict(inWriting=True, toRegionalCommissioner=True, allegesViolation=True,
                                inEqualityLegislation=True, employedForEmployersBusiness=True, employeeCount=6)),
          ("R3023928L57", dict(purposeIsCorrection=True, disparityInTermsOfWork=True, groundProhibited=True,
                               familyPreference=False, affectedIsOtherEmployee=True, payBefore=10000,
                               payAfter=(9000, 10000), otherRightCut=False, positionWorsened=False,
                               employeeCount=6, employedForBusiness=True)), [(True, True), (True, False)])
    check(3352, "onlineRequestDuringVacancy", "Vary replacement of the person who prepared the application.",
          ("R3024042L87", dict(underTheseRegulations=True, isRequest=True, isApproach=False, isReply=False,
                               isDecision=False, authorizedPermitterTrack=False,
                               byOrTowardLicensingAuthority=True, applicableReg122SystemException=False)),
          ("R3024042L878", dict(resignedBeforePermit=True, notifiedAuthority=True, notifiedApplicant=True,
                                validlyReplaced=(False, True), authorizedPermitterTrack=False,
                                otherArrangement=False)), [(True, True), (True, False)])
    check(3417, "capacityAndRepresentation", "Section 4 via section 9. Other party is the guardian, gift or non-gift.",
          ("R3024225L42", dict(declaredIncompetent=True, legalAct=True, sectionNumber=4, otherArrangement=False)),
          ("R3024225L594", dict(currentWordingGovernsAct=True, israeliLawGovernsPerson=True,
                                appointedGuardianOfPerson=True, legalAct=True, otherPartyIsThatGuardian=True,
                                otherPartyIsGuardiansRelative=False, otherPartyIsSameGuardiansWard=False,
                                actIsGiftToPerson=(False, True), approvedByCourtOrPurposeGuardian=False,
                                approvalDay=0, actDay=7, barWouldImpairMarriageLaw=False)),
          [(True, True), (True, False)])
    check(3530, "electionAndObstruction", "Assume the election right. Compare obstruction with no obstruction.",
          ("R3037792L195", dict(isInstitution=True, isParagraph2ArtsInstitution=False,
                                changedForItUnderSection24b2=False, electionsToItsStudentUnion=True,
                                electionDay=20241201, setDay=20241201, setInCoordinationWithManagement=True)),
          ("R3037792L59", dict(isInstitution=True, preventsExercise=(True, False),
                               candidateOrStudent=True, rightUnderChapters2to5=True)),
          [(True, True), (True, False)])

    check(3995, "feeReportAndPrice", "Compare a fee above the agreement with the agreed amount.",
          ("R3079892L105", dict(bankingCorporation=True, isBank=False, feesInLastSixMonths=True,
                                receivedByComputer=False)),
          ("R3079892L430", dict(isBankingCorporation=True, feeAgreedWithCustomer=True,
                                agreementCoversThisCharge=True, agreedFeeAgorot=500, tariffFeeAgorot=800,
                                chargedFeeAgorot=(600, 500), exemptedUnderSection19b=False)),
          [(True, True), (True, False)])
    cards = ("R3079892L304", dict(
        bankingCorporation=True, auxiliaryTypeExcludedUnderSection9=False,
        creditCardContractSoughtByCustomerOrOfferedByBank=True, issuerHasDistributionAgreementWithBank=True,
        issuerMeetsLinkedIssuerDefinition=True, exemptedUnderSection19B=False))
    misleading = ("R3079892L78", dict(
        bankingCorporation=True, auxiliaryTypeExcludedUnderSection9=False, exemptedUnderSection19B=False,
        personIsCustomer=True, personIsGuarantorOfCustomer=False, conductLikelyToMislead=(True, False),
        matterListedInSection3=False, matterOtherwiseMaterialToService=True))
    check(4020, "cardDistributionAndMisleading", "Vary a material misrepresentation during card distribution.",
          cards, misleading, [(True, True), (True, False)])
    check(4021, "cardDistributionAndDistress", "Vary exploitation of distress during card distribution.",
          cards, ("R3079892L90", dict(bankingCorporation=True, exploitsCustomerDistress=(True, False),
                                      aimsAtServiceDealOnUnreasonableTerms=True, applicable19BExemption=False)),
          [(True, True), (True, False)])
    check(4022, "cardDistributionAndLoan", "Loan promotion names the lender. Vary the warning.",
          cards, ("R3079892L93", dict(bankingCorporation=True, encouragesLoan=True, includesLenderName=True,
                                      includesWarning=(False, True), exemptedUnderSection19B=False)),
          [(True, True), (True, False)])
    check(4054, "refusalReasonsAndMisleading", "The refusal requires reasons. Vary a misleading statement.",
          ("R3079892L71", dict(tinyBankOrAux=True, auxiliaryTypeExcludedUnderSection9=False,
                               offersCurrentAccount=True, refusedRequest=True, fullYearsSinceLicensed=6,
                               detailCouldFrustrate=False, lastDayShiftedByRestDay=False,
                               exemptedUnderSection19B=False)),
          misleading, [(True, True), (True, False)])

    change = ("R3081331L102", dict(
        section18Applies=True, changeCeased=True, noEffect=False, insurerConsentedMeasure=False,
        emergencyMeasure=False, notifiedInWriting=False, excludedClass=False, lifeOrPersonalInsurance=False,
        specialProvisionElsewhere=False, madeOrRenewedFrom1982=True))
    check(4108, "changedRiskAndUnderinsurance", "The risk change ceased. Vary insurance at formation.",
          change, ("R3081331L296", dict(propertyInsurance=True, sumInsuredAtFormation=(80000, 100000),
                                        propertyValueAtFormation=100000, excludedClass=False)),
          [(True, True), (True, False)])
    check(4109, "changedRiskAndDirectPayment", "Positive benefits owed. Vary timely objection by the insured.",
          change, ("R3081331L327", dict(liabilityInsurance=True, excludedClass=False, thirdPartyDemands=True,
                                        writtenNoticeToInsured=True, daysSinceNotice=45,
                                        insuredObjectedInTime=(False, True), amountOwedToInsured=5000,
                                        effectiveObjectionWindowClosed=True)), [(True, True), (True, False)])
    check(4128, "unattachedAnswerAndIndemnity", "Vary attachment of the answer without changing the coverage facts.",
          ("R3081331L23", dict(answerInWritingToInsurerQuestion=True, answerMentionedInContract=True,
                               copyAttachedToPolicy=(False, True), excludedClass=False,
                               specialProvisionElsewhere=False, madeOrRenewedFrom1982=True)),
          ("R3081331L318", dict(liabilityInsurance=True, monetaryLiability=True, owedToThirdParty=True,
                                causeAroseInPeriod=True, excludedClass=False)), [(True, True), (False, True)])
    check(4229, "dentalEngagementAndActivity", "Covered engagement. Vary the dental corporation's own-care purpose.",
          ("R3081404L541", dict(wordingInForce=True, healthMinisterDetermines=True, requiresHisApproval=True,
                                forParticularEngagements=True, partyIsHealthFund=True,
                                otherPartyIsServiceProvider=True, otherPartyIsAnotherHealthFund=False)),
          ("R3081404L582", dict(wordingInForce=True, recognisedDentalCorporation=True, carriesOnActivity=True,
                                dentalCareForOwnInsured=(False, True), supportingThatCare=False,
                                otherPermission=False)), [(True, True), (True, False)])

    # Interim status is supplied separately. No assumption that the service deadline is the last one.
    event = dict(interimPeriod=True, requestedByPerson=True, attendees=(101, 100), publicAuthority=True,
                 unionMembers=0, employerStaff=0, requirementsMet=False, publicPlace=True, otherArrangement=False)
    check(4736, "publicTimetableAndEvent", "Four places. Contrast interim attendance of 101 and 100.",
          ("R3084941L1194", dict(publicAuthority=True, publicPlaces=4, otherDeadline=False)),
          ("R3084941L691", event), [(True, True), (True, False)])
    check(4743, "museumTimetableAndEvent", "Five private sites. Public event, employer with 500 or 499 staff.",
          ("R3084941L1277", dict(museumOrGallery=True, publicAuthority=False, placesServed=5)),
          ("R3084941L691", dict(event, publicAuthority=False, attendees=101, employerStaff=(500, 499))),
          [(True, True), (True, False)])
    check(4800, "venueAndScreening", "Screening at a public event. Vary venue compliance with regulation 59(c).",
          ("R3084941L439", dict(obligatedParty=True, publicPlace=True, publicServiceGiven=True, screeningInPlace=True)),
          ("R3084941L691", dict(event, attendees=101, requirementsMet=(False, True))),
          [(True, True), (True, False)])

    check(4972, "examAndLicence", "The exam exemption conditions stay met. Vary other licensing conditions.",
          ("R3085783L1114", dict(isEngineerOrPracticalEngineer=True, ministerExemptionDetermined=True,
                                 conditionsMet=True)),
          ("R3085783L186", dict(licenceRequested=True, conditionsMet=(True, False), refusalGround=False,
                                licenceAlreadyGiven=False, otherArrangement=False)), [(True, True), (True, False)])
    check(5123, "vehicleSafetyAndMaintenance", "Vary vehicle safety while keeping the maintenance request fixed.",
          ("R3085783L734", dict(vehicleMarketer=True, saleProposed=True, meetsSafetyLaw=(False, True),
                                meetsEnvironmentLaw=True, otherArrangement=False)),
          ("R3085783L740", dict(vehicleMarketer=True, smallImporter=False, coveredRequester=True,
                                fromManufacturer=True, neededForMaintenance=True, otherArrangement=False)),
          [(True, True), (False, True)])
    check(5458, "twoTrusteeAppointments", "Separate procedures. Test one appointment category at a time.",
          ("R3088227L1284", dict(trusteeAppointed=(True, False), derivativeFiling=True)),
          ("R3088227L2261", dict(trusteeFinishedTask=(False, True), trusteeAppointed=(False, True))),
          [(True, False), (False, True)])
    check(5468, "skillsAndDiversity", "Consideration of candidates. Vary skills with the schedule applicable.",
          ("R3088227L1341", dict(publicOrBondCompany=True, proposedAsDirector=True,
                                 hasRequiredSkills=(False, True), canDevoteTime=True)),
          ("R3088227L3172", dict(appliesToCompany=True, publicOrBondCompany=True, appointingDirector=True)),
          [(True, True), (False, True)])
    check(5471, "declarationThenTraining", "Before declaration versus after declaration and appointment.",
          ("R3088227L1344", dict(publicOrBondCompany=True, appointmentProposed=True,
                                 declarationMade=(False, True))),
          ("R3088227L3178", dict(publicOrBondCompany=True, newDirector=(False, True), scheduleApplies=True)),
          [(True, False), (False, True)])
    check(5648, "fundDutyAndCharges", "Committee services. Compare charges of 0.51 percent and 0.50 percent.",
          ("R3088227L3282", dict(isCommitteeMember=True, publicBenefitFund=True)),
          ("R3088227L3288", dict(publicBenefitFund=True, investedViaAgent=True, paidFromCompanyAssets=True,
                                 chargeHundredthPercent=(51, 50))), [(True, True), (True, False)])
    return proofs
