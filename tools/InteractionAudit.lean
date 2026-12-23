/- Additional checks on shared facts, using named adapters to the original rules.
   Every conclusion concerns draft predicates. No priority assumption is implicit. -/

-- The same nonconformity, delivered goods, ordinary sale, no contractual exception.
-- If both draft effects are read as final decisions, there is no consistent
-- Boolean answer. The two implications are an explicit composition hypothesis.
theorem relianceConflict (answer : Bool) :
    ¬ ((buyerBar true (defect true false false false false true) false false = true →
          answer = false) ∧
       (sellerOmission true true true false true = true → answer = true)) := by
  cases answer <;> decide +kernel

-- An immediate notice and concealment defeat the §14 bar. §12 has no such guard.
theorem noticeBarBlocked (prompt hidden : Bool) :
    lateNotice true prompt hidden true true false false = false := by
  cases prompt <;> cases hidden <;> decide +kernel

-- Under the draft's three-factor reading of the combined §14 flag,
-- exactly the following inputs separate the two overtime predicates.
theorem missingDelivery (month : Nat) (knows consent signed delivered within : Bool) :
    (workBan month knows consent signed delivered within ≠
      conduct month knows true (consent && signed && within)) ↔
    (month ≥ 5 ∧ knows ∧ consent ∧ signed ∧ within ∧ delivered = false) := by
  simp [workBan, conduct, Draft.R3084928L303.supports, Draft.R3084928L356.supports]
  grind

-- Synchronizing all four requirements removes the mismatch for any month.
theorem includeDelivery (month : Nat) (knows consent signed delivered within : Bool) :
    workBan month knows consent signed delivered within =
      conduct month knows true (consent && signed && delivered && within) := by
  simp [workBan, conduct, Draft.R3084928L303.supports, Draft.R3084928L356.supports]

-- Wage worker, same employer, one work year, no §35 exclusion.
theorem shortTerm (days writtenTerm : Nat) (d1 : days ≥ 1) (d2 : days < 75) :
    lengthExcluded true true true 1 days = true ∧
    (compensation true false days 1 (decide (writtenTerm > 74)) true = true ↔
     writtenTerm ≤ 74) := by
  simp [lengthExcluded, compensation, Draft.R3037789L40.supports,
        Draft.R3037789L102.supports]
  grind

-- A tax-adjusted displayed amount that is also treated as a quotation.
theorem priceWindow (day : Nat) :
    (priceBar true true true false = true ∧ taxDisplay true true true day = true) ↔
    day ≤ 7 := by
  simp [priceBar, taxDisplay, Draft.R3099043L691.supports, Draft.R3099043L694.supports]

-- The lower of a negotiated and tariff price can matter even for a tariff-compliant charge.
theorem lowerFee (agreed charged tariff : Nat) (h : agreed < charged) (h' : charged ≤ tariff) :
    aboveTariff true false charged tariff true false = false ∧
    aboveAgreement true true true agreed tariff charged false = true := by
  simp [aboveTariff, aboveAgreement, Draft.R3079892L427.supports, Draft.R3079892L430.supports]
  grind

-- The same mental-state input must drive both rules for the same misuse.
theorem fraudGuard (n m : Nat) (fraud : Bool) :
    ¬ (afterNotice true n m fraud = true ∧ payerLiable true true fraud false = true) := by
  simp [afterNotice, payerLiable, Draft.R2934136L260.supports, Draft.R2934136L275.supports]

-- Section 16 has one Boolean for no OR partial severance. It cannot determine
-- the separate no-severance input in the notice rule on this reading.
theorem noNoticeDecoder (decode : Bool → Bool) :
    ¬ (∀ total : Bool, decode (forfeiture true false true true false false) =
         noticeException true total false false false) := by
  intro h
  have ha := h true
  have hb := h false
  exact (by decide +kernel : noticeException true true false false false ≠
    noticeException true false false false false) (ha.symm.trans hb)

-- The draft does not include §223(b)'s protected-acquisition alternative.
theorem protectedResale :
    protectedBuyer true true true true = true ∧ payValue true false = false := by
  decide +kernel

-- Sharing the actual disclosure fact prevents the suggested overlap.
theorem disclosedDefect (knew should defectPresent immediate : Bool) :
    sellerOmission knew should defectPresent true immediate = false := by
  simp [sellerOmission, Draft.R2935355L75.supports]

theorem concealmentDefeatsLateBar (knew should disclosed immediate : Bool) :
    sellerOmission knew should true disclosed immediate = true →
    lateNotice true false false ((knew || should) && !disclosed) immediate false false = false := by
  simp [sellerOmission, lateNotice, Draft.R2935355L75.supports, Draft.R2935355L68.supports]
  grind

-- There is exactly one amount of work under the one-day-short assumption.
theorem leaveBoundary (days : Nat) :
    (lengthExcluded true true true 1 days = true ∧
     compensation true false days 1 (decide (days + 1 > 74)) true = false) ↔ days = 74 := by
  simp [lengthExcluded, compensation, Draft.R3037789L40.supports,
        Draft.R3037789L102.supports]
  omega

theorem feeGuard (agreed charged tariff : Nat) (h : charged ≤ agreed) :
    aboveAgreement true true true agreed tariff charged false = false := by
  simp [aboveAgreement, Draft.R3079892L430.supports]
  omega

-- Negative control only. The two fraud inputs here disagree.
theorem unlinkedFraud (n m : Nat) (h : n < m) :
    afterNotice true n m false = true ∧ payerLiable true true true false = true := by
  simp [afterNotice, payerLiable, Draft.R2934136L260.supports, Draft.R2934136L275.supports, h]

-- Compare the same natural number in two separately scoped door tests.
theorem panicThreshold (n : Nat) :
    (ordinaryPanic true true n ≠ assemblyPanic true true n) ↔ n = 100 := by
  simp [ordinaryPanic, assemblyPanic, Draft.R3098661L1081.supports, Draft.R3098661L8141.supports]
  omega

-- One payment made after valid service with no stay or deadline adjustment.
theorem paymentBoundary (day : Nat) :
    sanctionLate true (sanctionInTime true true day) = true ↔ day > 30 := by
  simp [sanctionLate, sanctionInTime, Draft.R3099041L3024.supports, Draft.R3099041L3027.supports]
  <;> omega

-- A replacement grate cannot qualify by both routes even with approval.
theorem drainageExclusion (grate approved : Bool) :
    ¬ (grateWork true grate = true ∧ otherDrain true grate approved = true) := by
  cases grate <;> cases approved <;> decide +kernel

-- Feed the two special outcomes into both ordinary guards, for any occupancy.
theorem specialToiletGuards (club shared hospital planned : Bool) (n count : Nat) :
    let special := seniorClub club shared n || hospitalFloor hospital planned
    special = true →
      largePublic true (!special) n = false ∧ singleToilet true special count = false := by
  intro special h
  simp [largePublic, singleToilet, Draft.R3098661L6258.supports, Draft.R3098661L6261.supports, h]

theorem voteOverlap (tied interest : Bool) :
    (tieBreak true tied = true ∧ interestedMember true true interest = true) ↔
      tied = true ∧ interest = true := by
  simp [tieBreak, interestedMember, Draft.R3099041L793.supports, Draft.R3099041L846.supports]

theorem feeOverlap (rehearing own : Bool) :
    (amendmentFee true rehearing = true ∧ ownWork true own = true) ↔
      rehearing = true ∧ own = true := by
  simp [amendmentFee, ownWork, Draft.R3098661L7956.supports, Draft.R3098661L7980.supports]
