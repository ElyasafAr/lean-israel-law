"""Feasibility of each decision after scope and priorities, plus dated performance tests."""
from collections import defaultdict
import z3

from consequence_audit import BITS, Effect, live, stronger
from discovery_solver import translate
from validation import require


def impossible(modes, triggers):
    # An issue has no feasible value exactly when every value is vetoed by
    # at least one active conclusion. 0, 1 and 2 cover the whole decision domain.
    return z3.And(*(z3.Or(*(t for t,m in zip(triggers,modes) if v not in BITS[m]))
                    for v in range(3)))


def certify(modes, code, idx):
    """Prove the finite-domain reduction for arbitrary activation, even for groups of ten."""
    refs = [f"x{i}" for i in range(len(modes))]
    def conj(xs):
        return " && ".join(xs) or "true"
    guard = conj([f"(!({refs[i]} && {refs[j]}))" for i,a in enumerate(modes)
                  for j,b in enumerate(modes[:i]) if BITS[a].isdisjoint(BITS[b])])
    choices = ["("+conj([f"(!{r} || accepts .{m} {v})" for r,m in zip(refs,modes)])+")"
               for v in range(3)]
    code.append(f"""theorem available{idx} : ∀ ({" ".join(refs)} : Bool),
    ({guard}) = true → ({" || ".join(choices)}) = true := by decide +kernel""")


def scan(drafts, parsed, payload, code):
    groups, edges = defaultdict(list), defaultdict(list)
    # The recorded apartment voucher review resolves the channel separately
    # from the seller's ability to accept money. Preserve the original joins.
    split = {(p["atom"],p["review"]["projection"]["key"]):p["review"]["projection"]
             for p in payload["pairs"] if p["verdict"]=="separate"}
    for key,rule in payload["rules"].items():
        for mode, issue in rule["conclusions"]:
            groups[issue].append(Effect(key,mode,issue))
    for edge in payload["links"]:
        edges[edge["atom"]].append(edge)
    rows = {k:dict(issues=[],duties=0) for k in drafts}
    templates, issues = {}, []
    solver = z3.Solver()
    solver.set(timeout=10000)
    for atom, group in sorted(groups.items()):
        raw = {e.key:parsed[e.key][2] for e in group}
        kinds = {k+"_"+n:t for k in raw for n,t in drafts[k]["facts"].items()}
        variables = {k+"_"+n:v for k in raw for n,v in parsed[k][0].items()}
        solver.reset()
        solver.add(*(c for k in raw for c in parsed[k][1]))
        for condition in payload["bindings"].get(atom,{}).get("conditions",[]):
            solver.add(translate(condition,kinds,variables))
        require(solver.check(z3.Or(*raw.values()))==z3.sat, f"No reachable trigger on {atom}")
        if len(group)==1:
            # With one active mode the test is independent of the facts.
            pre = False
        else:
            result = solver.check(impossible([e.mode for e in group],list(raw.values())))
            require(result != z3.unknown, f"Unknown raw feasibility on {atom}")
            pre = result==z3.sat
        above = stronger(group,edges[atom])
        targets = defaultdict(list)
        for e in group:
            p = split.get((atom,e.key))
            targets[p["atom"] if p else atom].append((e.key,p["mode"] if p else e.mode))
        for target, entries in targets.items():
            modes = tuple(m for k,m in entries)
            effective = [live(k,raw,above) for k,m in entries]
            require(solver.check(impossible(modes,effective))==z3.unsat,
                    f"Unresolved decision or unknown feasibility on {target}")
            if modes not in templates:
                templates[modes] = len(templates)
                certify(modes, code, templates[modes])
            index = len(issues)
            issues.append(dict(issue=target,original=atom,keys=[k for k,m in entries],modes=modes,
                               rawIncompatible=pre,proof="available"+str(templates[modes])))
            for k,m in entries:
                rows[k]["issues"].append(index)
                rows[k]["duties"] += int(m=="duty")
    summary = dict(drafts=len(rows),dutyDrafts=sum(r["duties"]>0 for r in rows.values()),
                   duties=sum(r["duties"] for r in rows.values()),issues=len(issues),
                   rawIssues=len(groups),rawIncompatible=len({i["original"] for i in issues if i["rawIncompatible"]}),
                   unresolved=0,templates=len(templates))
    return rows, issues, summary


