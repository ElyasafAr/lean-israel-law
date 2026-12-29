/- Appended to a checked draft. Findings are hypothetical, not fact extraction.
   Preserve the statutory answer. A separate route does not establish the target. -/
namespace Discovered

abbrev Finding := Option Bool

inductive Op where
  | keep | requireFact | exclude | separate
  deriving DecidableEq

structure State where
  statute : Bool
  ground : Finding
  branches : List Finding
  deriving DecidableEq

def both (a b : Finding) : Finding :=
  if a == some false || b == some false then some false
  else if a == some true then b else none

def step (p : State) (op : Op) (x : Finding) : State :=
  match op with
  | .keep => p
  | .requireFact => { p with ground := both p.ground x }
  | .exclude => { p with ground := both p.ground (x.map Bool.not) }
  | .separate => { p with branches := p.branches ++ [x] }

def run (p : State) (ops : List (Op × Finding)) : State :=
  ops.foldl (fun prev item => step prev item.1 item.2) p

theorem preserves (p : State) (ops : List (Op × Finding)) :
    (run p ops).statute = p.statute := by
  induction ops generalizing p with
  | nil => rfl
  | cons s rest ih =>
    change (run (step p s.1 s.2) rest).statute = _
    rw [ih]
    cases s with | mk op x => cases op <;> rfl

theorem cannotCreate (p : State) (ops : List (Op × Finding))
    (h : (run p ops).ground = some true) : p.ground = some true := by
  induction ops generalizing p with
  | nil => exact h
  | cons s rest ih =>
    have hp := ih (step p s.1 s.2) h
    cases s with
    | mk op x =>
      cases op <;> simp [step, both] at hp <;> grind

theorem independent (p : State) (x : Finding) :
    (step p .separate x).ground = p.ground := rfl

end Discovered
