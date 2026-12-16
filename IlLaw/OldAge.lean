/-!
# Old-age pension: the monthly amount today and under bill 2246035

National Insurance Law [Consolidated Version], 5755-1995, §244(a),(b), §247א, §248 and §249, and the
private bill "הגדלת קצבת אזרח ותיק ותוספת התלויים והצמדתן לשכר הממוצע" (Knesset bill id 2246035), whose
only operative clause rewrites the three rates in §244.

Status: drafted by an agent, read a second time by two other agents, not yet checked by a person.
The sources, the readings chosen, the open questions and the test cases are in blocks/old-age-pension.md.

Scope. A person already entitled to the pension, to whom the income test in §245(b) does not apply.
Not modelled: entitlement and the qualifying period (§245, §246); the reduced pension and its floor
(§245(b)); the resident treated as insured, for whom §244(ג) does not list §247א or §248; §244(ג1);
rates raised by the Minister (§244(ד)); the pre-2019 thresholds in §248; how deferral years are counted
(§249(a)–(c), §250); the disabled person's top-up (§251); a spouse who draws a pension of their own;
any rule outside §244–§251. The bill also moves the §245(b) floor and the §251 comparison amount.

Amounts are exact, in units of 10⁻⁷ shekel, so no percentage is rounded on the way.
PensionImpact.lean rounds components before increments for the simulator. This file also
keeps the unrounded reference calculations so interpretations can be compared separately.
-/
namespace IlLaw.OldAge

/-- §248, the rule from 2019: 2% of the pension per insurance year, at most 50%. -/
def seniorityPct (years : Nat) : Nat := min (2 * years) 50

/-- The two amounts the statute takes percentages of, in whole shekels. -/
structure Params where
  /-- הסכום הבסיסי that old-age pensions are computed from. -/
  basic : Nat
  /-- השכר הממוצע, which the bill would substitute for the basic amount. -/
  wage : Nat

/-- What must be known about the person. -/
structure Facts where
  /-- Has reached the age of 80 (§247א). -/
  age80 : Bool
  /-- Has a dependent spouse within §247(1) or (3). -/
  spouse : Bool
  /-- Dependent children within §247(2). Only the first two count (§244(b)(2)). -/
  children : Nat
  /-- Insurance years counted under §248. -/
  insuredYears : Nat
  /-- Years counted for the deferral increment under §249. -/
  deferralYears : Nat

/-- Points the text does not settle. Each is a switch, so nothing is decided silently. -/
structure Reading where
  /-- §248 increases "הקצבה, והתוספת כאמור בסעיף 247א". Does "הקצבה" include the dependants' supplement,
      which §244(b) pays "בנוסף לקצבה שלו"? -/
  seniorityOnDependants : Bool
  /-- §249 increases "הקצבה שהוא זכאי לה לפי הסעיפים הקודמים". Does that reach the §247א supplement? -/
  deferralOnAge80 : Bool
  /-- And does it reach the dependants' supplement? -/
  deferralOnDependants : Bool

/-- Pilot assumption. §248 does not explicitly name the spouse and child supplements.
    Apply seniority to both. Deferral includes the age-80 increment but provisionally
    excludes dependants. These choices remain open to legal review. -/
def Reading.default : Reading := ⟨true, true, false⟩

/-- Alternative used in the original independent examples, before component rounding. -/
def Reading.personalOnly : Reading := ⟨false, true, false⟩

/-- §247א pays "ההפרש שבין 18.7% לבין השיעור האמור בסעיף 244(א)". The bill changes that rate to 20% of
    another amount and does not amend §247א. These are the readings of what is left. -/
inductive Age80 where
  /-- 18.7% is below 20%, a supplement cannot be negative, so nothing is paid. -/
  | nothing
  /-- The supplement keeps its present size, 1% of the basic amount. -/
  | keepBasic
  /-- Each percentage keeps its own base: 18.7% of the basic amount less 20% of the wage, if positive. -/
  | mixed
  /-- The unsigned difference, 1.3%, of the average wage. -/
  | unsignedOfWage

