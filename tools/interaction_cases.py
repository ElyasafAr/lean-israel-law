"""Run the reviewed cases and controls against the original draft predicates."""
import json
from pathlib import Path
import subprocess
import z3
from interaction_screen import terms, read_all
from interaction_queries import symbolic
from rule_interactions import bind
from rule_drafts import compile_rule
from discovery_replay import _arguments
from validation import ROOT, require

HERE = Path(__file__).parent
# Argument order for the hand-written Lean proofs. Refuse silent interface drift.
BINDINGS = {
    "ordinaryPanic": ("R3098661L1081", "exitFromBuildingPart generalDoorRuleApplies occupancy"),
    "assemblyPanic": ("R3098661L8141", "scheduleFiveAssemblyPart exitDoor capacity"),
    "sanctionInTime": ("R3099041L3024", "demandServedUnder158Le paymentMade daysFromDemand"),
    "sanctionLate": ("R3099041L3027", "sanctionPaymentDue paidOnTime"),
    "grateWork": ("R2962156L1082", "commonPropertyAdaptation replacesDrainGrate"),
    "otherDrain": ("R2962156L1088", "drainageFixtureChange grateUnderItem6 localEngineerApprovedNoHarm"),
    "largePublic": ("R3098661L6258", "newPublicBuilding ordinaryAccessibleToiletRules occupancy"),
    "singleToilet": ("R3098661L6261", "publicBuildingCovered specialProvision requiredToilets"),
    "seniorClub": ("R3098661L6266", "coveredSeniorClub sharedLayout occupancy"),
    "hospitalFloor": ("R3098661L6272", "coveredHospital floorHasPlannedPublicToilets"),
    "tieBreak": ("R3099041L793", "voteAtPlanningBodyMeeting tiedVote"),
    "interestedMember": ("R3099041L846", "planningBodyMember matterForBodyOrCommitteeDiscussion coveredPersonalInterest"),
    "amendmentFee": ("R3098661L7956", "changeToPlansAttachedToPermit renewedLocalCommitteeHearingRequired"),
    "ownWork": ("R3098661L7980", "localAuthorityOrCitiesUnion permitForOwnNeedsWork"),
    "defect": ("R2935355L52", "sellerDelivered partOrWrongQuantity differentAsset lacksNeededQualities doesNotMatchSample otherwiseNotAsAgreed"),
    "buyerBar": ("R2935355L60", "buyerKnewOfNonConformityAtConclusion nonConformityAsStatedInSection11 specialLawGoverns contraryAgreement"),
    "sellerOmission": ("R2935355L75", "sellerKnewAtContractFormation sellerShouldHaveKnownAtContractFormation nonConformityStemsFromThoseFacts sellerDisclosed noticeImmediatelyAfterDiscovery"),
    "lateNotice": ("R2935355L68", "nonconformity promptNotice hiddenDefect sellerConcealed notifiedOnDiscovery agreementDisplaces saleBeforeCommencement"),
    "workBan": ("R3084928L303", "pregnancyMonth employerKnowsOfPregnancy writtenConsent specialistCertificateObGyn certificateDeliveredToEmployer workWithinCertificateTerms"),
    "conduct": ("R3084928L356", "pregnancyMonth employerKnew workIsOvertimeOrWeeklyRest consentAndSpecialistCertificate"),
    "lengthExcluded": ("R3037789L40", "lawApplies wageEmployee sameEmployerOrWorkplace workYearsSpanned consecutiveWorkDays"),
    "compensation": ("R3037789L102", "isWageWorker excludedBySection35 consecutiveDays workYearsSpanned writtenContractOver74Days sameEmployerOrWorkplace"),
    "priceBar": ("R3099043L691", "trader offeredToConsumer currencyIsIsraeli totalPriceOnly"),
    "taxDisplay": ("R3099043L694", "rateChanged omitsOnlyTheChange noticeProminent daysSinceChange"),
    "aboveTariff": ("R3079892L427", "bankingCorporation auxiliaryTypeExcludedUnderSection9 chargedFee tariffFee followsTariffTerms exemptUnder19b"),
    "aboveAgreement": ("R3079892L430", "isBankingCorporation feeAgreedWithCustomer agreementCoversThisCharge agreedFeeAgorot tariffFeeAgorot chargedFeeAgorot exemptedUnderSection19b"),
    "afterNotice": ("R2934136L260", "noticeDelivered noticeTime misuseTime payerFraud"),
    "payerLiable": ("R2934136L275", "payer misuse fraudulentIntent excludedOrExemptedBySection48"),
    "forfeiture": ("R3008074L136", "dismissedByEmployer policeOrPrisonService directAgreement directJustifies sectorAgreement sectorJustifies"),
    "noticeException": ("R2967520L53", "dismissedByEmployer noSeveranceUnderSec16Or17 disciplinaryTribunalDismissal withoutSeveranceInOrder statutoryDisciplinaryJurisdiction"),
    "protectedBuyer": ("R3099035L1437", "cancellationUnderDivision laterThirdPartyAcquisition goodFaith consideration"),
    "payValue": ("R3099035L1440", "courtCancelledUnderDivision restitutionImpossible"),
}


