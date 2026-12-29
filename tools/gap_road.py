"""Context checks for transport gaps, using the pinned draft predicates."""
from pathlib import Path

import z3

from validation import require


def schedule_fines():
    source = Path(__file__).resolve().parents[1] / "contributions/sources/3079192.txt"
    table = source.read_text().split("== תוספת ראשונה ==")[1].split("== תוספת שנייה ==")[0]
    fines = [int(row.split("||")[-1].strip().replace(",", ""))
             for row in table.splitlines() if row.startswith("| (")]
    require(len(fines) == 355 and set(fines) == {100, 250, 500, 750, 1000, 1500},
            "Recheck traffic phase-in bands against the changed First Schedule")
    return sorted(set(fines))


def append_checks(parsed, code):
    proofs = {}
    yes, no = True, False

    def check(key, indices, label, cases):
        variables, domain, trigger = parsed[key]
        solver = z3.Solver()
        solver.add(*domain)
        claims = []
        for expected, args in cases:
            solver.push()
            solver.add(*(var == val for var, val in zip(variables.values(), args, strict=True)))
            require(solver.check() == z3.sat and solver.check(trigger != expected) == z3.unsat,
                    f"Transport witness drift in {label} {args}")
            solver.pop()
            inputs = " ".join(str(a).lower() for a in args)
            claims.append(f"Draft.{key}.supports {inputs} = {str(expected).lower()}")
        name = "road_" + label
        code.append(f"theorem {name} :\n    " + " ∧\n    ".join(claims) + " := by decide +kernel\n")
        for index in indices:
            proofs.setdefault(f"gap_{key}_{index}", []).append(name)

    # Objection decision at day 2. No extension vs a real extension to day 40.
    check("R3079192L187", [8], "appeal", [
        (2 <= day <= end, [yes]*5 + [extended, 0, 2, day, 32, end])
        for extended, end in [(no, 32), (yes, 40)]
        for day in ([2, 32, 33, 40, 41] if extended else [1, 2, 32, 33])])

    # Local rail, same-day demand and notice, no objection or special reasons.
    # Day 46 execution avoids assuming execution can begin on day 31.
    rail = "R3082725L569"
    check(rail, [9], "filingBar", [
        (paid or day <= 30 or day > 46, [yes, no, paid, 20, yes, 0, 30, not paid, 46, day])
        for paid in (no, yes) for day in range(30, 48)])
    check("R3082725L624", [7], "force", [
        (para != 16 and not injury,
         [yes, no, no, no, no, no, no, para, no, yes, yes, injury])
        for para in (15, 16, 17) for injury in (no, yes)])
    check("R3082725L803", [2, 3], "transfer", [
        (a != b, [yes, yes, a, b]) for a in (11, 12) for b in (11, 12)])
    check("R3082725L864", [2], "possession", [
        (day <= 60 or (day >= 91 and advance >= 30), [yes, yes, day, 0, 60, yes, advance, 91, no])
        for day in (61, 90, 91) for advance in (29, 30)])

    def traffic(line, indices, label, cases):
        check("R3102746L" + str(line), indices, label, cases)

    traffic(1591, [1], "tricycle", [(n in (123, 126, 131, 133, 134), [yes, n, no])
                                    for n in (123, 124, 125, 126, 131, 132, 133, 134, 135)])
    traffic(2292, [1], "medical", [(a in (60, 65, 70, 72, 74, 76), [yes, a, max(0, (a-70)//2)])
                                   for a in range(60, 77)])
    traffic(3213, [1], "term", [(m != 24 if tractor else m > 12, [tractor, m, no, no])
                                for tractor in (yes, no) for m in (12, 13, 23, 24, 25)])
    traffic(392, [1], "sign", [(s in (201, 212, 701, 721, 723, 729), [yes, s])
                               for s in (200, 201, 212, 213, 629, 700, 701, 721, 722, 723, 729, 730)])
    traffic(5088, [1, 2], "fare", [(a != b, [yes, a, b]) for a in (6, 7, 8) for b in (6, 7, 8)])
    # Fix the outside amount to the pinned item, separately for each transfer route.
    for line, prefix, amount in [
        (6253, [yes]*3, 602), (6272, [yes]*3, 1267), (6281, [yes]*3 + [no], 541),
        (6315, [yes]*3 + [no, no], 87), (6315, [yes, yes, no, yes, no], 73),
        (6461, [yes, yes], 440), (6567, [yes, yes], 877),
    ]:
        traffic(line, [len(prefix), len(prefix)+1], f"fee{line}_{amount}", [
            (delta != 0 and not exception, prefix + [amount + delta, amount, exception])
            for delta in (-1, 0, 1) for exception in (no, yes)])
    traffic(6463, [2, 4], "prorate", [(charged != 3 + int(part), [yes, yes, 3, part, charged, no])
                                      for part in (no, yes) for charged in (2, 3, 4, 5)])
    traffic(6467, [3], "reserve", [(p in (0, 2) and fee >= 83, [yes, yes, yes, p, yes, fee])
                                    for p in range(5) for fee in (82, 83)])
    traffic(721, [1], "lanes", [(n in (3, 5) and not turn, [yes, n, yes, no, turn, no, no])
                                for n in (3, 4, 5) for turn in (no, yes)])
    traffic(7460, [1, 2], "plate", [(h != 250 or w != 370, [yes, h, w, yes, yes, yes, no])
                                    for h in (249, 250, 251) for w in (369, 370, 371)])
    # Stay away from the separate one-day discrepancy in the two date encodings.
    fines = schedule_fines()
    for prior, key, index in [(False, "R3079192L360", 3), (True, "R3079192L369", 4)]:
        prefix = [yes, yes] if prior else [yes]
        check(key, [index], "prior" if prior else "phaseIn", [
            ((ymd == 20260901 or (ymd == 20260501 and amount <= 500)) != prior,
             prefix + [no, no, amount, ymd])
            for ymd in (20260101, 20260501, 20260901) for amount in fines])
    check("R3099039L890", [1], "conditional", [
        (m < 12 or m > 36, [yes, m]) for m in range(11, 38)])
    traffic(3198, [1], "winter", [(m in (12, 1, 2, 3) and not cert, [yes, m, cert])
                                  for m in range(1, 13) for cert in (no, yes)])
    traffic(5429, [1], "competition", [
        ((n < 14 or n > 45) and not exception, [yes, n, exception])
        for n in range(13, 47) for exception in ((no, yes) if n in (13, 46) else (no,))])
    return proofs
