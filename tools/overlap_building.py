"""Conditional links inside the pinned Second Schedule. No claim about its current force."""
import z3

from validation import require


def append_checks(parsed, code):
    """One covered component at a time. No site relief or alternative compliance.

    Take an original construction permit before Part H1 and an in-construction
    change permit assessed under 8.43. Part H applies to the tested area. One
    measured item is necessary; other applicable Part H conditions are separate.
    All dates are relative to the same origin. No actual commencement date assumed.
    """
    rules = {}
    x, dx, relief = parsed["R3098661L5964"]
    # Choose one input on each side of the threshold. The ramp is 3 m long
    # (outside the short-ramp alternative), the urinal step unavoidable,
    # and the single mirror the only one in the shared service room.
    cases = [
        (6199, "Door", "5652", [True, True, True, True, None], 800, 799),
        (6200, "Ramp", "5673", [True, True, False, True, True, None, 300], 80, 81),
        (6205, "Step", "5793", [True, True, False, True, True, True, None, 450], 170, 171),
        (6208, "Mirror", "5802", [True, True, True, False, False, True, True, None, 900], 1750, 1749),
    ]
    code.append("""
-- Pinned Second Schedule, 8.43. A change during construction, original permit
-- day 1 before Part H1 on relative day 2. The tested item is covered by Part H,
-- no waivers, all remaining Part H conditions represented by 'other'.
-- Door width in mm. Ramp slope in per mille over 300 cm. Forced wall-urinal
-- step height in mm at width 450 mm. Sole mirror top in mm at bottom 900 mm.
""")
    for proof, label, line, args, good, bad in cases:
        key = "R3098661L" + line
        y, dy, ok = parsed[key]
        measure = list(y.values())[args.index(None)]
        other = z3.Bool("otherH" + line)
        solver = z3.Solver()
        solver.add(*dx, *dy, x["publicBuilding"], x["inConstructionChangePermit"],
                   x["buildingPermitDay"] == 1, x["partStartDay"] == 2,
                   x["meetsPartH"] == z3.And(other, ok))
        solver.add(*(v == arg for v, arg in zip(y.values(), args, strict=True) if arg is not None))
        area = x["addedAreaSqDm"]
        require(solver.check(relief != z3.And(area <= 3000, other, ok)) == z3.unsat,
                f"8.43 condition drift {proof}")
        for value, size, rest, expected in [(good, 3000, True, True), (bad, 3000, True, False),
                                            (good, 3001, True, False), (good, 3000, False, False)]:
            require(solver.check(measure == value, area == size, other == rest, relief == expected) == z3.sat,
                    f"8.43 boundary drift {proof}")
        call = "Draft." + key + ".supports " + " ".join(
            "value" if a is None else str(a).lower() for a in args)
        name = "changePermit" + label
        rules[proof] = [name, name + "Controls"]
        code.append(f"""
theorem {name} (area value : Nat) (other : Bool) :
    Draft.R3098661L5964.supports true true area 1 2 (other && {call}) = true ↔
      area ≤ 3000 ∧ other = true ∧ {call} = true := by
  simp [Draft.R3098661L5964.supports]

theorem {name}Controls :
    Draft.R3098661L5964.supports true true 3000 1 2 ({call.replace('value', str(good))}) = true ∧
    Draft.R3098661L5964.supports true true 3000 1 2 ({call.replace('value', str(bad))}) = false ∧
    Draft.R3098661L5964.supports true true 3001 1 2 ({call.replace('value', str(good))}) = false ∧
    Draft.R3098661L5964.supports true true 3000 1 2 (false && {call.replace('value', str(good))}) = false
    := by decide +kernel
""")

    # Separate new building. Initial permit, non-exempt main public entrance.
    x, dx, barred = parsed["R3098661L5945"]
    y, dy, duty = parsed["R3098661L6005"]
    other, accessible = z3.Bools("otherH1 accessible")
    solver = z3.Solver()
    solver.add(*dx, *dy, x["isNewPublicBuilding"], x["requestsPermitApprovalOrCompletionCertificate"],
               z3.Not(x["isChangeDuringConstruction"]),
               x["allPartConditionsMet"] == z3.And(other, z3.Implies(duty, accessible)))
    args = [True, False, True, True, False, False, 10, False, False, False, False, False]
    solver.add(*(v == arg for v, arg in zip(y.values(), args, strict=True)))
    require(solver.check(z3.Or(z3.Not(duty), barred == z3.And(other, accessible))) == z3.unsat and
            all(solver.check(other == a, accessible == b, barred == (not (a and b))) == z3.sat
                for a in (True, False) for b in (True, False)), "8.40 and 8.55 linkage drift")
    rules[6219] = ["entrancePermitBar"]
    code.append("""
-- 8.40, 8.55(a). A different case, an ordinary new public building without
-- relief. Passing the test only removes this bar, never grants a permit.
theorem entrancePermitBar (other accessible : Bool) :
    let duty := Draft.R3098661L6005.supports true false true true false false 10 false false false false false
    duty = true ∧
    (Draft.R3098661L5945.supports true true false (other && (!duty || accessible)) = true ↔
      other = false ∨ accessible = false) := by
  cases other <;> cases accessible <;> decide +kernel
""")
    rules.update(scope_controls(parsed, code))
    return rules


