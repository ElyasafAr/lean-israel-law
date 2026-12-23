# Consequences and priorities

This research snapshot covers 2,148 contribution drafts from [c2280811](https://github.com/matanpaul/lean-israel-law/tree/c2280811bf07bb966929b778f4c81ce653c7d62a/contributions/drafts).
The drafts are sufficient conditions. The catalogue proposes consequences and priority readings for review.
No draft, approval or source text is changed by the audit. These results cannot establish a contradiction in Israeli law.

## Read the results

Z3 tested positive and negative inputs for every consequence and examined 89 opposing pairs.
Lean checked both inputs for each mapping, the decision table, every supplied witness and every impossibility claim.
Of 2,056 distinct issues, 103 occur in multiple drafts and 53 carry opposing outcomes.
Only 136 drafts participate in those opposing pairs. Five pairs cross source revisions.
The remaining mappings carry no implicit priority. In particular, differently named issues may still interact.
The screen does not model general chains of events or infer new input facts from unrelated outcomes.

| Step | Pairs |
| --- | ---: |
| Opposing outcomes on one issue | 89 |
| No joint trigger under the stated assumptions | 41 |
| Joint trigger before priority | 48 |
| Joint trigger prevented by priority | 33 |
| Both consequences survive | 15 |

### What changed

The 190 additions cover three source revisions and add 214 proposed consequences.
The [previous report](https://github.com/matanpaul/lean-israel-law/tree/b0a47bc34a35c7252bf765b31da3735654d214c5/contributions/consequences)
has the same 83 verdicts when rerun here. The generator checks both the old input digest and a digest
of the sorted issue, draft keys, modes and verdict for every earlier comparison. Pair numbers may change.

Six opposing pairs are new. Three residential exceptions switch off the general door reference
for the selected requirement. Another comparison applies an express exception to the stair reentry duty
under §3.2.1.14 for one dwelling per floor. The two new open pairs are listed first below.
Their suggested priorities remain inactive. Both results depend on how a positive trigger is interpreted.

The supplementary Scenarios.lean file contains six additional general theorems.

| Theorem | Result under the stated assumptions |
| --- | --- |
| voteOverlap | For a member-chair on the same question, both rules trigger exactly on a tie with a covered interest. |
| feeOverlap | For a local authority amending attached plans, both triggers require a rehearing and own-use work. |
| panicThreshold | The general threshold and Fifth Schedule assembly threshold differ only at 100 when given equal headcounts. The [schedule heading](https://github.com/matanpaul/lean-israel-law/blob/c2280811bf07bb966929b778f4c81ce653c7d62a/contributions/sources/3098661.txt#L8043-L8044) points to [regulation 17א marked repealed](https://github.com/matanpaul/lean-israel-law/blob/c2280811bf07bb966929b778f4c81ce653c7d62a/contributions/sources/3098661.txt#L154). These are separate hypothetical settings. |
| paymentBoundary | With no stay or deadline change and a served demand, the linked late-charge test first fires on day 31. |
| drainageExclusion | Treating the same grate replacement consistently prevents the other fixture route from firing. |
| specialToiletGuards | Linking the senior club and hospital exceptions to the ordinary accessibility inputs switches off both ordinary routes when either special trigger holds. |

### What to review first

The 15 surviving pairs cover nine issues. Each is a model conflict with a concrete example.
They may point to an overly broad consequence or an unstated scope condition.

| Issue | Pairs | Question for review |
| --- | ---: | --- |
| Chair’s extra vote | 1 | Does a tie confer permission to cast an extra vote if the chair has a covered interest in the question? |
| Amendment charge | 1 | Does the amount rule create a payment duty for the same fee covered by the local authority’s own-work exemption? |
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

Each *-links.json records a proposed winner, loser, basis and source rationale. The 72 express edges encode our reading of
specific exceptions, limitations and exclusions, including guards already in the drafts. The 17 candidate edges have no force.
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

The separate Scenarios and Pairs files are supplemental checks. The former covers 27 cases and controls with 142 individual draft outcomes.
The latter screens 4,268 pairs sharing a field name and type, replaying positive intersections and proving excluded outcomes.
Sharing a name is only a hypothesis. These counts do not contribute to the 89 opposing pairs.

To rerun the search from this repository at the publication revision, install the pinned toolchain and use Python 3.11 or later.

```sh
python3 -m venv build/discovery-env
. build/discovery-env/bin/activate
python3 -m pip install -r tools/requirements-discovery.txt
python3 tools/package_consequences.py
python3 tools/make-site.py --ui-only
```

The audit checks snapshot.sha256 against the sorted-key JSON serialization of the draft map using UTF-8 and ensure_ascii=False.
For a new snapshot, first review the changed drafts and all related entries, update the source revision, digest and previous.json comparison baseline,
then repeat the checks and update the report. Solver witness choices can vary.
See [NOTICE.md](../../NOTICE.md) for the Hebrew Wikisource credits and CC BY-SA 4.0 terms.
