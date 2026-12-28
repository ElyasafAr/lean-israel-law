# Reviewing the changed draft cohort

[Saved cases](review-cases.json) are fixed expectations for the review checker.
The cohort is the union of the [3,024 additions and 193 revisions](consequences/wave.json)
at [65266021](https://github.com/matanpaul/lean-israel-law/tree/6526602137c7c11fd113586c817cd41b3e08dfff).
Each key identifies a Hebrew source revision and line. Each source field also
pins the source digest. For example, R2932474L52 refers to
[the provision starting on line 52](sources/2932474.txt#L52).

## What was checked

There are 3,341 new cases across 96 source revisions, plus six older cases
on three other keys. All 3,217 changed drafts have a negative case. Of these,
101 also have at least one positive case. The 3,341 split into 3,236 negative
and 105 positive expectations. In 3,201 cases the reviewer leaves some facts
unspecified. Z3 looks for **any** completion that would reverse the expectation.
The Lean replay quantifies over the unspecified facts. A negative answer means
that this one modeled route cannot establish the effect.

These are machine-assisted regression probes. Their expected answers are
stored separately from the submitted examples and executable predicates.
They depend on the contributor’s fact vocabulary, the chosen Hebrew text,
the stated effect and the proposed scope. They do not amount to independent
human adjudication of 3,217 provisions. In particular, a missing-role check
can leave an incorrect exemption or threshold undetected.

## How the cases were chosen

The initial case inventory separated the source identifiers, quotes, typed
facts, effect and limits from the draft code, necessary conditions and example
answers. We proposed scope restrictions and boundaries before running the
checker. No solver witness was used to supply an expected answer. The
`basis` field identifies how the initial case for each key was chosen.

| Basis | Drafts | Reading and limitations |
| --- | ---: | --- |
| `role-cue` | 708 | A Hebrew word associated with a role or status suggested removing the corresponding qualifying fact. |
| `subject-cue` | 678 | A term for the regulated subject suggested a scope boundary. |
| `event-cue` | 378 | An event or action mentioned in the text suggested a missing-trigger case. |
| `interface-scope` | 830 | Where no selected cue anchored the fact, the probe treats the first declared Boolean scope condition as necessary. This is a tentative interface assumption. Its Hebrew excerpt locates the passage but does not establish that assumption. Prioritize these for independent reading. |
| `section` | 227 | Targeted section or exception checks, including alternative routes, timing and combined conditions. |
| `numeric` | 22 | Direct computations and boundary checks for rules with only numeric inputs. |
| `reassessed` | 374 | Initial scope assumptions failed the first comparison. The replacement cases inspect other routes, exceptions, direction of the effect or missing prerequisites. |

The cue categories used English fact names and a small bilingual vocabulary
of Hebrew stems. A lexical match is a lead. It does not establish the full
meaning of an input. The excerpts between guillemets preserve contiguous
source words with whitespace normalized. The source tests verify their
presence. Read the whole provision and nearby definitions before accepting
the proposed alignment.

The 374 reassessments came from a first pass over 3,015 keys. They are
**not blind confirmations**. For example, treating immediate oral notice as essential to a late
acceptance missed the alternative of promptly dispatching a notice. The
retained case for [R2934229L135](sources/2934229.txt#L135) rules out
both forms of notice. Six of the other 180 targeted readings were also
refined after testing. Some traffic predicates describe a violation of
an allowance stated in the effect. The saved controls test the indicated
interpretation and cannot settle which direction the author intended.

Additional controls include 71 affirmative cases on two-flag interfaces
and 24 previously piloted expectations for eight drafts, three of which
already matched saved inputs and answers. The pilot was written with
knowledge of the earlier audit. Do not count it as a blind translation check.

## Replay and maintenance

Use the pinned Lean toolchain and Python environment from
[the audit instructions](consequences/README.md#replay).

```sh
python3 -m unittest discover -s tools -p test_review_corpus.py
python3 tools/replay_review_cases.py
```

The full test suite checks source coverage and reruns every stored
expectation through Z3 when the solver is installed, even for changes to
tools alone. The second command separately emits Lean files under
`build/review-cases/` and checks them with warnings as errors. The theorem
`review_R2932474L52_1` checks the first case for the corresponding key.
The PR review job uses the base branch’s checker and saved expectations.

For a disagreement, check source scope and input mapping first. Preserve
the disputed case unless the reading or interface is demonstrably wrong.
A green replay alone is insufficient reason to change the expected result.
When adding a case, explain why the specified facts suffice for every
completion. Give particular attention to positive cases, competing
exceptions and mixed conditions. Only 101 changed drafts currently have
reviewer checks in both directions.
