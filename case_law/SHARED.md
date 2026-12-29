# From private feedback to a shared reading

[Private review](http://127.0.0.1:8796/legal/overlay?section=R2962156L47&cites=%D7%A2%22%D7%90%202643%2F97&lang=he&case=3180%2F05) · [Shared version](http://127.0.0.1:8796/legal/overlay?section=R2962156L47&cites=%D7%A2%22%D7%90%202643%2F97&lang=he&case=3180%2F05&view=shared)

This local pilot keeps three distinct records. The statute is the pinned community draft. A working copy contains AI suggestions and one contributor’s edits. The shared overlay starts with the selected baseline, such as Gantz, and includes only the operations explicitly adopted by a reviewer.

## Contributor

1. Read the judgment, correct the proposal if needed, regenerate and confirm the examples. This creates no submission.
2. Choose **בדיקה מול הגרסה המשותפת**. The server takes one confirmed operation and checks it against the adopted series. This can differ from the private examples, because unapproved AI suggestions and other private edits are absent.
3. Check the displayed operation, including any wording extracted from your note. Enter a judge and paragraph or page. Omit confidential facts. Only the operation, its condition and any separate result, your pinpoint and the shared replay go to reviewers. Your full note and other private readings stay private.
4. Give explicit consent and submit. Withdraw an open proposal from the private view. Withdrawing a private correction after adoption does not erase project history. Submit a new interpretation to challenge the adopted one.

## Reviewer

Open **פסיקה משותפת**, then **כניסת צוות הבדיקה**. Use the local reviewer key described in [the launcher instructions](../intake/LEGAL.md). The key stays out of URLs. The reviewer must use a different account from every author in the open set. The pilot checks accounts only. It does not verify identity, qualifications or independence between people.

* Compare the reasons, order, speaker and separate opinions with the supplied pinpoints. Check whether two formulations differ in effect, scope, facts, applicable period or the meaning of an unresolved finding. An exact repeat has no voting weight.
* The panel compares the same finding when it can match the predicate. If predicates differ, inspect their wording and examples separately. A difference in wording is a reason to compare, not proof of a legal contradiction.
* While the question is open, the existing version remains available. To leave it unresolved, take no decision. To close it, adopt a submitted reading or retain the existing version with a written explanation. State why the cited passages support the choice and address alternatives. The explanation is shared, so avoid private details. If both proposals need work, retain the existing version and explain what a new submission should address.
* Adoption rechecks the whole series with Lean before recording a new version. If another proposal arrives during review or the base changes, refresh and compare again. The local history records the selected reading, pinpoint, time and rationale. Reviewers can revisit alternatives. Other contributors see the decision and dispute status, without the competing private submissions.

## Boundaries and verification

The [shared service](../intake/shared_overlay.py) stores open proposals and versioned decisions separately from private corrections. It never enqueues a publication job. Changing a private premise invalidates dependent open proposals. Adopting a new shared version requires other open proposals to be previewed and submitted again. Previously adopted later operations are replayed as written. A successful proof establishes computational consistency only.

Versions belong to the exact screened set, model, source and statutory draft. A changed discovery set needs fresh review. The pilot does not silently transfer approvals between sets or count legal votes. It does not assert binding judicial authority.

Run `python3 -B -m unittest discover -s tools -p test_shared_overlay.py`. The tests use a temporary database and a different encoded statute. They cover conflicting and repeated readings, independent access, opt-in consent, loss of confirmation, stale decisions, withdrawal, failed Lean verification, retention and version history.
