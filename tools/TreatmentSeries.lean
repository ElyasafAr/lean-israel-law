/- Sandbox for reviewing successive proposals. Append to Gantz and Rolling.
   New findings independently test assumptions of the earlier prototype.
   They are human judgments. No finding infers title, notice or authority. -/
namespace TreatmentSeries
open Gantz

inductive Step where
  | keep | knowledge | inquiry | estoppel
  deriving DecidableEq

structure Facts where
  deal : Deal := ordinary
  record : Record := findings
  freeOfDisqualifyingKnowledge : Finding := .yes
  inquiryAdequate : Finding := .yes
  estoppelInScope : Finding := .no
  attributableRepresentation : Finding := .unknown
  reasonableReliance : Finding := .unknown
  detrimentalChange : Finding := .unknown

inductive Branch where
  | unmodeled | outside | consider | incomplete | unsupported
  deriving DecidableEq

def separate (x : Facts) : Branch :=
  let conditions := [x.attributableRepresentation, x.reasonableReliance, x.detrimentalChange]
  if x.estoppelInScope == .no then .outside
  else if x.estoppelInScope == .unknown then .incomplete
  else if Finding.no ∈ conditions then .unsupported
  else if Finding.unknown ∈ conditions then .incomplete
  else .consider

abbrev Answer := Result × Branch

def applyStep (x : Facts) (prior : Answer) : Step → Answer
  | .keep => prior
  | .knowledge => (Rolling.restrict prior.1 x.freeOfDisqualifyingKnowledge, prior.2)
  | .inquiry => (Rolling.restrict prior.1 x.inquiryAdequate, prior.2)
  | .estoppel => (prior.1, separate x)

def run (x : Facts) (steps : List Step) : Answer :=
  steps.foldl (applyStep x) (Gantz.overlay x.deal x.record, .unmodeled)

theorem appendStep (x : Facts) (xs : List Step) (s : Step) :
    run x (xs ++ [s]) = applyStep x (run x xs) s := by
  simp [run, List.foldl_append]

theorem preserves (x : Facts) (xs : List Step) (a : Answer) :
    (xs.foldl (applyStep x) a).1.secondPrioritySupported = a.1.secondPrioritySupported := by
  induction xs generalizing a with
  | nil => rfl
  | cons s xs ih =>
    rw [List.foldl_cons, ih]
    cases s <;> rfl

theorem statutoryInvariant (x : Facts) (xs : List Step) :
    (run x xs).1.secondPrioritySupported = original x.deal := by
  unfold run
  rw [preserves]
  rfl

theorem unchanged (x : Facts) (xs : List Step) :
    run x (xs ++ [.keep]) = run x xs := by rw [appendStep]; rfl

theorem independent (x : Facts) (xs : List Step) :
    (run x (xs ++ [.estoppel])).1 = (run x xs).1 := by rw [appendStep]; rfl

theorem noNewBar (x : Facts) (xs : List Step) (a : Answer)
    (h : (xs.foldl (applyStep x) a).1.enforcementAgainstSecond = .barSupported) :
    a.1.enforcementAgainstSecond = .barSupported := by
  induction xs generalizing a with
  | nil => exact h
  | cons s xs ih =>
    have hp := ih (applyStep x a s) h
    cases s with
    | keep | estoppel => exact hp
    | knowledge => exact Rolling.cannotCreateBar _ _ hp
    | inquiry => exact Rolling.cannotCreateBar _ _ hp

end TreatmentSeries
