# Cross-rule interaction audit

Run from the repository root with the optional solver from
[the discovery setup](../contributions/DISCOVERY.md) and the pinned Lean version.

```sh
build/discovery-env/bin/python tools/interaction_screen.py
build/discovery-env/bin/python tools/interaction_cases.py
```

Both commands write to `build/collision`. They leave draft predicates and
examples unchanged. The second command can be run on its own.

## Structural pass

The first command validates the contribution drafts and checks both support
outcomes of every predicate with Z3. It indexes typed names to find every pair
with at least one possible common input. Other pairs have independent symbols
under this convention, so satisfiability factors into the individual tests.
A variable name can have different meanings in two laws. Different names
can denote the same fact. This convention is a screen for follow-up.

Each row of `pairs.csv` has four queries in order. Can both rules support
their effects, only the left, only the right, or neither? The positive model
is one input per rule with equal values at the shared positions.
`screen.json` counts patterns and `restrictions.json` lists pairs with at
least one impossible combination. The zero-based CSV data row number
identifies the theorem suffix in `Pairs.lean`. Lean checks both outcomes
for each positive model and universally excludes every combination reported
unsatisfiable. The Python generator checks equality at shared positions for
positive models. Other satisfiable combinations are Z3 checks only.

An impossible conjunction of triggers means mutual exclusion under that
mapping. It is not a contradiction. For example, two fee schedule items
can require different values of the same input called listedNis.

## Reviewed situations

The second command uses [explicit cases](fixtures/interaction_cases.json).
These were selected by reading the effect, limits and pinned source, including
cases without any same-name inputs. Each case and control has complete facts
for each applicable predicate. Z3 checks those values together, and
`Scenarios.lean` replays each conjunction on the original compiled definitions.
The cases are human-readable hypotheses. Their prose and the identity of the
parties are not established by either solver.

[Symbolic queries](interaction_queries.py) additionally vary the common facts
on selected issues. [Lean theorems](InteractionAudit.lean) check the key
relationships using name-bound arguments. See `cases.json` for query results.
The cases use one-based numbering for **rulesN** and **controlN** in the
standalone Lean file. Recheck it with the same toolchain using
`lean -DwarningAsError=true build/collision/Scenarios.lean`.

The sale query tests a specific composition policy. Treating §12 and §16
as unconditional decisions on the same Boolean question is inconsistent in
the example. The two predicates themselves are jointly satisfiable. The
rule language represents each effect as prose. It has no general definition
of legal priority, obligation, permission or identity of transactions.
A false output leaves other grounds open. These results concern the recorded
models and cannot settle which interpretation of a statute is correct.
