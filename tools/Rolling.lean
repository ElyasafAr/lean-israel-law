/- Candidate readings only. Appended to the checked Gantz program.
   Each step consumes the prior answer, preserving the statutory output.
   A partial match is deliberately open for review. -/
namespace Rolling
open Gantz

def restrict (prior : Result) (allowed : Finding) : Result :=
  { prior with enforcementAgainstSecond :=
    match prior.enforcementAgainstSecond, allowed with
    | .outsideSlice, _ => .outsideSlice
    | .notEstablished, _ | _, .no => .notEstablished
    | _, .unknown => .needsFinding
    | answer, .yes => answer }

-- CA 7113/11 ¶13. Revisit the assumed absence of fault.
def afif (d : Deal) (r : Record) (objectiveGoodFaith : Finding) : Result :=
  restrict (Gantz.overlay d r) objectiveGoodFaith

-- Test a later requirement or exclusion against the previous remedy.
def applyReading (prior : Result) (exclude allRequired : Bool)
    (xs : List Finding) : Result :=
  let matched := if allRequired then xs.all (· == .yes) else xs.contains .yes
  let absent := xs.all (· == .no)
  restrict prior (if xs.isEmpty then .unknown
    else if matched then (if exclude then .no else .yes)
    else if absent then (if exclude then .yes else .no)
    else .unknown)

theorem preservesStatute (d : Deal) (r : Record) (f : Finding)
    (exclude allRequired : Bool) (xs : List Finding) :
    (applyReading (afif d r f) exclude allRequired xs).secondPrioritySupported =
      original d := rfl

theorem cannotCreateBar (prior : Result) (allowed : Finding)
    (h : (restrict prior allowed).enforcementAgainstSecond = .barSupported) :
    prior.enforcementAgainstSecond = .barSupported := by
  cases prior with
  | mk s a => cases a <;> cases allowed <;> simp [restrict] at *

end Rolling