def scope_controls(parsed, code):
    """Compare the individual and corporate registration branches, then replay shared events."""
    names = {}
    key = "R3102746L3666"
    x, dx, register = parsed[key]
    for proof, line, name, suffix in [
            (7820, "2617", "roadLearner", " false"),
            (7888, "593", "pedestrianMachine", ""),
            (7889, "631", "personalTransport", ""),
            (7841, "2872", "drivingInstructor", " false")]:
        peer = "R3102746L" + line
        y, dy, barred = parsed[peer]
        age = x["ageYears"]
        solver = z3.Solver()
        solver.add(*dx, *dy, x["lightVehicle"], x["proposedOwners"] == 1,
                   x["meetsRule39tz"], z3.Not(x["otherArrangement"]),
                   x["individual"] != x["corporation"], age == y["ageYears"])
        args = [True, None] + ([False] if suffix else [])
        solver.add(*(v == a for v, a in zip(y.values(), args, strict=True) if a is not None))
        joint = z3.And(register, barred)
        limit = 21 if proof == 7841 else 16
        expected = z3.And(z3.Or(x["corporation"], age >= 16), age < limit)
        require(solver.check(joint != expected) == z3.unsat and
                solver.check(x["corporation"], age == 15, joint) == z3.sat and
                solver.check(x["individual"], age == 16, register) == z3.sat,
                f"Applicant branch drift {proof}")
        names[proof] = [name + "Scope"]
        code.append(f"""
-- Rule 299ב(b), one proposed owner meeting the non-age tests. Corporate
-- registration has no personal age input in law. Age concerns the actor.
theorem {name}Scope (age : Nat) (corporate : Bool) :
    (Draft.{key}.supports true corporate (!corporate) age true 1 false = true ∧
     Draft.{peer}.supports true age{suffix} = true) ↔
      (corporate = true ∨ 16 ≤ age) ∧ age < {limit} := by
  cases corporate <;> simp [Draft.{key}.supports, Draft.{peer}.supports]
""")
    # Pinned fact assignments in draft argument order. Reuse the identical
    # inputs for the solver and Lean. The control changes one relevant fact.
    events = [
        (7493, "dealerDisclosure", "R3099043L133", [True, False, True, False, False],
         "R3099043L44", [True, True, True] + [False]*6, "likelyToMisleadConsumer"),
        (7912, "registrationEmissions", "R3102746L4426", [True, True, 1989, False],
         "R3102746L4027", [True, False, False, False, True, False, False], "passedEmissionTest"),
        (8033, "passengerSeat", "R3102746L5166", [True, True, False],
         "R3102746L5146", [True, True, False], "givenApprovedOrNecessaryInstruction"),
        (8034, "passengerObstruction", "R3102746L5180", [True, True, False],
         "R3102746L5146", [True, True, False], "givenApprovedOrNecessaryInstruction"),
    ]
    for proof, name, first, left, second, right, toggle in events:
        names[proof] = [name + "Control"]
        x, dx, a = parsed[first]
        y, dy, b = parsed[second]
        solver = z3.Solver()
        solver.add(*dx, *dy)
        solver.add(*(v == arg for v, arg in zip(x.values(), left, strict=True)))
        solver.add(*(y[k] == arg for k, arg in zip(y, right, strict=True) if k != toggle))
        index = list(y).index(toggle)
        control = right.copy()
        control[index] = not right[index]
        require(solver.check(a, b, y[toggle] == right[index]) == z3.sat and
                solver.check(a, z3.Not(b), y[toggle] == control[index]) == z3.sat,
                f"Cumulative control drift {proof}")

        def call(k, args):
            return "Draft." + k + ".supports " + " ".join(str(arg).lower() for arg in args)

        code.append(f"""
-- Pair {proof}. Vary only {toggle}.
theorem {name}Control :
    {call(first, left)} = true ∧
    {call(second, right)} = true ∧
    {call(second, control)} = false := by decide +kernel
""")
    return names
