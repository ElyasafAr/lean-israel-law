/- Candidate only, CA 2643/97. The generated §9 draft precedes this file.
   A conservative test of a specific argument against enforcement, not a
   general priority rule. Required findings are supplied by a human. -/
namespace Gantz

structure Deal where
  conflictingUndertakingToAnother : Bool
  secondBeforeFirstRegistered : Bool
  eitherUndertakingBeforeLawBegan : Bool
  conflictGovernedBySection80 : Bool
  secondDealUnapprovedInDesignatedLand : Bool
  secondActedInGoodFaith : Bool
  secondGaveConsideration : Bool
  secondRegistered : Bool
  secondLostGoodFaith : Bool
  registrationTime : Nat
  goodFaithLostTime : Nat

-- Same order as the digest-pinned source. 'registered' means the transaction.
def original (d : Deal) : Bool :=
  Draft.R2962156L47.supports d.conflictingUndertakingToAnother
    d.secondBeforeFirstRegistered d.eitherUndertakingBeforeLawBegan
    d.conflictGovernedBySection80 d.secondDealUnapprovedInDesignatedLand
    d.secondActedInGoodFaith d.secondGaveConsideration d.secondRegistered
    d.secondLostGoodFaith d.registrationTime d.goodFaithLostTime

inductive Finding where
  | yes | no | unknown
  deriving DecidableEq, Repr

structure Record where
  -- Includes temporal applicability, authority and other relevant circumstances.
  applicable : Finding
  couldRecord : Finding
  omittedNote : Finding
  secondChecked : Finding
  secondTookPossession : Finding
  secondRecordedNote : Finding
  causedConflictWithoutSecondFault : Finding
  enforcementInBadFaith : Finding

inductive Response where
  | barSupported | notEstablished | needsFinding | outsideSlice
  deriving DecidableEq, Repr

structure Result where
  secondPrioritySupported : Bool
  enforcementAgainstSecond : Response
  deriving DecidableEq, Repr

-- Limit this prototype to ordinary transactions and the unregistered
-- second deal. No inference about deals outside this narrow comparison.
def inSlice (d : Deal) : Bool :=
  d.conflictingUndertakingToAnother && d.secondBeforeFirstRegistered &&
  !d.eitherUndertakingBeforeLawBegan && !d.conflictGovernedBySection80 &&
  !d.secondDealUnapprovedInDesignatedLand && d.secondActedInGoodFaith &&
  d.secondGaveConsideration && !d.secondRegistered && !d.secondLostGoodFaith

def factors (r : Record) (requirePossession : Bool := true) : List Finding :=
  [r.couldRecord, r.omittedNote, r.secondChecked, r.secondRecordedNote,
   r.causedConflictWithoutSecondFault, r.enforcementInBadFaith] ++
  if requirePossession then [r.secondTookPossession] else []

def remedy (d : Deal) (r : Record) (requirePossession : Bool := true) : Response :=
  if !inSlice d || r.applicable == .no then .outsideSlice
  else if r.applicable == .unknown then .needsFinding
  else if Finding.no ∈ factors r requirePossession then .notEstablished
  else if Finding.unknown ∈ factors r requirePossession then .needsFinding
  else .barSupported

def overlay (d : Deal) (r : Record) : Result :=
  ⟨original d, remedy d r⟩

theorem preservesPriority (d : Deal) (r : Record) :
    (overlay d r).secondPrioritySupported = original d := rfl

theorem barRequiresFindings (d : Deal) (r : Record)
    (h : (overlay d r).enforcementAgainstSecond = .barSupported) :
    inSlice d = true ∧ r.applicable = .yes ∧ ∀ x ∈ factors r, x = .yes := by
  change remedy d r = .barSupported at h
  unfold remedy at h
  split at h
  · contradiction
  split at h
  · contradiction
  split at h
  · contradiction
  split at h
  · contradiction
  have hi : inSlice d = true := by grind
  have ha : r.applicable = .yes := by cases e : r.applicable <;> grind
  refine ⟨hi, ha, ?_⟩
  intro x hx
  cases x <;> grind

theorem registrationOutside (d : Deal) (r : Record) (h : d.secondRegistered = true) :
    (overlay d r).enforcementAgainstSecond = .outsideSlice := by
  simp [overlay, remedy, inSlice, h]

theorem omissionAloneInsufficient (d : Deal) (r : Record)
    (missing : r.causedConflictWithoutSecondFault = .unknown) :
    (overlay d r).enforcementAgainstSecond ≠ .barSupported := by
  intro h
  have h' := (barRequiresFindings d r h).2.2 r.causedConflictWithoutSecondFault
    (by simp [factors])
  simp [missing] at h'

def ordinary : Deal := ⟨true, true, false, false, false, true, true, false, false, 10, 0⟩
def findings : Record := ⟨.yes, .yes, .yes, .yes, .yes, .yes, .yes, .yes⟩

-- One proposed correction: possession is evidence for the human reviewer.
-- The independent finding of fault-free causation is still necessary.
def evidenceReading (d : Deal) (r : Record) : Result :=
  ⟨original d, remedy d r false⟩

def withoutPossession : Record := { findings with secondTookPossession := .no }

theorem possessionSeparates :
    overlay ordinary withoutPossession = ⟨false, .notEstablished⟩ ∧
    evidenceReading ordinary withoutPossession = ⟨false, .barSupported⟩ := by
  decide +kernel

theorem evidenceStillRequiresCausation (d : Deal) (r : Record)
    (h : (evidenceReading d r).enforcementAgainstSecond = .barSupported) :
    r.causedConflictWithoutSecondFault = .yes := by
  change remedy d r false = .barSupported at h
  have mem : r.causedConflictWithoutSecondFault ∈ factors r false := by simp [factors]
  unfold remedy at h
  split at h
  · contradiction
  split at h
  · contradiction
  split at h
  · contradiction
  split at h
  · contradiction
  cases e : r.causedConflictWithoutSecondFault <;> grind

-- Even the entire original input record cannot recover the remedy.
theorem noStatutoryShortcut :
    ¬ ∃ f : Deal → Response, ∀ d r, f d = (overlay d r).enforcementAgainstSecond := by
  rintro ⟨f, h⟩
  have clash := (h ordinary findings).symm.trans
    (h ordinary { findings with causedConflictWithoutSecondFault := .unknown })
  exact (by decide : Response.barSupported ≠ Response.needsFinding) clash

end Gantz
