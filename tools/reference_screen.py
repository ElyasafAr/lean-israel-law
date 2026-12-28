"""Section-level cross-references between drafts. A citation does not bind facts.

Only unique targets in the same pinned revision are admitted. Link labels
inside a quote, links elsewhere in the source section and the volunteer's
limits have separate provenance. A reference to a subsection need not
concern the aspect formalized in its target draft.
"""
from collections import Counter, defaultdict
import hashlib
import json
import re
import subprocess

import z3

from contribute import catalog, SOURCES
from discovery_solver import translate
from interaction_screen import read_all, terms
from parse import parse_page
from refs import decode
from rule_drafts import compile_rule, expression
from validation import ROOT, require

# A displayed dotted item number is sometimes marked with a generic schedule
# target. Never truncate it at the first period and resolve it as a body section.
ITEM = re.compile(r"(?<![.\d])\d+(?:\.\d+)+[א-ת]*(?![.\dא-ת])")
CUE = re.compile(r"(?i)(?:§{1,2}|\b(?:section|regulation|item|article)s?\s+|"
                 r"\b[ובלמהש]{0,3}(?:סעיף|סעיפים|תקנה|תקנות|פרט|פרטים)\s+)"
                 r"\s*(\d+(?:\.\d+)*[א-ת]{0,3}\d{0,2})(?!\w|\.\d)")


def markers(revisions):
    """Use the repository decoder for the ordinary section references."""
    rows = catalog()
    instruments = [parse_page(rev, "מקור:"+rows[rev][0],
                              (SOURCES/f"{rev}.txt").read_text(encoding="utf-8"))
                   for rev in sorted(revisions)]
    hits = defaultdict(list)

    def observe(i, j, state, emitted):
        link = instruments[i]["links"][j]
        target = link["target"]
        text = link["text"]
        raw = "[[" + ((target+"|") if target is not None else "") + text + "]]"
        entry = hits[instruments[i]["pageid"],link["line"]]
        # Special handling only for explicitly internal schedule-item markup.
        dotted = ITEM.findall(text)
        if dotted:
            if target and target.startswith("*") and "תוספת" in target and (
                    "$" in target or ITEM.findall(target) == dotted) and not state.get("law"):
                for label in dotted:
                    entry.append((None, label, raw))
            return
        for row in emitted["internal"]:
            # Bare dates, structural labels and external names cannot serve
            # as anchors here. Preserve the precise context of each target.
            if re.search(r"\d", text):
                entry.append((row["target_ctx"], row["label"], raw))

    decode(instruments, {}, observe=observe)
    return hits


def graph(drafts, packets, hits):
    index = defaultdict(list)
    for key,p in packets.items():
        rev = int(key[1:].split("L")[0])
        index[rev,p["context"],p["label"]].append(key)
        if p["context"] != "body":
            index[rev,None,p["label"]].append(key)
    edges = defaultdict(list)
    coverage = {key:dict(outgoing=[],incoming=[],unresolved=0,unmodeled=0) for key in drafts}
    for key,d in drafts.items():
        p = packets[key]
        rev = int(key[1:].split("L")[0])
        starts = [m.start() for m in re.finditer(re.escape(d["quote"]),p["text"])]
        first = p["text"].count("\n",0,starts[0]) if len(starts) == 1 else -1
        excerpt = d["quote"].splitlines()
        for offset,line in enumerate(p["text"].splitlines()):
            n = p["line"] + offset
            for context,label,raw in hits.get((rev,n), ()):
                if raw not in line:
                    continue
                targets = index[rev,context,label]
                if len(targets) != 1:
                    coverage[key]["unresolved"] += 1
                    continue
                other, = targets
                if other == key:
                    continue
                if other not in drafts:
                    coverage[key]["unmodeled"] += 1
                    continue
                quoted = first >= 0 and first <= offset < first+len(excerpt) and raw in excerpt[offset-first]
                evidence = dict(source=key, line=n, citation=raw,
                                origin="quote" if quoted else "section")
                if evidence not in edges[key,other]:
                    edges[key,other].append(evidence)
    # Limits are volunteer commentary. Record corroborating cues only when
    # the source itself identifies this same local target.
    for (key,other), evidence in edges.items():
        for match in CUE.finditer(drafts[key]["limits"]):
            if match[1] == packets[other]["label"]:
                evidence.append(dict(source=key,origin="limits",citation=match[0],offset=match.start()))
    pairs = defaultdict(list)
    for (key,other),evidence in sorted(edges.items()):
        pairs[tuple(sorted((key,other)))].extend(evidence)
        coverage[key]["outgoing"].append(other)
        coverage[other]["incoming"].append(key)
    return pairs,coverage

