# Consequences and priorities for 15,013 drafts

The [interactive report](https://matanpaul.github.io/lean-israel-law/consequences.html) uses the
[15,013-rule snapshot](https://github.com/matanpaul/lean-israel-law/tree/8610d0bdc53615bde149b5681db23e6c3c4a7f5d/contributions/drafts).
It adds 4,374 drafts and revises 20 since the
[10,639-rule snapshot](https://github.com/matanpaul/lean-israel-law/tree/6526602137c7c11fd113586c817cd41b3e08dfff/contributions/drafts).
These are provisional models of selected effects. A false trigger leaves other grounds open.
The checks establish properties of the supplied predicates and assumptions. The Hebrew source,
its legal status, the choice of facts and the interpretation still need human review.

## Reading a decision

1. Look up the draft ID in `audit.json` under `rules`. Read the quote, trigger, effect and
   limits together. The decision label alone omits important qualifications.
2. `local.tsv` lists the local consequence of each changed draft, including the 20 retained
   mappings applied to revised predicates. The historical tables supply the earlier assignments.
   New labels start with the draft ID. Classification uses bilingual cues with 59 explicit
   corrections in `tools/expansion29.py`. A `holds` label asserts the complete proposition,
   which can itself describe a breach, a negative finding or a numerical limit.
3. A cross-rule comparison requires a shared issue. Read the two rows for the issue in
   `shared.tsv`, the conditions and scope in `bindings.json`, then the reason in
   `links.json`. Each input belongs to one draft unless the conditions connect it.
   An override operates on that issue alone. No general hierarchy follows from it.
4. Find the issue in `audit.json` under `pairs`. The corresponding theorems in
   `Consequences.lean` test the effects before and after priority. `Priorities29.lean`
   checks priority outcomes for every Boolean trigger assignment within each modeled issue.

For example, in `update29.suspension_pay_release`, the amount under §49(a) of the
Civil Service (Discipline) Law remains due. Section 50 permits delayed payment while the
required earnings report is missing. The model tests immediate release of that payment.
It leaves the employee's underlying entitlement intact.

In `update29.patent_claim_grant`, the modeled standing test for a patent infringement claim
already requires grant. The pre-grant filing bar cannot be triggered alongside it when
both predicates use the same grant status at filing. No priority is activated.

## Coverage and limits

| Check | Result |
| --- | ---: |
| All unordered pairs classified by local consequence modes | 112,687,578 |
| Different domains | 58,610,905 |
| Comparable and compatible modes | 42,631,933 |
| Hypothetically opposing modes | 11,444,740 |
| Distinct ranked pairs tested in all four trigger states | 48,759 |
| Ranked pairs with a shared input under the screening assumptions | 4,835 |
| Ranked pairs unable to trigger together | 479 |
| Ranked pairs with opposing modes and a joint trigger | 26,565 |
| New comparisons with an explicitly scoped issue | 56 |
| Of these, simultaneous conflicts blocked by an express priority | 30 |
| Of these, already disjoint under the stated guards | 26 |

The mode screen counts pairs of signatures with multiplicities. It asks what would happen
if the decisions were identical. The ranked screen selects same-source, cross-source and
opposing neighbours where available, using vocabulary, input names and adjacency. Each
changed or previously unmatched rule gets an additional comparison. Selection can miss
real interactions. A joint trigger and opposing modes are a lead for review. They do not
show that the actor, action, event, date and legal scope coincide.

`candidates.json` records the nominations, matched inputs, outcomes and witnesses.
`Candidates.lean` contains 195,036 pair theorems. For example, `pair0_10` concerns the
first trigger firing and the second staying silent. The generator checks standalone
batches in Lean and consolidates their definitions and proofs for distribution.

The 56 new scoped comparisons involve 87 distinct rules, including 80 additions.
Each `express` priority has an example in which the exception governs and a control
in which the other rule survives. For a `candidate` the winner and loser fields record
the proposed direction only. No such edge can suppress a rule. If a rule has no modeled
opponent, the report draws no priority inference for it. The total of 1,377 comparisons
includes the 1,321 earlier comparisons rechecked with the current predicates.

## Reading the results

Lean checked 101,278 examples and 15,013 necessary conditions. The 17,664 consequence
projections include rule-local effects. Of 1,377 opposing pairs, 847 cannot fire
together, 528 require a priority, and two govern separate decisions. None remain
open under the bindings. Of 15,013 drafts, 13,561 still lack a modeled opponent.

The new Companies Law triples in `Triples.lean` (6–8) are sensitive to how company
status is represented. With independent Boolean flags a company can be both
private and public. Aligning them as complements for one company, following
[line 53 of the pinned text](../sources/3088227.txt#L53), already excludes the
pair involving director compensation and a private non-bond company. This is a
fact-mapping problem, so no override was introduced.

One wording issue remains flagged. In [R3038007L515](../drafts/R3038007L515.json)
the effect names the local authority council. The [definition at line 49](../sources/3038007.txt#L49)
instead refers to the council under §124טו of the Water Law. The trigger tests the
agreement and party count only. None of its facts identify the approving body.
The released predicate and its original text are preserved for reproducibility.

## Revisions and earlier investigations

`delta.json` lists additions and restores the previous values of fields changed in the
20 revisions. The verifier checks both snapshot digests. `revisions29.json` and
`Revisions29.lean` compare old and new predicates. The two delivery clocks for
`R3079892L118` require an explicit alignment with the earlier single count. Its elapsed
days run from the later delivery, and the new model uses zero for a missing delivery.

The repository preserves the earlier evidence at `contributions/history/10639.zip`.
The new archive also carries selected older investigations in `history/`, including
the earlier risk and numerical-gap analyses. Those investigations retain their original
scope and proof identifiers.

## Reproduction

From the repository root with the pinned Lean toolchain and Python 3.12, run the following
against the snapshot above using the release's tools and mappings.

```sh
python3 -m venv build/discovery-env
. build/discovery-env/bin/activate
python -m pip install -r tools/requirements-discovery.txt
python tools/package29.py
python tools/make-site.py --ui-only
```

For just the new catalog checks and ranked screen, run `python tools/expansion29.py`
and `python tools/expansion29_candidates.py`. The latter writes to `build/expansion29/`.
To check the distributed Lean proofs independently, extract the evidence ZIP and run
the following in its root with the version named in `lean-toolchain`.

```sh
for proof in *.lean
do
  lean -DwarningAsError=true "$proof" || exit 1
done
```
