# When should a court ruling change a result?

**Request for comments · [Pilot PR #769](https://github.com/matanpaul/lean-israel-law/pull/769) · [מסמך לעיון משפטי בעברית](spikes/supreme-court/legal-review-he.md)**

<div dir="rtl" lang="he">

**הצעה לדיון לפני פיתוח.** נתחיל בבדיקה ידנית של סעיף 4 לחוק הלאום בבג״ץ 5555/18. נבקש לזהות מי אמר מה, לאיזה נוסח של החוק התייחס ומה אומץ בידי רוב השופטים. בשלב זה לא נפרסם אזכורים באתר ולא נשנה חישובים. נשמח לדוגמה שבה קישור לפסק דין עלול להטעות, ולהצעה איזו ראיה תספיק כדי להציגו.

</div>

**Decision requested.** Should we first test whether a reader can follow one statutory provision to a relevant passage and tell whose view it expresses? We propose doing that on paper before building an importer, publishing case links or changing a calculator. A useful outcome could be a well-supported decision to leave a rule alone.

## One question we can test now

The [pilot](spikes/supreme-court/README.md) found one judgment under 15 docket labels, alongside 24 other decisions on the lead docket. Its 57 exact matches across seven sections include 18 for §4. One passage reports the petitioners’ position about Arabic. A search result headed “The court held…” could wrongly attribute that position to the court.

The [existing §4 model](../IlLaw/NationState.lean) proves `NationState.practiceLoss` given a prior practice and its loss. [Which practices qualify](../blocks/nation-state.md) is an open question. Ask a lawyer to identify any reasoning that answers it and who joined that reasoning. Agreement on the outcome alone would leave this question open.

| Evidence from the review | Proposed treatment |
| --- | --- |
| A party makes an argument about §4 | Record the speaker privately. Require separate evidence that the court adopted it. |
| A judge addresses §4 but the majority’s reasoning is uncertain | Record the disagreement. Do not infer a rule from the vote on the outcome. |
| A reviewer verifies that the court interpreted the applicable wording and identifies the limits | Open a review of the affected assumption. Preserve the existing theorem and its inputs pending a separate decision. |

These are review choices. All 57 matches still await human review.

## Where it would appear

After clearance, a reader would open an existing law search result, select a section and see **פסיקה** in its source details. Keep the search row unchanged. Start with one compact reference per reviewed judgment, with an official link where available, a pinpoint and an explanation of why the passage is relevant. Show which courts and dates were checked, known gaps and the last review date. With incomplete coverage say **הבדיקה חלקית**. An empty result cannot establish that no ruling exists.

Keep three decisions separate. A reference lets a reader inspect a passage. A legally reviewed interpretation explains its scope. A change to a calculation requires a separate, tested rule change. A reviewer can stop at any step.

## Six proposed decisions

Numbers match the [Hebrew questions](spikes/supreme-court/legal-review-he.md). These are proposed project safeguards, subject to feedback.

1. **Publication and removal.** Keep raw text, matches and review notes out of public Git, logs and build artifacts. Before publishing even a docket reference, verify the source terms, publication restrictions and indirect identification risk for the proposed fields. Name a maintainer and a private reporting channel. Rehearse suppressing a disputed item, stopping republication and checking generated pages, caches, exports and Git history. Record what cannot be recalled from third parties. If clearance or a removal path is missing, keep it offline.
2. **Coverage.** Track source, court, covered dates, gaps and last successful check separately from the material a person has reviewed. The [archive used here](https://huggingface.co/datasets/LevMuchnik/SupremeCourtOfIsrael) leaves a gap after the 2022 snapshot. The [Courts Administration response, §3](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/info_227/he/info227.pdf#page=2) describes a rolling 30-day feed subject to an undertaking. Verify current access terms and find an authorized backfill before claiming continuity. Reconcile overlapping days. Investigate unexpected disappearances separately from normal expiry. A Supreme Court sample alone cannot establish labor-law coverage.
3. **Identity and corrections.** Group exact copies for discovery. Preserve each docket and its disposition. Verify the relationship before displaying a single judgment. Give corrected text its own version linked to the prior one, with fresh passage locations. Suspend dependent summaries and reopen affected reviews. Record a later decision separately and identify the specific proposition it changes.
4. **Applicable text.** Keep the printed date and raw timestamps. In this pilot the printed date is 8 July 2021 and one timestamp reads 7 July at 21:00. Verify conflicts against the official document. Independently identify the events, the wording interpreted, effective dates and transition rules. The [validation file](../blocks/validation/2073986.json) identifies an edition to check. Neither a matching section number nor the [version lookup](SECTION_VERSIONS.md) decides applicability. Leave unresolved editions unlinked.
5. **Attribution.** Require a human-checked statutory target, judge or issuing panel, opinion, paragraph or stable page pinpoint, and speaker role for any section link. For an interpretation, also record the proposition, who joined it, material facts, remedy, authority, temporal reach and subsequent treatment. Separate quotations, arguments, dissents and concurrences. If the reasoning is contested, describe the uncertainty or withhold the summary.
6. **Effect on Lean.** Flag a rule when a reviewed proposition could change an input, exception, time limit or outcome. For a credible risk of a materially wrong result, ask the maintainer to suspend that result pending review. Preserve the statutory baseline and explain the difference. Require a lawyer to approve the interpretation and examples, and a maintainer to approve a separate PR with a changed case, an unchanged control and boundary tests. Keep discretionary facts explicit. Reopen on relevant amendments or later decisions. Automated draft merges and [statutory review credit](../CONTRIBUTING.md#record-a-section-review) confer no case-law approval.

## Smallest useful trial

1. Before seeing the matches, a legal reviewer independently locates §4 passages in the permitted source, including indirect references. Record the statutory wording, speaker, pinpoint, proposition if any, and reasons for uncertainty.
2. Compare that list with all 18 §4 candidates. Count correct links, false matches, missed passages and unresolved classifications separately. Ask another reader to reproduce the attributions. Retain disagreements. A single case cannot estimate performance across courts.
3. Test one correction and one removal using fictional records. Confirm a stale reference disappears and no output changes. Then repeat with a contrasting case chosen by a subject specialist before generalizing.

**Stop point.** Bring the discrepancies, publication decision and removal test back for review. Only propose a read-only pilot if each displayed link can be independently reproduced and cleared. A simulator change would still need the separate process in item 6.

## What would change your mind?

Pick any numbered decision. Give one counterexample or a better minimum requirement, the reason, and a public authority or pinpoint if safe to share. In particular, when would a link alone mislead? Who should resolve split reasoning? Which ruling would make a better second test? Please keep personal details and restricted material out of public replies.