# Each entry specifies a *comparison* of the two sufficient conditions.
# Equalities are opt-in. Other inputs retain different variable names even
# when spelled alike. 'left' and 'right' denote the respective triggers.
def bridges():
    result = {}

    def bind(rev, first, second, scope, equal="", *conditions):
        a,b = f"R{rev}L{first}",f"R{rev}L{second}"
        require(a < b and (a,b) not in result, f"Repeated or reversed comparison {a} {b}")
        result[a,b] = dict(scope=scope, equal=[pair.split(":") if ":" in pair else [pair,pair]
                                               for pair in equal.split()], conditions=list(conditions))

    bind(2931004,125,130,"One further-information step treated as the decision on the same day.",
         "stepDay:decisionDay commencementDay")
    bind(2931004,153,160,"One candidate and authorization date. Qualifying under the modeled §22 "
         "test suffices for that input in §21. The converse remains open.",
         "authorizationDay commencementDay appointeeIsMinistryStaff:isMinistryStaff",
         "not right or a_appointeeMeetsSection22")
    bind(2933962,350,353,"One delivered notice and one set of written arguments, actually filed. "
         "Use the unextended deadline on one clock.",
         "excludedBySection61 intentNoticeDelivered:noticeDelivered filingDay:argumentsFiledDay "
         "lastDayOfThirty:argumentsLastDay", "b_argumentsFiled", "a_extensionDays == 0")
    bind(2933962,353,365,"One violation and the same commencement of chapter seven.",
         "violationDay chapterSevenStartDay excludedBySection61")
    bind(2933962,519,525,"One operator, centre, application and transitional period.",
         "excludedUnderSection61 operatorRanThisDaycareOnEve:operatorRanDaycareOnEve "
         "applicationFiledDay periodFirstDay periodLastDay")
    bind(2933982,10,7,"One request for days of absence for the same spouse. Earlier ordinary days "
         "are counted in the same year. A malignant illness does not imply total dependence.",
         "daysToCharge daysChargedUnderSection1:daysChargedEarlierThisYear "
         "absenceDueToIllness:absenceDueToSpouseIllness", "not a_spouseMalignantIllness or b_spouseFellIll")
    for a,b in [(57,70),(57,74),(70,74)]:
        bind(2935473,a,b,"One contract and breach, applying the same frustration and commencement inputs.",
             "breach frustration18 contractAfterLawStart")
    bind(2962156,284,555,"Compare the same building on the same date. Registration and its absence "
         "cannot be assumed for different buildings.", "apartmentCount buildingRegisteredAsSharedHouse:registeredAsSharedHouse")
    bind(2962156,302,555,"Count identical units when testing the roof and the application of listed provisions.",
         "apartments:apartmentCount")
    bind(2962156,318,555,"The same house and total apartment count. A consent threshold is distinct from applicability.",
         "totalApartments:apartmentCount")
    for a,b in [(286,29),(144,335),(199,335),(29,335),(335,40),(335,46),(121,342),(335,342),
                (359,46),(29,40),(29,46),(364,51),(46,51),(178,335)]:
        age = "age:ageYears" if a==178 else "ageYears:youngPersonAge" if b==51 else "ageYears"
        if a==144:
            age+=" weeklyMinutes:weekMinutes"
        if a==359:
            age+=" permitHeld:permitForThisChild"
        bind(2963236,a,b,"One worker, same employment and date. Compare completed years at that date."
             + (" Use the same week's minutes." if a==144 else "")
             + (" Compare the same permit for the same child." if a==359 else ""), age)
    bind(2963236,156,335,"The same ordinary workday in minutes, away from the eve of a rest day or holiday.",
         "workMinutes","not a_beforeWeeklyRest and not a_beforeHoliday and not b_dayBeforeRestOrUnworkedHoliday")
    bind(2963882,30,71,"One employment period and one worker. Age category and employment duration agree.",
         "employmentDays isYouth")
    bind(2967511,13,7,"The same child on the same date, measuring age in completed years.","childAgeYears")
    bind(2967520,19,32,"Counterfactual dismissal versus resignation for the same salaried employee "
         "after a whole number of work months, with equal days of notice.",
         "salaried:monthlySalaried monthOfWork:monthsWorked noticeDays",
         "b_withinFirstYear and b_monthsWorked >= 1 and b_monthsWorked <= 12")
    bind(2968536,62,74,"One written demand served on receipt for unpaid treatment expenses. "
         "Assume no transit delay between payment and receipt.",
         "daysSinceDemand writtenDemandReceived:demandServed paid:paymentReceived otherArrangement")
    bind(3011349,64,67,"One delivered intent notice with a 30-day deadline. A written claim actually "
         "filed on the observation day is the filing in the second test.",
         "section5NoticeDelivered:noticeDelivered daysSinceDelivery",
         "b_lastDay == 30", "not left or (b_writtenArgsFiled and b_filedDay == b_daysSinceDelivery)")
    bind(3011349,67,78,"One notice, same period, filing and date of observation.",
         "noticeDelivered lastDay:periodLastDay daysSinceDelivery:daysSinceNotice writtenArgsFiled filedDay")
    bind(3024042,351,860,"Same accepted application and completed engineer check. Assume regulation 108 "
         "applies. Express both elapsed times as the same count from intake.",
         "engineerChecked:spatialControlCheckDone","a_applicationAccepted and b_regulation108Applies",
         "a_checkDay == a_intakeDay + b_daysFromIntakeToCheck")
    bind(3024225,819,822,"One matter, identical religious jurisdiction and marital-law assumptions.",
         "religiousCourtCompetent affectsMarriageOrDivorceLaw")
    bind(3084725,846,887,"One decision and one service date. Refusal to extend classifies this decision "
         "as one on the extension request, independently of the appeal window.", "daysSinceService",
         "not a_extensionRefused or b_extensionRequestDecision")
    bind(3084928,303,356,"One overtime or weekly-rest assignment during the same pregnancy. The combined "
         "consent flag includes delivery and compliance with certificate terms in this scenario.",
         "pregnancyMonth employerKnowsOfPregnancy:employerKnew","b_workIsOvertimeOrWeeklyRest",
         "(not b_consentAndSpecialistCertificate or (a_writtenConsent and a_specialistCertificateObGyn and "
         "a_certificateDeliveredToEmployer and a_workWithinCertificateTerms)) and "
         "(b_consentAndSpecialistCertificate or not (a_writtenConsent and a_specialistCertificateObGyn and "
         "a_certificateDeliveredToEmployer and a_workWithinCertificateTerms))")
    bind(3085776,181,184,"The same notice on one elapsed-day clock, with no adjustment to the last day.",
         "noticeServed:intentNoticeDelivered countedDay:daysSinceIntentNoticeDelivered")
    bind(3085783,1687,1690,"One delivered notice, using day zero at delivery and the granted extension. "
         "Exclude any further adjustment of the last day.",
         "noticeDelivered daysSinceDelivery:testedDay otherArrangement", "a_extensionDays <= 45",
         "b_lastArgumentDay == 45 + a_extensionDays")
    bind(3098661,1101,3801,"One revolving door on one escape route, with the same adjacent swing door.",
         "inExitRoute otherArrangement revolvingDoor adjacentSwingDoor opensInEscapeDirection swingDoorMeetsPart")
    bind(3098661,1149,3566,"Compare two dimension tests on one measured staircase. Eligibility for the "
         "general and relaxed routes is outside this dimensional comparison.","riserMm treadMm",
         "a_partOfExitRoute and a_uniformInFlight and not a_otherDimensionRule",
         "b_existingBuilding and not b_highOrMultiStorey and not b_otherArrangement")
    bind(3098661,1197,3349,"One stair flight inside a dwelling. Compare only the two handrail counts "
         "with at most two sides. These are alternative tests, without a decision on priority.",
         "steps:stepsInFlight handrailSides:sidesWithHandrail",
         "a_partOfExitRoute and not a_otherArrangement and a_handrailSides <= 2",
         "b_residentialBuilding and not b_exteriorAccessStairs and b_insideDwelling")
    bind(3098661,1506,1509,"One refuge area. Satisfying the modeled size test establishes the item 6 "
         "input on the assumption that no further item 6 requirement is outstanding.",
         "refugeArea otherArrangement dwellingAsRefuge", "not right or a_item6MetOrInapplicable")
    bind(3098661,2372,2400,"Same system, building contents and sprinkler assessment. Installation standards "
         "and alarm indication remain distinct.",
         "sprinklersDutyUnderSign11 editorFoundOtherSystemNeededForContents "
         "otherExtinguishingSystemInstalled:otherSystemInstalled")
    bind(3098661,3981,3985,"One festival area with the same fence, roof, use and location.",
         "areaIsFenced areaIsOutsideBuilding areaHasRoof areaUsedForFestival")
    bind(3098661,4627,4633,"One exhibition booth and the same qualifying safety survey.",
         "assemblyUse exhibitionBooth otherArrangement multiLevel safetySurveyExemption:safetySurveyRequirementsMet")
    bind(3098661,4664,4667,"One stair in the same conversion, measured in centimetres. Compare its "
         "occupant-based minimum with the clear opening of the exit door.", "stairWidthCm")
    bind(3098661,4676,4679,"One roof tank, same move date and conversion. Restrict the exception to "
         "item 6, leaving all other item numbers out of this comparison.",
         "builtUnderPermit permitApplicationDate laterPermitChangedUseToHotel "
         "laterPermitChangedUseToStudentDorms roofTankMovedOffDay","b_itemExamined == 6")
    bind(3099043,1005,1009,"One notice and one unshifted argument deadline. Compare the same integer "
         "day label for elapsed and completed days. This checks the endpoint convention, not "
         "whether the final day has already closed.",
         "noticeOfIntentToChargeDelivered:noticeWasDelivered daysSinceNoticeDelivered:completedDays",
         "a_extensionDaysGranted <= 45", "b_responseWindowDays == 45 + a_extensionDaysGranted")
    bind(3102746,2025,2028,"Same motorcycle and engine rating in kW. Each predicate covers one route "
         "under its licence class.", "isMotorcycle enginePowerKw")
    bind(3102746,2042,2082,"Same vehicle and passenger count. The paragraph (1) test is sufficient "
         "for the class B reference, with a D2 licence assumed.", "passengers otherArrangement",
         "b_licenceD2", "not left or b_coveredByB")
    bind(3102746,2061,2070,"Same vehicle and gross mass. Treat the C1 paragraph (1) result as "
         "sufficient for the C1 route in regulation 182. Assume a C licence.", "grossKg otherArrangement",
         "b_licenceC", "not left or b_coveredByC1")
    bind(3102746,2070,2076,"Same commercial or work vehicle and mass. Under the licence assumptions, "
         "the regulation 182 trigger fills the reference in regulation 183. The revised C+E test "
         "also checks the permit and compliance on oversized equipment.",
         "grossKg commercialOrWork otherArrangement", "a_commercialOrWork and a_licenceC and b_licenceCE",
         "not left or b_coveredByC")
    bind(3103918,1046,1058,"One claimant and assessed degree. The modeled §104(b) route is sufficient "
         "to fill that eligibility input. A full 100 percent assessment is outside §106.",
         "degree otherArrangement","a_degree <= 100","not left or b_eligibleUnder104B")

    # 10,639-draft review. Bind only the stated decision, actor, object and clock.
    bind(2933946,225,352,"One registered design and commercial act. Treat a matching act under "
         "the modeled §37 route as exploitation. Publication and consent are separate tests.",
         "designRegistered","not left or b_exploitsRegisteredDesign")
    bind(2933946,320,326,"One main design and its additional design at a single event. Distinguish "
         "expiry from cancellation or deletion.","mainCancelledOrDeleted")
    bind(2933946,352,492,"One registered design and manufacture of an identical item in trade "
         "after publication. Treat that act as exploitation and align permission with consent. "
         "A false result under §92 leaves other forms of exploitation open.",
         "designRegistered ownerConsent:ownerPermission", "a_afterPublication",
         "not (b_identicalToRegistered and b_manufactured and b_inTrade) or a_exploitsRegisteredDesign")
    bind(2933946,455,458,"One international design and one assessment. The authority cannot "
         "make opposite eligibility findings at that assessment. A later reconsideration is outside scope.",
         "designatesIsrael", "not (a_authorityFindsEligible and b_ineligibleFound)")
    bind(2934082,147,168,"One delivered demand for the same sanction on one clock. The defect in "
         "the content of the demand is distinct from the fact of delivery. No inference on enforceability.",
         "demandDelivered otherArrangement")
    bind(2935492,111,164,"The same award, absent contrary intent. Assume the dismissed challenge "
         "is the only potential basis of annulment here. Distinguish binding force from confirmation.",
         "awardIssued", "not a_contraryIntent", "not right or not a_annulled")
    bind(2971126,60,760,"One heir after death and before distribution. Test authority to transfer "
         "or pledge separately from the transfer or pledge itself.",
         "estateUndivided", "a_testatorDead and b_heirOfEstate")
    bind(3023928,214,250,"One employer. Count the same direct and supplied workers when testing "
         "§18יא and the fewer-than-six exclusion for a provision other than §7.",
         "ownEmployees contractorWorkers:contractorEmployees", "not b_provisionIsSection7")
    bind(3024225,111,790,"One minor of the same completed age. Compare a parental use of assets "
         "and an application recording that minor's objection. Court referral does not itself grant approval.",
         "minorAge","not b_principalOrAdultWardObjection")
    bind(3024225,790,96,"The same age for the minor affected by the act and by the referral request. "
         "Exclude objections from principals and adult wards. The act and request have separate tests.",
         "minorAge","not a_principalOrAdultWardObjection")
    bind(3038378,514,940,"One fee paid by the account holder to a data source for granting or "
         "revoking permission. Exclude the separate access-only branch. Assume no applicable fee exception.",
         "feeAmount accountHolderPaysFee:payerIsAccountOwner feeForPermissionAction:forPermissionOrAccess",
         "a_isDataSource","not left or b_contraryTo46a")
    bind(3038378,582,605,"One business access to customer financial information held by the source. "
         "Both drafts concern economic conduct and credentials verifying identity. Compare the conduct "
         "alone without inferring criminal intent or punishment.",
         "forBusiness:viaOccupation onlineSystem:viaOnline usesCustomerCredentials "
         "forClientService:forServiceToCustomer",
         "a_accessesFinancialInfo and b_dataHeldBySource and b_concernsEconomicConduct and b_credentialsVerifyIdentity")
    bind(3039498,426,429,"One credit bureau request for the same customer's data in the registry. "
         "Transfer conditions and the opt-out input remain separate.",
         "bureauRequestFiled customerDataInRegistry:dataInDatabase")
    bind(3080293,40,62,"Classify the same customer at the same date in the joint-account "
         "and restriction-period tests.","severeCustomer")
    bind(3084941,789,809,"One guided tour, the same area in square metres and the same provider's "
         "annual tour count. Compare the request-based adjustment with the size and frequency exemption.",
         "guidedTourProvider areaSqm:tourAreaSquareMetres toursPerYear:guidedToursInYear")
    bind(3085745,207,750,"One payment company and licence event. An outstanding commitment does "
         "not establish breach of an instruction under §8(b).","licenseCancelledOrSuspended","b_isPaymentCompany")
    bind(3085745,226,796,"One transfer of control in a payment company. Distinguish actual knowledge "
         "from the standard of what the transferor should know. Neither is assumed from the other.",
         "transfereeNeedsPermit transfereeHasPermit","a_heldInPaymentCompany and b_transferredControl")
    bind(3085783,1588,530,"One direct importer and make. Assume an imported vehicle of this make "
         "that is not mobile machinery. Failing the required maintenance is an additional input.",
         "directImporter importsVehicleMake:importsThisMake",
         "a_importedVehicles > 0 and b_vehicleImported and not b_isMobileMachine")
    bind(3085783,1652,259,"One licence, business and qualifying request. Failure of the display "
         "test alone does not establish completion of the notice and argument stage for a sanction.",
         "licenceHolder keptAtBusiness displayedVisibly publicServicePlace:servesPublicThere "
         "qualifyingRequest:authorisedPersonDemanded producedOnRequest:shownOnDemand otherArrangement")
    bind(3087543,268,273,"One pending application and one cancelled opposition, with no appeal "
         "blocking grant. Read registrarPower as exercising the §34 power as specified in §35. "
         "Its availability alone does not say it was exercised.",
         "applicationPending", "a_validOppositionFiled and a_oppositionCancelled",
         "b_oppositionResolved and not b_blockingAppeal", "not b_registrarPower or left")
    bind(3088227,1317,1440,"One company at one date. Treat public and private classifications as "
         "disjoint and a bond-issuing private company as both private and a bond company.",
         "isCompany","not (a_isPrivateCompany and b_publicCompany)",
         "not b_bondPrivateCompany or (a_isPrivateCompany and a_isBondCompany)")
    bind(3088227,1344,1521,"One director candidate and the same §224ב declaration when testing "
         "the appointment bar and the independent-director classification.",
         "publicOrBondCompany:isPublicOrDebentureCompany declarationMade")
    bind(3088227,1440,3188,"One company at an external-director vote. The schedule's specific "
         "public-company vote test is distinct from the §239 composition requirement.",
         "publicCompany","a_isCompany","not (a_publicCompany and a_bondPrivateCompany)")
    bind(3088227,1482,1500,"One company at a fixed date. Test the public-company status "
         "assumed by each draft.","publicCompany")
    bind(3098661,1725,1746,"One level corridor with a single required exit. Count the same "
         "occupants and free width. Apply the half-centimetre factor and exclude hospital and "
         "hazardous areas. The table minimum remains an independent condition.",
         "freeWidthCm maxOccupants:servedOccupancy",
         "a_isRampOrLevelPath and not a_isStair and a_slopeTenthsPercent == 0",
         "not a_hospitalDepartment and not a_hazardousMaterialArea",
         "b_corridorUnderPartC and b_widthFactorIsHalfCm and b_requiredExits == 1",
         "b_tableWidthCm > 0 and a_maxOccupants > 0 and a_freeWidthCm > 0")
    bind(3099039,911,918,"One scheduled offence causing substantial injury, qualifying prior "
         "conviction assumed. Compare a proposed disqualification in months against the three- "
         "and twelve-month minima. The comparison does not add the two periods.",
         "months specialReasonsStated", "a_causedSubstantialInjury and b_scheduledOffenceCausingSubstantialInjury",
         "b_priorWithinTwoYears")
    bind(3099041,443,446,"One district subcommittee decision subject to §11ד. Assume a single "
         "demand filed within seven days. Check its validity, then the status of the decision "
         "after that window closes, using the same members and form.",
         "districtSubcommitteeDecision demandingMembers:timelyDemandingMembers",
         "a_daysAfterReceipt <= 7 and not a_section11dExcludedDecision",
         "b_section11dApplies and not b_section11eDisapplied and b_demandWindowClosed",
         "not b_demandMeetsForm or (a_demandInWriting and (a_allegesLegalDefect or a_allegesPlanningDefect) "
         "and a_includesReasonDetails)",
         "b_demandMeetsForm or not (a_demandInWriting and (a_allegesLegalDefect or a_allegesPlanningDefect) "
         "and a_includesReasonDetails)")
    bind(3102746,1958,2601,"One applicant and latest application. In this scenario the listed "
         "§174(b) circumstances supply the cross-reference. Approval is a separate input.",
         "applicantForLicenceOrRenewal otherArrangement",
         "not left or b_circumstance174bExists")
    bind(3102746,2042,2061,"One vehicle and permitted gross mass, comparing just the modeled "
         "paragraph (1) routes of B and C1. No conclusion on other licence routes.",
         "grossKg otherArrangement")
    bind(3102746,3171,3185,"Same listed vehicle at a renewal inspection, at least 15 years old. "
         "A certificate is presented for the most recent brake check. Compare the three- and "
         "six-month tests at the same elapsed month.",
         "monthsSinceBrakeCheck", "a_renewalRequested and a_motorVehicle and a_yearsSinceManufacture >= 15",
         "a_certificatePresented and a_inspectionBegun and not a_otherArrangement", "b_listedPublicOrHeavyVehicle")
    return result


