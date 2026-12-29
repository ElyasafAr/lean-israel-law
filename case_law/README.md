# Court decisions

[Shared review and conflicting interpretations](SHARED.md) explains how to submit a confirmed reading and compare alternatives.

[Automatic interpretations and correction replay](AUTOMATIC.md) covers the AI review, verified examples and the ten-case local test.

The statutory source and the encoded statute remain in [contributions/sources](../contributions/sources) and [contributions/drafts](../contributions/drafts). The law key identifies a provision. The source revision and draft digest pin a reading to that provision.

[decisions.json](decisions.json) contains public references and short editorial summaries for the original examples. Each entry has its own decision date, docket, court, section, pinpoint, source URL, summary and optional name aliases. There are no curated edges. The 2020 judgment and 2021 decision have the same docket and different dates.

New submissions go through [the review workspace](../intake/LEGAL.md). Contributors never need to edit this file. The local service keeps the following records in SQLite.

| Data | Responsibility |
| --- | --- |
| `statute_versions` | Identifies referenced versions by section, source and draft. No court outcomes. |
| `statutory_reviews` | Statute-only view of the private opinion queue. |
| `court_decisions` | Citation data and a pin to the statute version for each judgment submission. Includes decisions submitted through the original guided review. |
| `court_treatments` | Proposed relationships pointing from a submission to an earlier source fingerprint. The sentence index locates evidence in the submission. |
| `opinions` | Existing private intake and workflow records for both tracks. Includes contributor text, proposed model, confirmation and reviewer feedback. |

[Precedent discovery](../intake/precedents.py) rebuilds the visible collection for the author, including when staff views a receipt. The pool signature, treatment signature and model bind the confirmation. A proposal with changed sources cannot be confirmed. Changes to the visible collection can require a fresh review even if the selected edge would be the same.

Only a public excerpt and its citation metadata can enter another contributor's comparisons, with explicit author opt-in, confirmation and staff approval. Approval checks the source for reuse. It does not establish judicial authority or promote a proposed interpretation to law. Editing or withdrawing a shared decision removes it from future comparisons. Other contributors never receive its private opinion, feedback, reviewer identity or account identifier.

The API distinguishes a supported change to a single ground from a relationship-only review. Overruling suggestions always stay in the latter category. No court link modifies a statutory draft, removes an earlier decision or creates a publishing job.

## Reviewing the ten Gantz candidates

Open the [local Hebrew walkthrough](http://127.0.0.1:8796/legal/series?lang=he) or [English walkthrough](http://127.0.0.1:8796/legal/series?lang=en) after setting up [local discovery](DISCOVERY.md). This is a historical sample through February 2017. The ten archive hits were flagged as possible applications by the local model. The readings, paragraph references, hypothetical examples and proposed operations in [the review set](gantz-series.json) were prepared for this pilot. The discovery label alone cannot select a Lean operation. The chronology represents a proposed way to test a model. It does not establish when a doctrine originated or whether a court followed every preceding decision.

1. Read the indicated passages and the disposition. Check whose reasoning was adopted, what depended on facts and what the court left open.
2. Compare the same hypothetical before and after the proposed operation. Check the assumed facts, especially the earlier broad findings on good faith and causation. They stay fixed as inputs to isolate each change. A new detail may undermine an earlier assumption. A real application would need to revisit the facts and the statute as well.
3. Decide whether the proposed scope and examples follow from the holding. If they overreach, give the paragraph, the distinction and the expected result in Hebrew or English. Defer if the evidence is insufficient.
4. Save privately. Each screen uses the proposed earlier steps, regardless of personal responses. A requested correction to an earlier step calls for a new run and review of affected later examples. This pilot does not automatically apply corrections or authorize a change to the live rule.

The [comparison builder](../intake/series.py) looks up each docket and date in the screened index. It compiles the pinned community draft, the existing Gantz model and the [successive proposals](../tools/TreatmentSeries.lean). Each new version folds one operation over the prior result. The two extra conditions can narrow support for denying enforcement. The independent estoppel branch can flag an issue for review. Neither branch awards title. The same thirteen hypothetical inputs run against Gantz alone and all ten checkpoints. Lean verifies each expected output and general preservation of the original statutory answer for fixed inputs. It cannot verify the legal premises.

To reproduce the complete program with the local index, run these commands in the repository root.

```sh
mkdir -p build
python3 -B -m intake.series > build/CheckedSeries.lean
lean -DwarningAsError=true build/CheckedSeries.lean
```

The regression tests use synthetic archive identifiers and require no private records.

```sh
python3 -B -m unittest discover -s tools -p test_treatment_series.py
```

The local server verifies the comparison at startup. The private SQLite table `series_reviews` stores each response by account, set digest and docket. The digest covers the generated program, proposal data, source fingerprints, statutory revision, draft and review script. A source mismatch blocks access until rechecked. The [staff view](http://127.0.0.1:8796/legal/series?staff=1&lang=he) requires the local reviewer key. It shows current responses without account identifiers. Each browser session should use its own profile. The pilot has no public intake, publication job or automatic adoption for these reviews.
