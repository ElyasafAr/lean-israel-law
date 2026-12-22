import Std

/- A positive result constrains a decision about one actor, subject and event.
   Silence imposes no condition. These are proposed interpretations. -/
namespace Consequences
inductive Mode where
  | duty | forbid | permit | exempt | right | deny | holds | excludes
  deriving DecidableEq

-- For actions: 0 prohibited, 1 discretionary, 2 required.
-- For entitlements and facts: 0 negative, 1 positive.
def accepts (mode : Mode) (value : Nat) : Bool :=
  match mode with
  | .duty => value == 2
  | .forbid => value == 0
  | .permit => value == 1 || value == 2
  | .exempt => value == 0 || value == 1
  | .right | .holds => value == 1
  | .deny | .excludes => value == 0

structure Conclusion where
  issue : String
  mode : Mode
  triggered : Bool

def compatible (a b : Mode) : Bool :=
  [0,1,2].any fun v => accepts a v && accepts b v

def survives (trigger : Bool) (stronger : List Bool) : Bool :=
  trigger && !stronger.any id

def conflict (a b : Conclusion) (activeA activeB : Bool) : Bool :=
  a.issue == b.issue && activeA && activeB && !compatible a.mode b.mode

theorem blocked (trigger : Bool) (others : List Bool) :
    survives trigger (true :: others) = false := by simp [survives]

theorem meaningful (mode : Mode) : compatible mode mode = true := by
  cases mode <;> decide +kernel

theorem noJointDecision (a b : Mode) (h : compatible a b = false) (v : Nat) :
    ¬ (accepts a v = true ∧ accepts b v = true) := by
  cases a <;> cases b <;> simp [compatible, accepts] at * <;> omega