def literal(value):
    return str(value).lower()


def model_of(model, variables):
    return {n: z3.is_true(model.eval(t,model_completion=True)) if z3.is_bool(t)
            else model.eval(t,model_completion=True).as_long() for n,t in variables.items()}


def call(key, args):
    return "(Draft." + key + ".supports " + " ".join(args) + ")"


def check_bridge(keys, bridge, drafts, formulas, lines, proof):
    """Compare support under the recorded assumptions and certify all four answers."""
    solver = z3.Solver()
    solver.set(timeout=5000)
    variables, facts, names = {}, {}, {}
    triggers, calls = [], []
    for prefix, key in zip(("a_", "b_"), keys):
        symbols, domain, trigger = formulas[key]
        solver.add(*domain)
        triggers.append(trigger)
        args = []
        for n,t in drafts[key]["facts"].items():
            name = f"x{len(names)}"
            variables[prefix+n] = symbols[n]
            facts[prefix+n] = t
            names[prefix+n] = name
            args.append(name)
        calls.append(call(key,args))
    parameters = " ".join(f"({names[k]} : {t})" for k,t in facts.items())
    assume = []
    for a,b in bridge["equal"]:
        u,v = "a_"+a, "b_"+b
        require(facts[u]==facts[v], "Mismatched bridge types")
        solver.add(variables[u] == variables[v])
        assume.append(f"{names[u]} = {names[v]}")
    for i, result in enumerate(("left","right")):
        names[result] = calls[i]
        facts[result] = "Bool"
        variables[result] = triggers[i]
    ordered = list(names.values())
    for cond in bridge["conditions"]:
        solver.add(translate(cond,facts,variables))
        lean,_ = expression(cond,facts)
        assume.append(re.sub(r"\bf(\d+)\b",lambda m:ordered[int(m[1])],lean))
    outcomes = {}
    models = {}
    for tag,x,y in (("both",True,True),("left",True,False),("right",False,True),("neither",False,False)):
        status = solver.check(triggers[0]==x,triggers[1]==y)
        require(status != z3.unknown, f"Inconclusive case {keys} {tag}")
        outcomes[tag] = str(status)
        conclusion = " ∧ ".join([f"({p})" for p in assume]+
                               [f"{calls[0]} = {literal(x)}", f"{calls[1]} = {literal(y)}"])
        if status == z3.sat:
            model = solver.model()
            models[tag] = {k:model_of(model,formulas[k][0]) for k in keys}
            inputs = [literal(models[tag][k][n]) for k in keys for n in drafts[k]["facts"]]
            witness = re.sub(r"\bx(\d+)\b",lambda m:inputs[int(m[1])],conclusion)
            lines.append(f"theorem {proof}_{tag} : {witness} := by decide +kernel")
        else:
            lines.extend([f"theorem {proof}_{tag} {parameters} : ¬ ({conclusion}) := by",
                          f"  unfold Draft.{keys[0]}.supports Draft.{keys[1]}.supports", "  grind"])
    require(("both" in models or {"left","right"} <= models.keys()) and
            ("neither" in models or {"left","right"} <= models.keys()), f"Vacuous bridge {keys}")
    return outcomes, models


