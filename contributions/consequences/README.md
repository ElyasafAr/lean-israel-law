# Consequences and priorities

This research snapshot covers 1,958 contribution drafts from [962e6978](https://github.com/matanpaul/lean-israel-law/tree/962e6978d752b50ab8edcab146291322d514bf9f/contributions/drafts).
The drafts are sufficient conditions. The catalogue proposes consequences and priority readings for review.
No draft, approval or source text is changed by the audit. These results cannot establish a contradiction in Israeli law.

## Read the results

Z3 tested positive and negative inputs for every consequence and examined 83 opposing pairs.
Lean checked both inputs for each mapping, the decision table, every supplied witness and every impossibility claim.
Of 1,873 distinct issues, 92 occur in multiple drafts and 49 carry opposing outcomes.
Only 127 drafts participate in those opposing pairs, five pairs cross source revisions.
The remaining mappings carry no implicit priority. In particular, differently named issues may still interact.
The screen does not model general chains of events or infer new input facts from unrelated outcomes.

| Step | Pairs |
| --- | ---: |
| Opposing outcomes on one issue | 83 |
| No joint trigger under the stated assumptions | 38 |
| Joint trigger before priority | 45 |
| Joint trigger prevented by priority | 32 |
| Both consequences survive | 13 |

### What to review first

The 13 surviving pairs cover seven issues. Each is a model conflict with a concrete example.
They may point to an overly broad consequence or an unstated scope condition.

| Issue | Pairs | Question for review |
| --- | ---: | --- |
| Bank fee for changing housing loan dates | 4 | Does satisfying a special fee cap leave the tariff, individual agreement, service and supervisory limits intact? |
| Reliance on a defect | 2 | What happens when the buyer already knew and the seller failed to disclose, or when the apartment notice rule applies? |
| Acceptance after lapse | 1 | Does timely dispatch imply the original offer was still alive? |
| Vacation work | 1 | Should compliance with light-work conditions include the separate workplace designation? |
| Life insurance | 1 | Does removing the suicide exclusion address a separate fraudulent claim? |
| Rescission | 2 | Is the clerical error the only alleged ground, or is there a separate mistake or misrepresentation? |
| Apartment payment | 2 | Does use of a voucher settle security and construction-stage requirements, and at what time? |

## Semantics

Each TSV row names a draft, a mode and an issue. Read the issue as one decision for a particular actor or subject, object and event.
The original Boolean predicate activates the row. A false predicate is silent.
A rule with several rows contributes each stated conclusion independently.

| Domain | Modes and accepted decisions |
| --- | --- |
| Action | duty {2}, forbid {0}, permit {1,2}, exempt {0,1}. Values mean prohibited (0), discretionary (1), required (2). |
| Entitlement | right {1}, deny {0} |
| Proposition | holds {1}, excludes {0} |

Only modes in the same domain may share an issue. Two active rows conflict exactly when no decision satisfies both.
Within each domain these sets are intervals, so an empty intersection has a disjoint pair.
The two labels in each Z3 unsatisfiable core concern the decision alone. Firing both triggers requires a separate satisfiability check.

Each *-bindings.json specifies the shared case and typed constraints. Each draft has independent inputs unless linked explicitly.
The constraints are assumptions, including any translation of a statutory reference into another rule's exception flag.
Some scope restrictions are stated in prose because the underlying drafts provide no corresponding input.
Each trigger in an opposing group must still be reachable individually. This avoids exclusions caused by a dead rule.

Each *-links.json records a proposed winner, loser, basis and source rationale. The 68 express edges encode our reading of
specific exceptions, limitations and exclusions, including guards already in the drafts. The 15 candidate edges have no force.
An express edge defeats a weaker conclusion only when the stronger one is triggered and survives its own stronger competitors.
The graph must be acyclic within each issue. No default based on recency, specificity or draft order is applied.

In audit.json, each pair has an id N. The theorem rawN in Consequences.lean checks the input witness or proves
non-overlap for all inputs under the shared constraints. If both triggers can fire, effectiveN repeats the test
after priorities. Witnesses include all rules on the issue, including any other competitors. Natural numbers are model units.
The generic theorem noJointDecision rules out a shared decision for incompatible modes. Lean verifies the formal claims.
The names, interpretations, completeness of the mapping and validity of the shared assumptions still require human review.

## Replay

Extract the evidence ZIP and run these commands in its root with the pinned Lean toolchain.

```sh
lean -DwarningAsError=true Consequences.lean
lean -DwarningAsError=true Scenarios.lean
lean -DwarningAsError=true Pairs.lean
```

The separate Scenarios and Pairs files are supplemental checks. The former covers 20 cases and controls.
The latter screens 4,203 pairs sharing a field name and type, replaying positive intersections and proving excluded outcomes.
Sharing a name is only a hypothesis. These counts do not contribute to the 83 opposing pairs.

To rerun the search from this repository at the publication revision, install the pinned toolchain and use Python 3.11 or later.

```sh
python3 -m venv build/discovery-env
. build/discovery-env/bin/activate
python3 -m pip install -r tools/requirements-discovery.txt
python3 tools/package_consequences.py
python3 tools/make-site.py --ui-only
```

The audit checks snapshot.sha256 against the sorted-key JSON serialization of the draft map using UTF-8 and ensure_ascii=False.
For a new snapshot, first review the changed drafts and all related entries, update the source revision and digest,
then repeat the checks and update the report. Solver witness choices can vary.
See [NOTICE.md](../../NOTICE.md) for the Hebrew Wikisource credits and CC BY-SA 4.0 terms.
