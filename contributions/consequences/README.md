# Consequences and priorities

## Full corpus at [f61e54fe](https://github.com/matanpaul/lean-israel-law/tree/f61e54fe4d8f6e915fa83bb1ba6ab3a7ca9ac982/contributions/drafts)

The [interactive report](https://matanpaul.github.io/lean-israel-law/consequences.html) covers 7,615 drafts from 99 source revisions.
Lean checked 55,675 examples, every draft's necessary condition, and positive and negative inputs for each of the 7,846 modeled consequences.
Z3 tested 5,001 inequality edits. Existing examples caught 4,943 and 58 were equivalent. No query was unresolved.
In two drafts a declared input cannot affect the outcome. See Inactive.lean for the actual propositions.

| Scope | Opposing pairs | Cannot trigger together | Blocked by priority | Separate decisions | Still open |
| --- | ---: | ---: | ---: | ---: | ---: |
| Earlier review | 89 | 44 | 43 | 2 | 0 |
| Additional comparisons | 78 | 51 | 27 | 0 | 0 |
| Total | 167 | 95 | 70 | 2 | 0 |

**Coverage matters.** Only 248 drafts are linked to an opposing consequence on one of 131 explicitly modeled issues.
Zero open conflicts is a result about those encodings. Untested legal interactions, incorrect classifications and missing facts remain possible.
These checks do not decide the correct reading of a provision or certify any draft.

[batch.json](batch.json) identifies the 1,628 additions and four revisions between the listed commits, plus 100 subsequently repaired drafts.
Of the 1,628 additions, 36 appear in 35 opposing pairs. Twenty require a priority and 15 exclude overlap by their conditions.
Five pairs involve a repaired draft. The full expansion closes a larger gap of 5,467 draft mappings since the last report.

[expansion.tsv](expansion.tsv) gives each additional draft a provisional local consequence.
Run `python3 tools/expansion_catalog.py --explain KEY` for its classification.
The script uses English and Hebrew cues and 443 keyed corrections. For 2,918 entries, `holds` affirms the stated proposition as written,
including any negation or finding of a violation. A unique local issue cannot create a conflict by itself.
The short identifier is a mnemonic. The full effect and limits control its meaning.

[joins.tsv](joins.tsv) adds 78 pairs of scoped conclusions, with [shared facts](joins-bindings.json) and [proposed exceptions](joins-links.json).
They include 12 pairs across different sources. No global ordering is inferred for other rules.
In 51 cases the explicit exclusion is already reflected in the conditions and never needs to defeat another active trigger.
The remaining 27 have both an override witness and a control where the general trigger survives. For example, compare
[voluntary departure](https://matanpaul.github.io/lean-israel-law/consequences.html?pair=R3103918L1363-R3103918L1427)
with [guided tours](https://matanpaul.github.io/lean-israel-law/consequences.html?pair=R3084941L789-R3084941L809).

## Historical inputs

The earlier research snapshot covers 2,148 contribution drafts from [4fd681fe](https://github.com/matanpaul/lean-israel-law/tree/4fd681fe9129f130003c508e6f3f1fe84b4cdbcc/contributions/drafts).
The drafts are sufficient conditions. The catalogue proposes consequences and priority readings for review.
No draft, approval or source text is changed by the audit. These results cannot establish a contradiction in Israeli law.

The semantic review revised 44 predicates and added 95 examples. All 89 pair classifications were reproduced using the updated predicates. The earlier 1,958-draft digest is checked by restoring historical records from contributions/translation/baseline.json. The current snapshot digest is checked separately. The scenario controls assume ordinary in-scope payment services and insurance unless an exclusion is being tested.

## Earlier 2,148-draft review

Z3 tested positive and negative inputs for every consequence and examined 89 opposing pairs.
Lean checked both inputs for each mapping, the decision table, every supplied witness and every impossibility claim.
Of 2,056 distinct issues, 103 occur in multiple drafts and 53 carry opposing outcomes.
Only 136 drafts participate in those opposing pairs. Five pairs cross source revisions.
The remaining mappings carry no implicit priority. In particular, differently named issues may still interact.
The screen does not model general chains of events or infer new input facts from unrelated outcomes.

| Outcome | Original | First review | Within the new conditions |
| --- | ---: | ---: | ---: |
| No joint trigger under the stated assumptions | 41 | 44 | 44 |
| Joint trigger prevented by priority | 33 | 41 | 43 |
| Distinct decisions after narrowing a consequence | 0 | 2 | 2 |
| Both opposing consequences survive | 15 | 2 | 0 |
| Comparisons | 89 | 89 | 89 |

### Two conditional priorities

[scope.json](scope.json) gives the authorities, history, scope flags and control inputs for the two follow-up decisions.
Each applies only when every listed assumption holds. The published count uses this restricted domain.
Omitting either priority restores the corresponding first-review witness. A missing assumption calls for a new review.

* **Apartment repair, pair 14.** [CA 4720/10](https://psikan.com/rulings/%D7%A2%D7%90-4720-10)
  applied Sale Law §12 to apartment purchasers who knew of the defects. The model extends that reasoning
  to timely notice of the same ordinary defect in a completed unit under the current notice provision.
  The seller must establish actual knowledge at signing. A visit, plan or possibility of discovery is insufficient.
  There is no promise or expected correction before delivery. The notice predicate stays true in both examples.
  Removing actual knowledge restores the modeled reliance inference. See `noticeAndKnowledge`.
* **Municipal amendment fee, pair 76.** [Gazette 6525, pp. 134–135](https://olaw.org.il/takanot/takanot-6525.pdf#page=4)
  places the charge and own-use exemption in the same schedule. We infer a payment exemption only
  for the same covered permit fee and qualifying changed work. Neither judgment in the review settles
  that classification. `grossAndPayable` preserves the greater of the minimum and additional-work
  rates and sets the payable amount for this item to zero on exemption. The non-own-use control excludes
  other exemptions. No rehearing or an unconfirmed scope yields no determination.

`FirstReview.effective14` and `FirstReview.effective76` replay the previous conflicts.
The ordinary graph is evaluated with the new conditions satisfied. For the two new edges,
`scope14` and `scope76` also quantify over all scope flag values. If both original triggers fire,
the two modeled conclusions survive together exactly when at least one condition is missing.
That counterfactual tests sensitivity to the interpretation, without deciding any out-of-scope case.

An independent regression enumerates all 724 Boolean trigger combinations on the 131 opposed issues, including the previous 412 combinations on 53 issues.
It derives possible survivor sets from the authored priority directions and checks the production Z3
evaluator against them, including four tests that omit or reverse the new priorities. Some trigger
combinations are unreachable once factual constraints apply. Run it after regenerating the report with
`python3 -m unittest discover -s tools -p test_priority_vectors.py` in the solver environment.

### Review of the 15 original witnesses

[review.json](review.json) records the statutory reading, judgment and its limits, links to the sources,
and the executable change for every original open pair. The [report](https://matanpaul.github.io/lean-israel-law/consequences.html)
links each draft to the exact lines of the pinned Hebrew text. Enactments may predate amendments.
The review distinguishes a court’s reasoning from an analogous case or a procedural ruling.
The judgments were read from the linked copies. A search that finds no direct judgment cannot exclude one.

| Pairs | Interpretation used in the second run |
| --- | --- |
| 4–7 | Each applicable tariff, agreement, performance or supervision restriction independently defeats the limited basis for a bank fee. An operative order is an input. The July 2027 limit is not applied retroactively. |
| 13 | Actual knowledge of the same defect at signing defeats reliance under Sale Law §16 in the default scope of §12. See the reasoning in CA 8068/11. |
| 14 | **Open in the first review**. Timely apartment notice may establish only the notice condition. We retain the broader right pending resolution of its relationship to prior knowledge. |
| 21 | Dispatch counts as timely for the delay protection only while the offer is live. We assume the lapse precedes dispatch, with no same-day ordering inference. |
| 45 | The valid workplace designation bars employment even under the vacation exception to the age rule. |
| 61 | Independently proved claim fraud defeats the payment inference. We assume one culpable claiming beneficiary and false statements to the insurer. No rights of other claimants are modeled. |
| 69–70 | For one purely clerical error, the intended deal would still have been made. Separate inducement or fraud requires a separate case. |
| 76 | **Open in the first review**. It is unclear whether setting the amendment fee imposes liability and whether the municipal own-work exemption covers this charge. |
| 77 | The interested member must abstain on this question, including when chairing a tie. Recusal leaves the general tie-breaking power intact. |
| 81–82 | A voucher satisfies a payment-channel requirement. Receipt restrictions and their timing are separate decisions. |

The original catalogue includes 190 additions with 214 consequences from three source revisions.
Before applying the review, the generator checks both the old input digest and all 83 verdicts from the
[earlier snapshot](https://github.com/matanpaul/lean-israel-law/tree/b0a47bc34a35c7252bf765b31da3735654d214c5/contributions/consequences).
It matches reviews by rule keys and rejects changes outside the 15 reviewed pairs. Pair numbers refer to this release.

The supplementary Scenarios.lean file contains six additional general theorems.

| Theorem | Result under the stated assumptions |
| --- | --- |
| voteOverlap | For a member-chair on the same question, both rules trigger exactly on a tie with a covered interest. |
| feeOverlap | For a local authority amending attached plans, both triggers require a rehearing and own-use work. |
| panicThreshold | The general threshold and Fifth Schedule assembly threshold differ only at 100 when given equal headcounts. The [schedule heading](https://github.com/matanpaul/lean-israel-law/blob/4fd681fe9129f130003c508e6f3f1fe84b4cdbcc/contributions/sources/3098661.txt#L8043-L8044) points to [regulation 17א marked repealed](https://github.com/matanpaul/lean-israel-law/blob/4fd681fe9129f130003c508e6f3f1fe84b4cdbcc/contributions/sources/3098661.txt#L154). These are separate hypothetical settings. |
| paymentBoundary | With no stay or deadline change and a served demand, the linked late-charge test first fires on day 31. |
| drainageExclusion | Treating the same grate replacement consistently prevents the other fixture route from firing. |
| specialToiletGuards | Linking the senior club and hospital exceptions to the ordinary accessibility inputs switches off both ordinary routes when either special trigger holds. |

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

Each *-links.json records a proposed winner, loser, basis and source rationale. The 72 initial express edges encode our reading of
specific exceptions, limitations and exclusions, including guards already in the drafts. The first run leaves 17 candidates inactive. The second activates seven statutory inferences and one judicial interpretation. The last adds one of each, leaving seven candidates inactive. The expansion adds 78 express edges, for 150 total.
An active edge defeats a weaker conclusion only when the stronger one is triggered and survives its own stronger competitors.
The graph must be acyclic within each issue. No default based on recency, specificity or draft order is applied.

The original TSVs, links and bindings are preserved. The review is applied after replaying them in the
Original namespace. The FirstReview namespace preserves the intermediate run. Pair IDs 0–88 retain the historical numbering. The expansion appends IDs 89–166.
The report gives the revised links and bindings. Reviewed pairs include their original witness and review.
For a projected rule, the revised atom replaces the broad decision for both comparisons involving that rule.
The original two-label core then describes only the broad reading.

In audit.json, each pair has an id N. The theorem rawN in Consequences.lean checks the input witness or proves
non-overlap for all inputs under the shared constraints. If both triggers can fire, effectiveN repeats the test
after priorities. For each priority introduced by a review or needed in the expansion, overrideN checks that the stronger rule can survive while the
other triggers and controlN checks that the weaker rule can survive without its competitor.
For separate decisions, jointN checks two accepted values with both triggers true and effectiveN proves
the distinct issues cannot conflict. Original.effectiveN checks the earlier open witness.
Witnesses include all rules on the issue, including any other competitors. Natural numbers are model units.
The generic theorem noJointDecision rules out a shared decision for incompatible modes. Lean verifies the formal claims.
The names, interpretations, completeness of the mapping and validity of the shared assumptions still require human review.

## Replay

Extract the evidence ZIP and run these commands in its root with the pinned Lean toolchain.

```sh
lean -DwarningAsError=true Consequences.lean
lean -DwarningAsError=true Scenarios.lean
lean -DwarningAsError=true Pairs.lean
for proof in Rules*.lean Discovery.lean Inactive.lean Requirements.lean Interactions.lean
do
  lean -DwarningAsError=true "$proof" || exit 1
done
```

The separate Scenarios and Pairs files are supplemental checks. The former covers 27 cases and controls with 142 individual draft outcomes.
The structural screen partitions all 28,990,305 unordered pairs. The 27,780,473 with disjoint typed input names are independent under this hypothesis.
Of 1,209,832 pairs sharing typed input names, pairs.csv records four direct Z3 queries for each of 25,884 pairs.
Pairs.lean checks every positive intersection and proves every excluded outcome.
For the other 1,183,948 pairs, the only shared input is the Boolean otherArrangement. In factors.json each draft has a positive and a negative
witness with that input false, checked in Pairs.lean. Take any two distinct keys there whose typed signatures intersect only at that flag.
Combining their witnesses realizes all four outcomes because all remaining inputs are independent. Pairs with any further shared input use direct queries.
A matching input name is a hypothesis. The structural screen alone contributes no legal priority.

Rules01.lean through Rules20.lean contain all compiled rules, examples and necessary-condition proofs.
The discovery.json file records the comparison edits and their outcomes. The separately published translation review retains its 2,148-draft baseline.

To rerun the search from this repository at the publication revision, install the pinned toolchain and use Python 3.11 or later.

```sh
python3 -m venv build/discovery-env
. build/discovery-env/bin/activate
python3 -m pip install -r tools/requirements-discovery.txt
python3 tools/package_consequences.py
python3 tools/make-site.py --ui-only
```

The audit checks expanded.sha256 against the sorted-key JSON serialization of the draft map using UTF-8 and ensure_ascii=False.
The historical input subset is checked against snapshot.sha256 separately.
For a new snapshot, first review the changed drafts and all related entries, update the source revision, digest and batch membership,
then repeat the checks and update the report. Solver witness choices can vary.
See [NOTICE.md](../../NOTICE.md) for the Hebrew Wikisource credits and CC BY-SA 4.0 terms.
