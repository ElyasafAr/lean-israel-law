# Consequences and priorities

## Full corpus at [65266021](https://github.com/matanpaul/lean-israel-law/tree/6526602137c7c11fd113586c817cd41b3e08dfff/contributions/drafts)

The [interactive report](https://matanpaul.github.io/lean-israel-law/consequences.html) covers 10,639 drafts from 142 source revisions.
Lean checked 73,860 examples, the necessary condition of every draft and both trigger outcomes for 13,178 modeled consequences.
Z3 tested 6,038 inequality edits. Existing examples caught 5,966 and 72 were equivalent. No query was unresolved.
Two drafts contain an input that cannot affect the result. See Inactive.lean for the propositions.

| Scope | Opposing pairs | Cannot trigger together | Blocked by priority | Separate decisions | Still open |
| --- | ---: | ---: | ---: | ---: | ---: |
| Earlier review | 89 | 44 | 43 | 2 | 0 |
| First expansion | 78 | 51 | 27 | 0 | 0 |
| Wider screen | 439 | 368 | 71 | 0 | 0 |
| Previously unmatched drafts | 263 | 208 | 55 | 0 | 0 |
| Changed drafts | 287 | 63 | 224 | 0 | 0 |
| Candidate review | 23 | 17 | 6 | 0 | 0 |
| Second search for unmatched drafts | 141 | 70 | 71 | 0 | 0 |
| Joint trigger review | 1 | 0 | 1 | 0 | 0 |
| Total | 1,321 | 821 | 498 | 2 | 0 |

## [Court records and dated enforcement decisions](https://matanpaul.github.io/lean-israel-law/consequences.html#audit-followups)

Two general questions remain open. The record object in gap-review.json and
the standalone record-review.json link each finding to its source notes,
event dates and the 16 new theorems in RecordReview.lean. Current decisions
are layered over the previous reviews. Earlier witnesses remain reproducible.

* Under the specific second adjustment for existing public buildings, a
  lift and a vertical platform can share first priority at 250 cm. The
  model assumes a valid exemption from the first adjustment. This table
  does not decide the rule for new buildings. Separate checks address
  municipal exemptions, platform dimensions and a stage-route requirement.
  The Ness Ziona order and the Tel Aviv audit supply no 250 cm measurement.
* In rail appeal 36, the recorded 46-day interval between objection and
  refusal covers days 31–45 under the stated service and timeliness
  assumptions. The statutory finality test limits what can be inferred
  from the committee's language about collection. Appeal 7196 tests a
  payment period beginning at publication. Neither proves a prosecution.
* The timelines distinguish source dates from hypothetical inputs. Two
  CityPass extracts differ by one day on a civil hearing. Both dates
  are tested as bounds. The Beit Reuven audit states an issue date and
  deadline without establishing service or notice to the planning committee.

The three record-*.json inputs retain individual limitations and procedural
posture. A model can test the consequences of an interpretation without
establishing its applicability to a party. Public records searched are
incomplete, and some holdings are available only through published extracts.

## [Permits, enforcement and the two remaining gaps](https://matanpaul.github.io/lean-israel-law/consequences.html#audit-followups)

Both general questions remain open. Read the practice object in
gap-review.json or the standalone practice-review.json for the latest
reasons, sources and theorem names. PracticeReview.lean contains 15 new
checks. The earlier reviews remain available separately, and this layer
leaves the 10,639 original predicates unchanged.

* **Exactly 250 cm.** An enforcement band covers this height, but a
  breach must be established independently. Under the stated statutory
  conditions the warning under §26יח(a)(2) displaces an ordinary initial
  monetary-sanction notice. Item 8.237(4) permits a platform for a qualifying
  certified addition. The controls also test completion approval, limited
  exemptions for shops and separately served levels, and an independent
  same-level lift exit requirement for a covered hall. They establish no
  general authority to use a platform in place of a lift.
* **Local rail days 31–45.** The committee record explains the time allowed
  for an objection filed on day 30 to arrive. The checks distinguish filing,
  receipt, the decision period, collection letters, submission for execution
  and a later appeal order. No general rule equating mailing and filing is
  assumed. Payment on day 31 followed by indictment on day 32 separates two
  possible readings of late payment. Actual charging authority remains open.

Practice evidence includes forms, agency procedures and decisions in other
procedural settings. A vacated certification order is identified alongside
its appellate disposition. The formal tests do not infer a binding practice
from those examples. Source notes in practice-rail.json, practice-lift.json
and practice-boundaries.json identify the authority for each comparison.

## [Second review of the three open numerical questions](https://matanpaul.github.io/lean-israel-law/consequences.html#audit-followups)

One question is resolved for competent, single-relief 2026 filings. Two remain
open. The original rows and decisions in gap-review.json preserve the first
pass. Its followup object and deep-review.json record the latest decisions,
reasons, limits, source links and references to 15 theorems in DeepReview.lean.
The current totals are 69 boundaries, 68 scope or input issues, six model
refinements, one resolution within scope and two open questions. The original
triggers stay available to reproduce the Z3 examples.

* **Rental tribunal.** In the modeled 2026 applications, subject-matter
  jurisdiction excludes the standalone proceedings in regulation 3(5).
  The paragraph 4 comparison is also outside the tribunal. Removing only
  the explicit paragraph 5 exclusion leaves item 5 unchanged for every
  amount in the modeled classes. The paragraph 9 protected-rent example
  remains reachable. This result assumes the correct forum and addresses
  neither a mistaken filing nor several claims joined in one case.
* **Local rail.** With service and liability together, no payment, objection,
  extension or special reasons and no premature submission for execution,
  the specific bar under §36(b) is inactive on days 31–45. The proof
  distinguishes the earliest execution date from actual submission. The
  general charging decision still requires a separate assessment.
* **Lift at 250 cm.** The accessible-route duty survives. Above 150 cm,
  with the stated exceptions and alternatives excluded, the two hypothetical
  readings tested disagree only at exactly 250 cm with a platform but no
  lift. The separate school rule gives a necessary condition. It does not
  decide the general substitution question. Where item 8.131(b) incorporates
  SI 1918 part 3.1 (2023) §2.10, an escalator or moving walkway carrying
  people between those levels inside the building independently requires
  a lift serving them. A vertical platform alone cannot meet that condition.

The follow-up uses sources listed in deep-lift.json, deep-rail.json and
deep-fee.json. Contextual judgments and committee statements are identified
as such. The theorem assumptions include legal classifications supplied by
the reviewers. Formal verification cannot establish those interpretations.

## [Review of 146 numerical gaps](https://matanpaul.github.io/lean-israel-law/consequences.html#audit-gap-review)

The 110 single-unit witnesses come first, followed by 36 wider examples
across a combined 123 drafts. The input models in gap-baseline.json are from
3a651bc2. A fresh solver can pick other examples. The package checks that
the same rule and field pairs still occur, replays the original examples,
then searches for the nearest active value in each direction. With all
other fields fixed, GapReview.lean proves both endpoints active and every
interior natural number inactive. This local interval need not be unique.

The four initial gap review files record reasons and authorities for 69 boundaries,
68 scope or input issues, six model refinements and three open questions.
See gap-review.json for inputs, intervals, decisions and theorem names.
66 additional theorems cover 77 reviews, sometimes under extra assumptions.
They preserve the original triggers. In particular the first-period rent
discount of 20% is checked separately from power to vary the rate. Where
same-day events matter, explicit ordering facts are needed. An inconsistent
calendar or a category code between listed codes need not represent a legal
case. The illustrative day-32 railway example predates this review. A local
rail control uses day 46 and leaves days 31–45 undecided by the modeled bar.

These are interpretations of pinned drafts. Public judgments, amendments
and regulations are cited where relevant, sometimes only as background.
Search coverage is uneven. No claim of exhaustive precedent research or
current applicability is made. Lean verifies the formal propositions alone.

## [Four risk searches across all 10,639 drafts](https://matanpaul.github.io/lean-israel-law/consequences.html#audit-risks)

Each rule has four records in risks.json. Each positive numerical result includes
a Z3 witness and the corresponding Lean theorem. Negative search counts describe
these queries only. Lean does not validate the Hebrew interpretation, completeness
of the sources or current legal force. Thirteen examples include extra checks.

| Search | Scope | Result |
| --- | --- | --- |
| Protection gaps | 6,367 numeric fields, all other inputs fixed | 146 fields across 123 drafts have an interior false point with true points on either side. 110 admit adjacent witnesses. |
| Possible loopholes | Two positive parts with the same total and otherwise fixed facts | 3,941 total-only and 3,398 parts-only witnesses in 3,456 drafts. These include non-additive fields. |
| Feasibility | 13,178 projected consequences including 1,566 duties across 1,522 drafts | 484 of 11,779 original issues admit conflicting raw outcomes. Every one of 11,780 decisions after scope separation and priority admits a value under its bindings. |
| Circular dependencies | 9,664 directed references, 1,071 across texts | 175 groups of mutually reachable sections cover 655 drafts. The 1,232 modeled priority links are acyclic. |

The numeric searches cover 3,698 drafts. The other 6,941 have no numeric input.
The explorer identifies them as inapplicable. Adjacency is arithmetic and does not
ensure valid dates or physical quantities. We did not assume the law lets one
divide a filing, reset a balance or ignore an aggregation rule.

* RiskFacts.lean covers the complementary yes/no input search. Of 10,584 drafts
  with flags, 4,897 admit an exclusion by adding one fact while the stated necessary
  condition still holds. In 496 a second flag can restore the trigger. We prefer
  such paths when choosing a witness. Every draft is covered by at least one
  of the numeric and yes/no tests. The assignments need not describe one real
  history and the guard alone does not imply entitlement.
* RiskGaps.lean checks the low, middle and high values. At exactly 250 cm,
  item 8.60 omits the endpoint between two lift clauses in the pinned text.
  Item 3.1.2.7(3) and other accessibility requirements still need consideration.
  See [the schedule, page 312](https://www.gov.il/BlobFolder/legalinfo/construction_waste_planning_and_building_regulations/he/waste_planning_and_building_regulations_permit_request.pdf#page=312).
* RiskLoopholes.lean tests each partition. The [residential rental security cap](https://fs.knesset.gov.il/20/law/20_lsr_389390.pdf#page=7)
  concerns the sum. The licensing example counts covered outage minutes together.
  The sick-pay example carries the prior days forward. The information-request
  case depends on whether the filings are genuinely separate.
* RiskDuties.lean certifies 53 different mode combinations for arbitrary activation
  under the pairwise compatibility premise. The issue records link to those
  certificates. Consequences.lean checks the scoped pairs and Z3 asks whether
  every decision value can be vetoed at once under the actual shared conditions.
  The voucher review separates the payment channel from the sale obligation.
  Consistent decision values alone cannot prove physical performance. The two
  schedule checks add explicit timing assumptions to the youth break and payment
  refund drafts.
* RiskCycles.lean checks nonempty paths within each reported component and rank
  inequalities between components. For one path in each group, making every link
  a strict prerequisite is impossible. Removing the closing link makes that path
  schedulable. That counterfactual does not turn references into prerequisites.
  The graph excludes unresolved targets and self-references. Three examples test
  a grant election, different age groups and a remedy following a breach.

## [Review of all 671 overlaps](https://matanpaul.github.io/lean-israel-law/consequences.html?view=overlaps)

These are the 671 pairs from opponents.json with proposed input matches, potentially
opposed local modes and a joint trigger. They involve 917 drafts. Of the pairs, 209
are within one source and 462 cross sources. Each note in overlap-{a,b,c}.json uses
the original proof ID. We compared the draft effects and their scope using the pinned
texts. The explanations are provisional. Lean checks consequences of encoded assumptions,
and cannot establish that two provisions address the same legal question.

* 619 pairs address distinct questions. We did not infer a priority between them.
* 51 have complementary effects. Each has a named scenario under the relevant assumptions.
* One pair, #4746, qualifies the opening deadline in regulation 105(b) for an internet
  adjustment that is exempt under regulation 35ו(ז). We tested two turnover values under
  the pinned text. No conclusion is drawn about the current threshold, other adjustments
  or other exemptions. Compare [the regulations](https://www.gov.il/BlobFolder/guide/accommodating_service_providing_rules/he/sitedocs_service_acessibility_regulations.pdf#page=71)
  and [the Commission guidance](https://www.gov.il/he/pages/website_accessibility?chapterIndex=8).
  See raw1320, effective1320, override1320 and control1320 in Consequences.lean.

For each pair N, compare OpponentSearch.lean pairN_11 with OverlapReview.lean differentN
or forcedN. For 329 cases, both triggers still fire with at least one proposed equality
violated. The other 342 imply equality, which does not identify a common actor or event.
For each opposed mode combination, decisionsN_i checks that two separate values can
satisfy the modes and one common value cannot. This last test is conditional on treating
both outcomes as active. It does not decide whether the outcomes should share a variable.

The 76 named scenario checks cover 58 pairs, including all 51 complementary cases.
See overlaps.json for the theorem index and counterexamples. For example, #1013 separates
the buyer's notice rejecting excess goods from a later debt notice sent by the dealer.
We assume seven days is a reasonable rejection period for this example and that payment
is overdue. With the dealer's notice on day 10, the payment rule fires on both days 12
and 26, but the modeled collection bar fires only on day 12. This is not a general right
to collect or a ruling on the exact endpoint of the waiting period.

## [Second search across 9,425 drafts](https://matanpaul.github.io/lean-israel-law/consequences.html#audit-rescreen)

We froze the first 1,179 comparisons and the 34,632 original screening pairs.
Each of the 9,425 drafts outside those comparisons received one new comparison outside
both lists. We also retained 1,034 pairs linked by named references between texts.
After deduplication, 8,378 pairs remained, 8,303 of them outside the earlier screen.
This is a directed search for leads. It does not cover every pairing or establish that a proposed input match is legally correct.

Z3 and Lean checked joint activation and the three controls for every pair in opponents.json.
Of 4,035 pairs with proposed input matches, 383 excluded joint activation and 23 others
lost at least one control. Releasing the matches restored all 408 missing states.
The 671 linked pairs admitting joint activation with potentially opposing modes are leads only.
See OpponentSearch.lean, pairN_11 through pairN_00 and pairIndependentN_* for the controls.
The same file checks three complementary interactions separately (committeeRange and
committeeBoundary, maintenanceAttachment, twoNotices and noticeControls).

The four zzalpha through zzdelta tables record the 141 comparisons supported by a separate reading of the provisions.
They cover 152 previously unmatched drafts. Forty comparisons apply the same full exclusion of
the international sales convention under Article 6. The count of 71 priority outcomes includes
repeated applications of the same exception. For the conditions and provenance of each
comparison see its bindings, links and the interactive report.

## [Review of 1,338 leads](https://matanpaul.github.io/lean-israel-law/consequences.html?view=leads)

We froze the first 1,156 comparisons before selecting candidates. A pair had to include a draft
outside the 1,176 already covered, have potentially opposed local modes and a proposed input
match, and admit both triggers together. The 44 previously unmatched drafts with citation
links formed 27 pairs. A further 584 pairs share a source and 727 cross sources. We examined
253 closely and screened 1,085 others. The [ledger](candidate-review.json) records the keys,
depth, reasoning and disposition of each check. Each number refers to a Candidates.lean theorem,
independently of the comparison numbers in Consequences.lean.

| Disposition | Pairs | What the result means |
| --- | ---: | --- |
| Priority | 6 | Both triggers can hold. Only the stronger result survives, with a control for the other rule. |
| Exclusive conditions | 17 | The shared facts prevent overlap. Each side remains reachable on its own. |
| Separate decisions | 898 | The proposed outcomes differ in object, action, scope or direction. |
| Scope to check | 416 | The available connection does not establish one legal decision. |
| Empty effective period | 1 | The scheduled repeal precedes the delayed start. The original predicates remain available for counterfactuals. |

The last three categories have no new priority. A screen is an initial relevance assessment.
The zero in the comparison table concerns only modeled opposing decisions. It cannot settle the
scope questions or establish the consistency of Israeli law.

For every lead, PairReview.lean checks why the candidate modes conflict **if** assigned to one
decision and exhibits satisfying outcomes if they concern two decisions. We then removed the
suggested input equalities. In 578 cases both triggers can hold with unequal values. For the
remaining 760 Lean proves the linked values must agree whenever both trigger, even without the
equalities. Two true flags may still describe distinct events. The separate witnesses and
controls are in pair-controls.json in the evidence archive.

Only [festival exits](https://matanpaul.github.io/lean-israel-law/consequences.html?lead=19298)
and [publication dates](https://matanpaul.github.io/lean-israel-law/consequences.html?lead=27621)
lost a trigger implication when the input links were removed. The same festival site supplies
a reason to keep the former link. The latter joins clocks starting in different years.
The released models test independent input values, without imposing calendar chronology.

### Encoded outcomes

* In [item 3.10.2.7](../sources/3098661.txt#L4679), a listed change after commencement
  removes the corresponding conversion relief. The 2022 hotel example assumes the conversion
  application was filed after publication under [amendment §3](https://olaw.org.il/takanot/takanot-9393.pdf#page=3).
  Conversion.ownChangeOnly checks the five dates independently. It says nothing about compliance
  with technical conditions outside these predicates.
* The short-employment exclusion affects both the [initial](../sources/2963882.txt#L82)
  and transitional notice models. The other three priorities concern [police approval terms
  for a railway investigation](../sources/3082725.txt#L999), [an account outside the underlying
  access duty](../sources/3085745.txt#L722) and [payment on behalf of a missing child](../sources/3103918.txt#L3278).
  The last assumes placement continues and the child is still missing after the statutory period.
* The [income combination rule](../sources/3073764.txt#L197) already reserves ministerial exceptions.
  [Regulation 18(a)](../sources/3073765.txt#L231) supplies one for the modeled independent
  eligibility branch. Linking that fact prevents simultaneous application without adding an override.

See the zfocus, zsame, zcross and zlegal TSV files, their bindings and links for the full assumptions.
The direction marked candidate in a guard is inactive. The proofs check the consequences of
the proposed bindings. They cannot determine whether a legal interpretation is authoritative.

### Follow-up on the two interpretation questions

**[Wage payment, 6061](https://matanpaul.github.io/lean-israel-law/consequences.html?lead=6061).**
The original witness allowed the same wage both a unit basis and a fixed-job basis. Both drafts
already caution against this. [Sections 10–11](https://www.btl.gov.il/Laws1/00_0106_000000.pdf#page=3)
and [Form 2876, item 5](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/form-2876/he/2876.pdf#page=1)
support separating those bases. The [1958 text](https://fs.knesset.gov.il/3/law/3_lsr_209693.pdf#page=2)
already included the no-advance output rule. [Amendment 16 §§4–5](https://fs.knesset.gov.il/11/law/11_lsr_210421.pdf#page=1)
made the agreed-advance condition explicit for completion payment in 1985.
The [special timing regulations](https://www.btl.gov.il/Laws1/02_0012_100001.pdf) fill gaps
where §§9–12 set no date. See [Haifa University ¶39](https://he.afiklaw.com/caselaw/7559/5)
and [¶¶45–47](https://he.afiklaw.com/caselaw/7559/6) on the ordinary route.

The [binding](zlegal-bindings.json) tests one fixed job lasting 15–27 complete days within a
partial month of continuing employment. No independent unit pay or alternative agreed payment
date applies. All agreed advances were paid during that job. With none, §11 deems output pay
and opens §10. With two or more, §11 supplies the completion route. Cases 15 days/zero and
15 days/two exercise each path. The upper duration limit keeps the scenario within one month.
This is one additional guarded comparison, without a priority. See wageRoutes6061,
wageControls6061 and the original unbound witness wageExample6061.

The threshold of two is conservative. For one advance, singleAdvance6061 checks
[Interpretation Law §§1 and 5](https://fs.knesset.gov.il/9/law/9_lsr_209361.pdf#page=1)
using the existing drafts. Plural wording can include the singular absent contrary text or
context. That test cannot decide whether the context permits this reading. Mixed bargains
also remain outside the binding. [Segev ¶¶43–45](https://img.haarets.co.il/bs/00000180-f6c7-d18b-a787-f7ef41bd0000/42/f7/98e0a3abd9a542464747cd31cb99/20220523-143832.pdf#page=16)
observes that earlier payment is possible. It does not settle mixed classification. If both
deadlines are upper bounds on one already payable amount, wageDeadlines6061 proves that
paying by the earlier one meets both. No calendar date or late-payment damages are computed.

**[Electricity credit inquiries, 30325](https://matanpaul.github.io/lean-israel-law/consequences.html?lead=30325).**
The original [§37 predicate](../drafts/R3039498L489.json) assumes the provision is in force.
[Section 123(c)](../sources/3039498.txt#L1205) explicitly defers it. The note in the snapshot
omits the latest of the [successive orders](https://creditdata.org.il/legislation/).
The [2025 Governor’s Order §1](https://www.creditdata.org.il/media/obld3nh3/%D7%A6%D7%95-%D7%A0%D7%AA%D7%95%D7%A0%D7%99-%D7%90%D7%A9%D7%A8%D7%90%D7%99-%D7%97%D7%A9%D7%9E%D7%9C-2025.pdf#page=2)
postpones commencement to 12 April 2027. [Bill 1924, p. 896](https://fs.knesset.gov.il/25/law/25_ls_bk_12972310.pdf#page=5)
discusses data quality and the delayed rollout. The enacted
[Amendment 6 §30](https://fs.knesset.gov.il/25/law/25_lsr_14253576.pdf#page=15) repeals §37.
[Sections 73 and 77](https://fs.knesset.gov.il/25/law/25_lsr_14253576.pdf#page=30) also
remove §123(c) and set commencement six months after publication on 26 July 2026.
Neither repeal is deferred further, so both take effect on 26 January 2027.

Under that published schedule no day is both on or after commencement and before repeal.
creditWindow30325 and creditUnavailable30325 prove this for every ordered day key and all
request inputs. creditControls30325 restores hypothetical overlap by moving either boundary
alone. This empty interval cannot count as a two-sided guard, which requires both sides
to be separately reachable. It adds no priority or modeled opponent.
[HCJ 4988/19 ¶¶106–108](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/decision4988-19/he/4988-19.pdf#page=34)
addresses safeguards for disconnection. We found no controlling ruling equating a bureau
inquiry with a collection action under [§13ב2(b)](../sources/3099043.txt#L291).
creditScope30325 preserves this counterfactual question, with separate notice predicates
and the draft’s day-count assumption. No other collection power is determined here.

## Changes since [62a6dc13](https://github.com/matanpaul/lean-israel-law/tree/62a6dc133ee9ac91a64d9b6ce07f6ce043c40263/contributions/drafts)

[3,024 additions](https://matanpaul.github.io/lean-israel-law/consequences.html?view=added) · [193 revisions](https://matanpaul.github.io/lean-israel-law/consequences.html?view=revised) · [287 new comparisons](https://matanpaul.github.io/lean-israel-law/consequences.html?view=wave)

All 3,217 changed drafts have provisional local consequences. After the reviews, 331 additions and 18 revisions have an
explicitly modeled opponent. Across all stages, coverage rose from 908 to 1,367 drafts. For the remaining
9,272 we have no opposing mapping and infer no priority. Zero open cases applies only to the comparisons above.

[wave.tsv](wave.tsv) identifies the new shared decisions. Check [wave-bindings.json](wave-bindings.json)
for the assumptions and [wave-links.json](wave-links.json) for priority directions and reasons. A condition
such as a ministerial determination is a hypothetical input. The check does not establish whether an order
was issued or governs a particular person. In the [warranty example](https://matanpaul.github.io/lean-israel-law/consequences.html?pair=R2932474L24-R2932474L52)
the §8 exception to §2 permits charging for a requested repair under the modeled pre-repair proof of
post-delivery force majeure. See override1113 and control1113 for the two outcomes in Consequences.lean.

[wave.json](wave.json) stores the delta needed to restore and verify the previous corpus digest.
For each revision, revision_screen.py matches only same-name, same-type inputs. Added, removed and renamed inputs
vary independently. In revisions.json the bits are old then new. Revisions.lean verifies four outcomes per
draft (772 checks). Under this alignment 90 predicates were equivalent, 94 narrowed and nine changed in both
directions. A change can reflect the choice of inputs. Even equivalent predicates may describe different effects.
We replayed 21 prior comparisons involving revisions, updating nine bindings for R3102746L1381 to include 48(b).
Their verdicts were unchanged.

* The positive branches in R3099039L1083 and R3102746L2463 detect exceeding a limit described in the
  effect text. The overrun_ theorems check strict thresholds of 120 days and six months with the respective
  enabling flags. The mapped effect excludes the overrun. The underlying draft prose still needs review.
* The [C+E revision](https://matanpaul.github.io/lean-israel-law/consequences.html?rule=R3102746L2076)
  breaks the unconditional implication from the modeled C trigger under the shared facts. Restricting the
  comparison to ordinary equipment or compliant use with permission restores it. See ordinaryEquipment_left
  and compliantEquipment_left in References.lean and the [licensing categories](https://www.gov.il/he/pages/driving_licence_categories?chapterIndex=6).
* For Companies Law §§121, 274 and 321, equating board and meeting approvals across the three modeled
  decisions permits every pair but rules out the triple. Separate approvals remove this exclusion.
  See scope5 in Triples.lean. The shared approvals are an assumption to inspect.

## Earlier review of 6,950 unmatched drafts

[New opposing pairs](https://matanpaul.github.io/lean-israel-law/consequences.html?view=followup) · [All revisited drafts](https://matanpaul.github.io/lean-israel-law/consequences.html?view=cohort)

At the 7,615-draft snapshot each received one fresh comparison, excluding every pair from the first screen. Among up to 64
high-scoring alternatives we preferred opposing modes, then unambiguous shared inputs and then
lexical similarity. Reciprocal nominations gave 6,459 distinct new pairs. Of these, 852 used
proposed input links and 120 excluded joint activation under those assumptions.

Separately, deeper.tsv and the accompanying reasons and bindings record 263 reviewed comparisons.
They extend coverage from 665 drafts to 908. Of the original cohort, 243 gained a modeled opponent
and 6,707 then had none. A shared flag can encode an assumed exception. For the 55 priorities
that change the outcome, see the override and control theorems in Consequences.lean.
In the current run we repeated this selection on the larger corpus for the union of the original
cohort and changed drafts. The 9,979 nominations yielded 9,296 additional distinct pairs. Of those, 1,227
have proposed input links and 175 exclude overlap under those links.

For §47(c) and §48(a) of the administrative traffic violations law, both drafts deliberately leave
8 August 2026 undecided under competing readings of the transition. For a listed ₪750 fine-option
offence outside regulation 54 with no linked injury or damage, Z3 isolated that date and Lean proved
it is the only gap under those inputs (transition_gap). Neither rule fires, so priority cannot
supply a decision. This is a model limitation. The proof does not settle the legal date.

## What the wider screen adds

**All 10,639 drafts have a within-source comparison and a comparison to another source.**
The previous screen raised explicit coverage from 248 to 665 drafts. The follow-up above revisits the remaining 6,950.

### Comparing every draft

[Browse by rule](https://matanpaul.github.io/lean-israel-law/consequences.html?view=rules).
The checks below overlap. Their counts cannot be summed.

* **Decision labels.** Across 56,588,841 unordered draft pairs, 29,482,277 have no comparable
  local mode domain. In 21,328,582 pairs the comparable modes are compatible. In 5,777,982 pairs at least
  one combination would be incompatible **if** it addressed the same decision. This uses a Z3 decision
  table checked in Lean and counts combinations by mode set. It does not run 57 million legal scenarios.
  Neither a local label nor a shared name identifies the actor, time, object or legal consequence.
* **Candidate screen.** For each draft, rank the closest draft in the same source and in another source,
  plus the closest draft with an opposing mode where terms overlap. The search uses the cosine similarity
  of binary features weighted by log inverse document frequency. Features come from Hebrew quote words
  and adjacent words, the effect and the input vocabulary. Features present in fewer than two or more than
  250 drafts are omitted. Twenty-nine drafts use an adjacent section as a within-source control.
  These are leads for human review. Repeated terms and translated or abbreviated wording can mislead.
* **Trigger checks.** The 34,632 distinct candidate pairs include 3,445 with proposed input links.
  234 pairs include an alias, for example an optional “is” prefix or a unit spelling.
  Only same-type, unambiguous matches are used. The generic otherArrangement flag stays independent.
  For 31,187 pairs the inputs are independent, so overlap follows by construction.
  Z3 generated all four joint output checks per pair and Lean checked 138,528 witnesses or exclusions.
  A total of 339 pairs exclude joint activation under the proposed links.
  In candidates.json the two bits correspond to the two keys in order. A null result records impossibility.
  See Candidates.lean, theorem pairN_11 for joint activation and pairN_10, pairN_01 and pairN_00 for the controls.
* **References.** Internal references in the quoted text, surrounding provision or scope notes connect
  6,078 drafts in 8,340 pairs. A citation need not govern the modeled effect. The evidence file
  references.json gives origin and direction, and lists missing or ambiguous references separately.
  Of 84 explicit fact mappings, 38 allow overlap with both one-sided outcomes, 26 exclude overlap,
  16 give a one-way implication and four give equivalence within scope. The other 8,256 references
  test independent positive witnesses only. See References.lean.
* **Three-way exclusions.** Same-source triggers are connected by identical typed input names, except
  otherArrangement. Z3 tested the 122,059 connected triples, first ruling out any with an incompatible pair.
  Of 107,844 that pass every pair check, six cannot all trigger together. Triples.lean proves each
  impossibility, replays the three pair controls and checks the revised object or timing assumptions
  in triples.json. Lean verifies these six findings. The aggregate candidate counts are computed by
  the generator.

### Findings to inspect

* [Consumer response period](https://matanpaul.github.io/lean-israel-law/consequences.html?rule=R3099043L1005).
  Without a timely request, both modeled triggers can fire on day 45 plus an allowed extension when
  both counters use the same integer. If only 44 days have been completed during day 45, the overlap
  disappears. References.lean checks both conventions. No priority is inferred from that ambiguity.
* [New-driver label](https://matanpaul.github.io/lean-israel-law/consequences.html?rule=R3102746L317).
  The paid carriage trigger rules out the private passenger branch. The remaining commercial van branch
  caps mass at 3,500 kg, while the C1 route requires more. The three predicates are jointly impossible
  despite pairwise witnesses. Vehicle classifications are inputs and a witness may be physically implausible.
  Two other triples cease to be minimal when facts for the same object are aligned. Two become feasible
  when the dimensions of separate structures or masses of different vehicles are distinguished.
* [Main exit capacity](https://matanpaul.github.io/lean-israel-law/consequences.html?pair=R3098661L3878-R3098661L3909).
  A capacity of 49 for 100 people misses the modeled half-load threshold. In the specified directed
  movement scenario the express exception defeats only this particular ground of noncompliance.

[extended.tsv](extended.tsv) and [planextra.tsv](planextra.tsv) add 439 specific opposing pairs.
Their companion bindings and links set out the factual assumptions, the provision relied on and
the limits of each priority. Some bindings explicitly direct an exception into a general guard.
In those cases mutual exclusion depends on that interpretation. Among these additions, 368 pairs
exclude overlap under their bindings and 71 need an active priority with a verified control.
No conflict remains among the explicitly compared outcomes. This does not establish consistency of the law.


## Previous expansion

[batch.json](batch.json) identifies the 1,628 additions and four revisions between the listed commits, plus 100 subsequently repaired drafts.
In the previous screen, 36 of the 1,628 additions appeared in 35 opposing pairs. Twenty required a priority and 15 excluded overlap by their conditions.
Five pairs involved a repaired draft. The full expansion closes a larger gap of 5,467 draft mappings since the last report.

[expansion.tsv](expansion.tsv) gives each additional draft a provisional local consequence.
Run `python3 tools/expansion_catalog.py --explain KEY` for its classification.
The script uses English and Hebrew cues and 594 keyed corrections. For 4,417 entries, `holds` affirms the stated proposition as written,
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

An independent regression enumerates all 5,340 Boolean trigger combinations on the 1,285 opposed issues, including the previous 412 combinations on 53 issues.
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
specific exceptions, limitations and exclusions, including guards already in the drafts. The first run leaves 17 candidates inactive. The second activates seven statutory inferences and one judicial interpretation. The last adds one of each, leaving seven candidates inactive. The expansion adds 78 express edges, and the wider screen adds 439, for 589 total.
An active edge defeats a weaker conclusion only when the stronger one is triggered and survives its own stronger competitors.
The graph must be acyclic within each issue. No default based on recency, specificity or draft order is applied.

The original TSVs, links and bindings are preserved. The review is applied after replaying them in the
Original namespace. The FirstReview namespace preserves the intermediate run. Pair IDs 0–88 retain the historical numbering. The expansion appends IDs 89–166. The wider screen appends IDs 167–605.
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
lean -DwarningAsError=true Candidates.lean
lean -DwarningAsError=true OpponentSearch.lean
lean -DwarningAsError=true OverlapReview.lean
lean -DwarningAsError=true GapReview.lean
lean -DwarningAsError=true DeepReview.lean
lean -DwarningAsError=true PracticeReview.lean
lean -DwarningAsError=true RecordReview.lean
for proof in Risk*.lean
do
  lean -DwarningAsError=true "$proof" || exit 1
done
lean -DwarningAsError=true PairReview.lean
lean -DwarningAsError=true References.lean
lean -DwarningAsError=true Triples.lean
lean -DwarningAsError=true Revisions.lean
for proof in Rules*.lean Discovery.lean Inactive.lean Requirements.lean Interactions.lean
do
  lean -DwarningAsError=true "$proof" || exit 1
done
```

The separate Scenarios and Pairs files are supplemental checks. The former covers 27 cases and controls with 142 individual draft outcomes.
The structural screen partitions all 56,588,841 unordered pairs. The 55,355,404 with disjoint typed input names are independent under this hypothesis.
Of 1,233,437 pairs sharing typed input names, pairs.csv records four direct Z3 queries for each of 38,725 pairs.
Pairs.lean checks every positive intersection and proves every excluded outcome.
For the other 1,194,712 pairs, the only shared input is the Boolean otherArrangement. In factors.json each draft has a positive and a negative
witness with that input false, checked in Pairs.lean. Take any two distinct keys there whose typed signatures intersect only at that flag.
Combining their witnesses realizes all four outcomes because all remaining inputs are independent. Pairs with any further shared input use direct queries.
A matching input name is a hypothesis. The structural screen alone contributes no legal priority.

Rules01.lean through Rules27.lean contain all compiled rules, examples and necessary-condition proofs.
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