def schedules(parsed,code):
    # Off-duty meal break on an ordinary day. No required presence, no
    # short-break substitution. The shift length is a hypothetical constraint.
    a,da,meal = parsed["R2963236L156"]
    b,db,over = parsed["R2963236L144"]
    s = z3.Solver()
    work, pause, span = z3.Ints("work pause span")
    s.add(*da,*db,work>=0,pause>=0,span>=0,a["coveredYouth"],a["workMinutes"]==work,
          z3.Not(a["beforeWeeklyRest"]),z3.Not(a["beforeHoliday"]),
          b["ageYears"]==16,b["coveredEmployment"],b["weeklyMinutes"]==5*work,
          z3.Not(over), pause<=180,z3.Implies(meal,pause>=45),work+pause<=span)
    # One uninterrupted break serves as a witness.
    for window, maximum in [(360,359),(404,359),(405,360),(480,435),(525,480)]:
        require(s.check(span==window, work>maximum)==z3.unsat and
                s.check(span==window, work==maximum, pause==(45 if maximum>=360 else 0))==z3.sat,
                "Youth meal-break window changed")
    code.append("""
-- Five equal ordinary shifts, a covered 16-year-old and one uninterrupted,
-- off-duty break. Excludes a required stay, holiday eves and other constraints.
def fits (span work pause : Nat) : Prop :=
  Draft.R2963236L144.supports true 16 (5*work) = false ∧
  (Draft.R2963236L156.supports true work false false = true → pause ≥ 45) ∧
  pause ≤ 180 ∧ work + pause ≤ span

theorem shiftBounds (span work pause : Nat) (h : fits span work pause) :
    work ≤ 480 ∧ (360 ≤ work → work + 45 ≤ span) := by
  simp [fits, Draft.R2963236L144.supports, Draft.R2963236L156.supports] at h
  omega

theorem shiftShort (work pause : Nat) (h : fits 404 work pause) : work ≤ 359 := by
  have := shiftBounds _ _ _ h
  omega

theorem eightHourWindow (work pause : Nat) (h : fits 480 work pause) : work ≤ 435 := by
  have := shiftBounds _ _ _ h
  omega

theorem shiftControls :
    fits 360 359 0 ∧ fits 404 359 0 ∧ fits 405 360 45 ∧ fits 480 435 45 ∧ fits 525 480 45 := by
  unfold fits
  decide +kernel
""")
    k = "R2934136L326"
    x,dx,cancel = parsed[k]
    s = z3.Solver()
    day,refund = x["businessDaysSinceCharge"],z3.Int("refund")
    s.add(*dx,x["chargeUnderDebitAuthorization"],z3.Not(x["excludedByMinister"]),
          x["demandGivenOnOrAfterCommencement"],z3.Not(x["contractedOutUnderSection51"]),
          z3.Not(x["excludedOrExemptedBySection48"]))
    require(s.check(cancel != (day<=3)) == z3.unsat and
            s.check(cancel, day==3, refund>=day, refund<=1) == z3.unsat and
            all(s.check(cancel,day==n,refund==day+1)==z3.sat for n in range(4)) and
            s.check(day==4,z3.Not(cancel))==z3.sat,"Refund timing control failed")
    code.append("""
-- Business day 0 is the charge date. The amount is valued on day 0,
-- but the one-day performance clock starts at delivery of the notice.
theorem refundClock (notice : Nat) :
    (Draft.R2934136L326.supports true notice false true false false = true ↔ notice ≤ 3) ∧
    (∃ refund : Nat, notice ≤ refund ∧ refund ≤ notice + 1) := by
  constructor
  · simp [Draft.R2934136L326.supports]
  · exact ⟨notice + 1, by omega, by omega⟩

theorem wrongClock (refund : Nat) :
    Draft.R2934136L326.supports true 3 false true false false = true ∧
    ¬ (3 ≤ refund ∧ refund ≤ 1) := by
  simp [Draft.R2934136L326.supports]
  omega
""")
    return [dict(keys=["R2963236L156","R2963236L144"],proofs=["shiftBounds","shiftShort","eightHourWindow","shiftControls"],
                 title="Six hours of work cannot fit in a 404-minute window",
                 titleHe="שש שעות עבודה אינן נכנסות לחלון של 404 דקות",
                 reason="For a covered 16-year-old on an ordinary day, 360 work minutes require a 45-minute break. If free to leave, that break is outside work time. At 404 minutes the schedule fails. At 405 it fits. Five identical eight-hour windows can each contain at most 435 work minutes under these assumptions. The constraint is the roster. The law does not require six hours of work.",
                 reasonHe="לנער בן 16 ביום רגיל, 360 דקות עבודה מחייבות הפסקה של 45 דקות. כשהוא חופשי לעזוב היא אינה נספרת כעבודה. 404 דקות אינן מספיקות ו־405 מספיקות. בחמש משמרות זהות של שמונה שעות אפשר לעבוד לכל היותר 435 דקות בכל אחת לפי הנחות אלה. הקושי נובע מהשיבוץ. החוק אינו דורש לעבוד שש שעות."),
            dict(keys=[k],proofs=["refundClock","wrongClock"],
                 title="The refund has two different dates",titleHe="שני מועדים שונים בהשבת חיוב",
                 reason="For a covered debit cancellation under §35(a), notice on business day three is timely. Counting the one-day refund period from the charge would make performance after that notice impossible. The charge date fixes value. The clock starts with notice, so a refund on day four fits.",
                 reasonHe="בביטול חיוב לפי סעיף 35(א), הודעה ביום העסקים השלישי עדיין במועד. אילו מנו את יום העסקים להשבה ממועד החיוב, לא ניתן היה להשיב בזמן אחרי ההודעה. יום החיוב קובע את הערך. המועד להשבה נספר מההודעה, ולכן השבה ביום הרביעי אפשרית.")]


def run(drafts, packets, parsed, payload, code):
    rows, issues, summary = scan(drafts,parsed,payload,code)
    return dict(summary=summary,rows=rows,issues=issues,findings=schedules(parsed,code))