/-- The text being applied. -/
inductive Version where
  /-- The law as in force. -/
  | law
  /-- The bill, with §247א read as stated. -/
  | bill (a : Age80)

/-- §244(a): the person's own pension, in thousandths of a shekel. -/
def pensionBase (v : Version) (p : Params) : Nat :=
  match v with
  | .law => 177 * p.basic
  | .bill _ => 200 * p.wage

/-- §247א: the supplement at 80, in thousandths of a shekel. -/
def age80Base (v : Version) (p : Params) : Nat :=
  match v with
  | .law => 10 * p.basic
  | .bill .nothing => 0
  | .bill .keepBasic => 10 * p.basic
  | .bill .mixed => 187 * p.basic - 200 * p.wage
  | .bill .unsignedOfWage => 13 * p.wage

/-- §244(b): the supplement for a dependent spouse and for each of the first two children,
    in thousandths of a shekel. -/
def dependantsBase (v : Version) (p : Params) (f : Facts) : Nat :=
  match v with
  | .law => (if f.spouse then 89 * p.basic else 0) + min f.children 2 * (56 * p.basic)
  | .bill _ => (if f.spouse then 100 * p.wage else 0) + min f.children 2 * (70 * p.wage)

/-- §248: 2% per insurance year, at most 50%. In hundredths, 100 meaning no increase. -/
def seniority (f : Facts) : Nat := 100 + seniorityPct f.insuredYears

/-- §249: 5% per year counted. In hundredths. -/
def deferral (f : Facts) : Nat := 100 + 5 * f.deferralYears

/-- The monthly amount, exact, in units of 10⁻⁷ shekel. Deferral applies to the pension as already
    increased by seniority, as the Institute's published example does (2,000 becomes 2,200 after two years). -/
def exact (r : Reading) (v : Version) (p : Params) (f : Facts) : Nat :=
  pensionBase v p * (seniority f * deferral f)
  + (if f.age80 then age80Base v p * (seniority f * (if r.deferralOnAge80 then deferral f else 100)) else 0)
  + dependantsBase v p f * ((if r.seniorityOnDependants then seniority f else 100)
      * (if r.deferralOnDependants then deferral f else 100))

/-- Nearest whole shekel, halves up. -/
def shekels (x : Nat) : Nat := (x + 5000000) / 10000000

/-- Whole shekels, rounding the total once. -/
def roundedTotal (r : Reading) (v : Version) (p : Params) (f : Facts) : Nat := shekels (exact r v p f)

/-- Whole shekels, rounding the person's own pension (with the age-80 supplement), the spouse supplement
    and each child's supplement separately. Stated for a person with no seniority and no deferral. -/
def roundedParts (v : Version) (p : Params) (f : Facts) : Nat :=
  shekels ((pensionBase v p + (if f.age80 then age80Base v p else 0)) * 10000)
  + shekels (dependantsBase v p { f with children := 0 } * 10000)
  + min f.children 2 * shekels (dependantsBase v p { f with spouse := false, children := 1 } * 10000)

/-! ## What holds for every person -/

theorem seniority_ge (f : Facts) : 100 ≤ seniority f := by unfold seniority; omega
theorem deferral_ge (f : Facts) : 100 ≤ deferral f := by unfold deferral; omega

private theorem dependants_le (a : Age80) (p : Params) (f : Facts) (h : 187 * p.basic ≤ 200 * p.wage) :
    dependantsBase .law p f ≤ dependantsBase (.bill a) p f := by
  simp only [dependantsBase]
  apply Nat.add_le_add
  · cases f.spouse <;> simp <;> omega
  · apply Nat.mul_le_mul_left
    omega

/-- If 18.7% of the basic amount is not more than 20% of the average wage, then no person within the
    scope of this block is paid less under the bill than under the law, exact amounts compared, whichever
    way the open points and §247א are read. -/