def endpoint_controls(keys, bridge, drafts, formulas, lines):
    """Disambiguate the last day under the consumer notice comparison."""
    controls = []
    for name,scope,definitions in [
        ("outsideEndpoint","Equal day labels, away from the last day.",
         ["a_daysSinceNoticeDelivered == b_completedDays",
          "a_daysSinceNoticeDelivered != b_responseWindowDays"]),
        ("duringDay","The observation day is still in progress, so one fewer day has ended.",
         ["a_daysSinceNoticeDelivered == b_completedDays + 1"]),
    ]:
        alternative = dict(scope=scope,equal=[["noticeOfIntentToChargeDelivered","noticeWasDelivered"]],
                           conditions=bridge["conditions"]+definitions)
        outcomes,models = check_bridge(keys,alternative,drafts,formulas,lines,name)
        require(outcomes["both"]=="unsat", f"Unexpected joint trigger under {name}")
        controls.append(dict(proof=name,bridge=alternative,outcomes=outcomes,models=models))
    return controls


def licence_controls(keys, bridge, drafts, formulas, lines):
    """Check why the C trigger alone no longer entails C+E on the revised inputs."""
    controls = []
    for name,scope,condition in [
        ("ordinaryEquipment","Without oversized equipment the C trigger implies C+E under these assumptions.",
         "not b_oversizedEquipment"),
        ("compliantEquipment","The same implication holds with a special permit and compliance.",
         "b_specialPermit and b_followsPermit"),
    ]:
        alternative = dict(bridge,scope=scope,conditions=bridge["conditions"]+[condition])
        outcomes, models = check_bridge(keys,alternative,drafts,formulas,lines,name)
        require(set(models) == {"both","right","neither"}, f"Unexpected C to C+E control {name}")
        controls.append(dict(proof=name,bridge=alternative,outcomes=outcomes,models=models))
    return controls