def check_rows(rows, drafts):
    solver = z3.Solver()
    tests = []
    for row in rows:
        key = row["key"]
        draft = drafts[key]
        values = _arguments(draft["facts"], row["input"])
        v, domain, when = terms(key, draft)
        solver.add(*domain, *(v[n] == x for n,x in row["input"].items()))
        require(type(row["supports"]) is bool, "Invalid expectation")
        tests.append((key, values, when, row["supports"]))
    require(solver.check() == z3.sat, "Invalid joint input")
    model = solver.model()
    output = []
    for key, values, when, expected in tests:
        require(model.eval(when).eq(z3.BoolVal(expected)), f"{key} unexpected output")
        output.append(f"Draft.{key}.supports {values} = {str(expected).lower()}")
    return " ∧\n    ".join(output)


def verify(dest):
    drafts, packets = read_all()
    cases = json.loads((HERE / "fixtures/interaction_cases.json").read_text(encoding="utf-8"))
    require(all(c.get("id") for c in cases) and len({c["id"] for c in cases}) == len(cases),
            "Each scenario needs a unique ID")
    keys = {r["key"] for c in cases for r in c["rules"]}
    lines = ["import Std", "namespace InteractionAudit"]
    sources = {}
    for k in sorted(keys):
        d = drafts[k]
        lines.append(compile_rule(k,packets[k],d))
        sources[k] = {n: packets[k][n] for n in ("title","label","url","line","source")}
        sources[k].update({n:d[n] for n in ("effect","quote","limits","when","facts")})
    for i, case in enumerate(cases,1):
        require([r["key"] for r in case["rules"]] == [r["key"] for r in case["control"]],
                "Control must retain the same rule keys")
        require(any(r['supports'] != t['supports'] for r,t in zip(case['rules'],case['control'])),
                "Expected a separating control")
        for name in ("rules","control"):
            tests = check_rows(case[name], drafts)
            lines.append(f"theorem {name}{i} :\n    {tests} := by decide +kernel")
    for alias, (k,sig) in BINDINGS.items():
        lines.append(bind(alias,k,sig,drafts[k]))
    lines.extend([(HERE/"InteractionAudit.lean").read_text(encoding="utf-8"),"end InteractionAudit"])
    dest.mkdir(parents=True,exist_ok=True)
    path = dest/"Scenarios.lean"
    path.write_text("\n\n".join(lines)+"\n",encoding="utf-8")
    subprocess.run(["lean","-DwarningAsError=true",str(path)],cwd=ROOT,check=True,timeout=120)
    report = dict(cases=cases, sources=sources, symbolic=symbolic(drafts,BINDINGS))
    (dest/"cases.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(len(cases),"cases,",len(keys),"drafts,",sum(2*len(c['rules']) for c in cases),"outcomes")


if __name__ == "__main__":
    verify(ROOT/"build/collision")