theorem nobodyLoses (r : Reading) (a : Age80) (p : Params) (h : 187 * p.basic ≤ 200 * p.wage) (f : Facts) :
    exact r .law p f ≤ exact r (.bill a) p f := by
  unfold exact
  apply Nat.add_le_add
  · -- pension and age-80 supplement together
    cases hf : f.age80
    · simp only [pensionBase, Bool.false_eq_true, ite_false, Nat.add_zero]
      apply Nat.mul_le_mul_right
      omega
    · simp only [ite_true]
      -- the multiplier on the supplement never exceeds the multiplier on the pension
      have hm : seniority f * (if r.deferralOnAge80 then deferral f else 100) ≤ seniority f * deferral f := by
        apply Nat.mul_le_mul_left
        cases r.deferralOnAge80 <;> simp <;> exact deferral_ge f
      have h1 : pensionBase .law p * (seniority f * deferral f)
          + age80Base .law p * (seniority f * (if r.deferralOnAge80 then deferral f else 100))
          ≤ (187 * p.basic) * (seniority f * deferral f) := by
        have e : (187 * p.basic) * (seniority f * deferral f)
            = 177 * p.basic * (seniority f * deferral f) + 10 * p.basic * (seniority f * deferral f) := by
          rw [← Nat.add_mul]; congr 1; omega
        rw [e]
        simp only [pensionBase, age80Base]
        exact Nat.add_le_add_left (Nat.mul_le_mul_left _ hm) _
      have h2 : (187 * p.basic) * (seniority f * deferral f) ≤ pensionBase (.bill a) p * (seniority f * deferral f) := by
        apply Nat.mul_le_mul_right
        simp only [pensionBase]
        exact h
      exact Nat.le_trans (Nat.le_trans h1 h2) (Nat.le_add_right _ _)
  · apply Nat.mul_le_mul_right
    exact dependants_le a p f h

/-- The condition cannot be weakened when §247א is read as paying nothing: if 18.7% of the basic amount
    exceeds 20% of the wage, a single person aged 80 with no seniority is paid less under the bill. -/
theorem someoneLoses (r : Reading) (p : Params) (h : 200 * p.wage < 187 * p.basic) :
    exact r (.bill .nothing) p ⟨true, false, 0, 0, 0⟩ < exact r .law p ⟨true, false, 0, 0, 0⟩ := by
  cases r with
  | mk a b c => cases a <;> cases b <;> cases c <;>
      simp [exact, pensionBase, age80Base, dependantsBase, seniority, deferral, seniorityPct] <;> omega

/-- The same comparison after rounding the total to whole shekels. -/
theorem nobodyLosesRounded (r : Reading) (a : Age80) (p : Params) (h : 187 * p.basic ≤ 200 * p.wage)
    (f : Facts) : roundedTotal r .law p f ≤ roundedTotal r (.bill a) p f := by
  unfold roundedTotal shekels
  exact Nat.div_le_div_right (Nat.add_le_add_right (nobodyLoses r a p h f) _)

/-- Today, reaching 80 adds 1% of the basic amount, increased by seniority (and by deferral if §249
    reaches the supplement). -/
theorem law_age80_adds (r : Reading) (p : Params) (f : Facts) :
    exact r .law p { f with age80 := true } = exact r .law p { f with age80 := false }
      + 10 * p.basic * (seniority f * (if r.deferralOnAge80 then deferral f else 100)) := by
  simp [exact, pensionBase, age80Base, dependantsBase, seniority, deferral]
  omega

/-- Under the bill, with §247א read as paying nothing, reaching 80 changes nothing. -/
theorem bill_age80_adds_nothing (r : Reading) (p : Params) (f : Facts) :
    exact r (.bill .nothing) p { f with age80 := true } = exact r (.bill .nothing) p { f with age80 := false } := by
  simp [exact, pensionBase, age80Base, dependantsBase, seniority, deferral]