def run(dest):
    drafts,packets = read_all()
    hits = markers({int(k[1:].split("L")[0]) for k in drafts})
    pairs,coverage = graph(drafts,packets,hits)
    links = bridges()
    require(links.keys() <= pairs.keys(), f"Unmatched link {links.keys()-pairs.keys()}")
    lines = ["import Std","namespace References"]
    used = sorted({k for pair in pairs for k in pair})
    formulas, witnesses = {},{}
    for k in used:
        d = drafts[k]
        lines.extend(compile_rule(k,packets[k],d).splitlines()[:2])
        lines.append(f"end Draft.{k}")
        variables,domain,trigger = formulas[k] = terms(k,d)
        solver = z3.Solver()
        solver.set(timeout=5000)
        require(solver.check(*domain,trigger)==z3.sat, f"No positive witness {k}")
        witnesses[k] = model_of(solver.model(),variables)
        args = [literal(v) for v in witnesses[k].values()]
        lines.append(f"theorem active{k} : {call(k,args)} = true := by decide +kernel")
    report = []
    count = Counter()
    for n,(keys,evidence) in enumerate(sorted(pairs.items())):
        bridge = links.get(keys)
        proof = f"pair{n}"
        row = dict(keys=keys,evidence=evidence,bridge=bridge,proof=proof)
        if bridge is not None:
            outcomes,models = check_bridge(keys,bridge,drafts,formulas,lines,proof)
            row.update(outcomes=outcomes,models=models)
            if keys == ("R3099043L1005","R3099043L1009"):
                require(outcomes["both"]=="sat","No endpoint overlap")
                row["controls"] = endpoint_controls(keys,bridge,drafts,formulas,lines)
            if keys == ("R3102746L2070","R3102746L2076"):
                require(len(models) == 4, "Expected a C-only witness on the revised C+E equipment test")
                row["controls"] = licence_controls(keys,bridge,drafts,formulas,lines)
            if keys == ("R3087543L268","R3087543L273"):
                require("both" in models and not models["both"][keys[1]]["registrarPower"],
                        "Check whether an available refusal power was exercised")
            kind = ("exclusive" if "both" not in models else
                    "equivalent" if "left" not in models and "right" not in models else
                    "left_implies_right" if "left" not in models else
                    "right_implies_left" if "right" not in models else "overlap")
            row["classification"] = kind
            count[kind] += 1
        else:
            # Disjoint symbol spaces. Concatenate the two positive witnesses.
            a,b = keys
            tests = [call(k,[literal(v) for v in witnesses[k].values()])+" = true" for k in keys]
            lines.append(f"theorem {proof} : {' ∧ '.join(tests)} := ⟨active{a}, active{b}⟩")
            row.update(outcomes=dict(both="sat"),classification="independent")
        report.append(row)
    lines.append("end References")
    summary = dict(drafts=len(drafts),pairs=len(pairs),linked=len(used),isolated=len(drafts)-len(used),
                   quoted_pairs=sum(any(e["origin"]=="quote" for e in hits) for hits in pairs.values()),
                   bridged_pairs=len(links),independent_pairs=len(pairs)-len(links),outcomes=count)
    print(json.dumps(summary,indent=2),flush=True)
    digest = hashlib.sha256(json.dumps(drafts, sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    dest.mkdir(parents=True,exist_ok=True)
    path = dest/"References.lean"
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=1200)
    result = dict(summary=summary, digest=digest, coverage=coverage, pairs=report, witnesses=witnesses,
                  z3=z3.get_version_string(),lean=(ROOT/"lean-toolchain").read_text().strip())
    (dest/"references.json").write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n",
                                       encoding="utf-8")
    return result


if __name__ == "__main__":
    run(ROOT/"build/references")
