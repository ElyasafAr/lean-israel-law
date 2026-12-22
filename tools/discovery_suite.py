"""Find a minimum number of additional inputs separating selected variants per draft."""
import z3

from discovery_solver import translate


def minimize(draft, changes, timeout_ms):
    """Replace separate witnesses only when fewer symbolic inputs suffice.

    Each column is a flipped predicate. Every column must disagree with the
    original on at least one row. Trying row counts in increasing order proves
    minimality over the full Bool/Nat domain, without enumerating that domain.
    """
    if len(changes) < 2:
        return "minimum"
    facts = draft["facts"]
    rows, original, differences = [], [], []
    for i in range(len(changes) - 1):
        row = {name: (z3.Bool if kind == "Bool" else z3.Int)(f"r{i}_{j}")
               for j, (name, kind) in enumerate(facts.items())}
        rows.append(row)
        original.append(translate(draft["when"], facts, row))
        differences.append([original[-1] != translate(m["variant"], facts, row) for m in changes])
        opt = z3.Optimize()
        opt.set(timeout=timeout_ms)
        symbols = [x for r in rows for x in r.values()]
        opt.add(*(x >= 0 for x in symbols if z3.is_int(x)))
        opt.add(*(z3.Or(*column) for column in zip(*differences)))
        # Prefer small inputs, then break ties in declaration order.
        sizes = [z3.If(x, 1, 0) if z3.is_bool(x) else x for x in symbols]
        # Prefer calendar-consistent flags when coalescing commencement cases.
        # Soft constraints never change which row counts are feasible.
        for r in rows:
            if facts.get("year") == "Nat":
                y = r["year"]
                leap = z3.And(y % 4 == 0, z3.Or(y % 100 != 0, y % 400 == 0))
                for flag in ("leapYear", "gregorianLeapYear"):
                    if facts.get(flag) == "Bool":
                        opt.add_soft(r[flag] == leap)
        opt.minimize(z3.Sum(sizes))
        for size in sizes:
            opt.minimize(size)
        status = opt.check()
        if status == z3.unknown:
            return "unknown"
        if status == z3.sat:
            model = opt.model()
            for j, change in enumerate(changes):
                k = next(n for n, diff in enumerate(differences) if z3.is_true(model.eval(diff[j])))
                change["input"] = {name: z3.is_true(model.eval(x)) if z3.is_bool(x)
                                   else model.eval(x).as_long() for name, x in rows[k].items()}
                change["original"] = z3.is_true(model.eval(original[k]))
            break
    return "minimum"