/-- From the second child on, another child changes nothing (§244(b)(2)). -/
theorem thirdChild (r : Reading) (v : Version) (p : Params) (f : Facts) (h : 2 ≤ f.children) :
    exact r v p { f with children := f.children + 1 } = exact r v p f := by
  have m : min (f.children + 1) 2 = min f.children 2 := by omega
  cases v <;> simp [exact, pensionBase, age80Base, dependantsBase, seniority, deferral, m]

/-- From 25 insurance years on, another year changes nothing (§248). -/
theorem seniorityCap (r : Reading) (v : Version) (p : Params) (f : Facts) (h : 25 ≤ f.insuredYears) :
    exact r v p { f with insuredYears := f.insuredYears + 1 } = exact r v p f := by
  have a : seniorityPct (f.insuredYears + 1) = 50 := by unfold seniorityPct; omega
  have b : seniorityPct f.insuredYears = 50 := by unfold seniorityPct; omega
  cases v <;> simp [exact, pensionBase, age80Base, dependantsBase, seniority, deferral, a, b]

/-- With no seniority and no deferral the open points make no difference. -/
theorem readingsAgree (r s : Reading) (v : Version) (p : Params) (f : Facts)
    (hy : f.insuredYears = 0) (hd : f.deferralYears = 0) : exact r v p f = exact s v p f := by
  cases r with
  | mk a b c => cases s with
    | mk a' b' c' =>
      cases a <;> cases b <;> cases c <;> cases a' <;> cases b' <;> cases c' <;>
        simp [exact, seniority, deferral, seniorityPct, hy, hd]

/-! ## 2026 -/

/-- Basic amount 3 from 1 January 2026, as published by the National Insurance Institute. It is the one
    that reproduces the published pension rates; basic amount 1 (10,514) would give 1,861 for an individual. -/
def basic2026 : Nat := 10382

/-- The two average-wage figures the Institute publishes for benefits from 1 January 2026. Which of them
    the bill's "השכר הממוצע" means has not been settled here. -/
def wage2026Low : Nat := 13566
def wage2026High : Nat := 13769

def low2026 : Params := ⟨basic2026, wage2026Low⟩
def high2026 : Params := ⟨basic2026, wage2026High⟩

/-- On the 2026 figures no person within scope is paid less under the bill, on either wage figure and
    under every reading modelled. -/
theorem nobodyLoses2026 (r : Reading) (a : Age80) (f : Facts) :
    exact r .law low2026 f ≤ exact r (.bill a) low2026 f ∧
    exact r .law high2026 f ≤ exact r (.bill a) high2026 f :=
  ⟨nobodyLoses r a low2026 (by decide) f, nobodyLoses r a high2026 (by decide) f⟩

/-- The eight rates published for 1 January 2026 (individual 1,838; aged 80 1,941; couple 2,762; couple
    aged 80 2,865; with one child 2,419 and 3,343; with two or more 3,000 and 3,924) come out under both
    rounding rules. The two rules are not the same rule: see the next example. -/
example :
    (roundedTotal .default .law low2026 ⟨false, false, 0, 0, 0⟩ = 1838 ∧ roundedParts .law low2026 ⟨false, false, 0, 0, 0⟩ = 1838) ∧
    (roundedTotal .default .law low2026 ⟨true, false, 0, 0, 0⟩ = 1941 ∧ roundedParts .law low2026 ⟨true, false, 0, 0, 0⟩ = 1941) ∧
    (roundedTotal .default .law low2026 ⟨false, true, 0, 0, 0⟩ = 2762 ∧ roundedParts .law low2026 ⟨false, true, 0, 0, 0⟩ = 2762) ∧
    (roundedTotal .default .law low2026 ⟨true, true, 0, 0, 0⟩ = 2865 ∧ roundedParts .law low2026 ⟨true, true, 0, 0, 0⟩ = 2865) ∧
    (roundedTotal .default .law low2026 ⟨false, false, 1, 0, 0⟩ = 2419 ∧ roundedParts .law low2026 ⟨false, false, 1, 0, 0⟩ = 2419) ∧
    (roundedTotal .default .law low2026 ⟨false, true, 1, 0, 0⟩ = 3343 ∧ roundedParts .law low2026 ⟨false, true, 1, 0, 0⟩ = 3343) ∧
    (roundedTotal .default .law low2026 ⟨false, false, 2, 0, 0⟩ = 3000 ∧ roundedParts .law low2026 ⟨false, false, 2, 0, 0⟩ = 3000) ∧
    (roundedTotal .default .law low2026 ⟨false, true, 5, 0, 0⟩ = 3924 ∧ roundedParts .law low2026 ⟨false, true, 5, 0, 0⟩ = 3924) := by
  decide +kernel

/-- The two rounding rules can differ even with no increments. -/
example :
    roundedTotal .default (.bill .nothing) low2026 ⟨false, true, 2, 0, 0⟩ = 5969 ∧
    roundedParts (.bill .nothing) low2026 ⟨false, true, 2, 0, 0⟩ = 5970 ∧
    roundedTotal .default .law low2026 ⟨true, false, 1, 0, 0⟩ = 2523 ∧
    roundedParts .law low2026 ⟨true, false, 1, 0, 0⟩ = 2522 := by
  decide +kernel

/-- Exact amounts a second reader computed from the statute without seeing this file, personal-only reading:
    24 years; 25 years and two deferral years; aged 80 with spouse, two children, 10 years and one
    deferral year; aged 80 with 30 years and three deferral years. Law, then the bill with §247א paying
    nothing, then with the supplement kept. -/
example :
    exact .personalOnly .law low2026 ⟨false, false, 0, 24, 0⟩ = 27196687200 ∧
    exact .personalOnly .law low2026 ⟨false, false, 0, 25, 2⟩ = 30320631000 ∧
    exact .personalOnly .law low2026 ⟨true, true, 2, 10, 1⟩ = 45329888400 ∧
    exact .personalOnly .law low2026 ⟨true, false, 0, 30, 3⟩ = 33489736500 ∧
    exact .personalOnly (.bill .nothing) low2026 ⟨false, false, 0, 24, 0⟩ = 40155360000 ∧
    exact .personalOnly (.bill .nothing) low2026 ⟨true, true, 2, 10, 1⟩ = 66744720000 ∧
    exact .personalOnly (.bill .nothing) low2026 ⟨true, false, 0, 30, 3⟩ = 46802700000 ∧
    exact .personalOnly (.bill .keepBasic) low2026 ⟨true, true, 2, 10, 1⟩ = 68052852000 ∧
    exact .personalOnly (.bill .keepBasic) low2026 ⟨true, false, 0, 30, 3⟩ = 48593595000 ∧
    exact .personalOnly (.bill .unsignedOfWage) low2026 ⟨true, false, 0, 30, 3⟩ = 49844875500 := by
  decide +kernel

/-- What the open points are worth. A couple with 25 insurance years: 3,680.42 if seniority leaves the
    dependants' supplement alone, 4,142.42 if it increases it. Aged 80 with 30 years and three deferral
    years: 3,348.97 if deferral reaches the age-80 supplement, 3,325.61 if it does not. -/
example :
    exact .personalOnly .law low2026 ⟨false, true, 0, 25, 0⟩ = 36804190000 ∧
    exact .default .law low2026 ⟨false, true, 0, 25, 0⟩ = 41424180000 ∧
    exact .personalOnly .law low2026 ⟨true, false, 0, 30, 3⟩ = 33489736500 ∧
    exact ⟨false, false, false⟩ .law low2026 ⟨true, false, 0, 30, 3⟩ = 33256141500 := by
  decide +kernel

end IlLaw.OldAge
