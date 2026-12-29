# Reviewing automatically discovered decisions

[Shared review and conflicting interpretations](SHARED.md) explains how to submit a confirmed reading and compare alternatives.

[Open the local review in Hebrew](http://127.0.0.1:8796/legal/overlay?section=R2962156L47&cites=%D7%A2%22%D7%90%202643%2F97&lang=he) · [English controls](http://127.0.0.1:8796/legal/overlay?section=R2962156L47&cites=%D7%A2%22%D7%90%202643%2F97&lang=en)

The initial pilot uses the ten screened Gantz matches from the private historical archive. This selection is a search result. It says nothing about completeness, binding force or current law. [The original walkthrough](README.md) is a separate comparison. Its hand-written judgment readings and expected outcomes are excluded from inference.

## What a lawyer does

1. Check the selected Hebrew passage in the judgment. Verify attribution, reasons, operative order and any separate opinions. An earlier court's reasoning or a party's argument can look like the deciding court's conclusion.
2. Review the proposed effect and the examples, including unresolved facts. The two columns compare the immediately preceding version and the version including this judgment. Check the assumptions behind the examples.
3. To change the reading, write one replacement in Hebrew and select **חישוב הדוגמאות מחדש**. A successful check updates your private version. Confirm it separately. Earlier confirmations on later judgments are marked for another look. Withdrawal recomputes the sequence without that correction. A failed or unclear correction leaves the previous checked sequence intact.
4. The old hand-written review form still stores feedback separately. Use the automatic review for recalculation. Responses are tied to this local browser account and this exact set of sources. A different source set requires a new review. Closing a browser session can end access.

For example, try this hypothetical correction on [step two](http://127.0.0.1:8796/legal/overlay?section=R2962156L47&cites=%D7%A2%22%D7%90%202643%2F97&lang=he&case=3180%2F05).

> לדעתי ההגנה לא תחול אם השני בזמן ידע על העסקה הראשונה בזמן.

This checks whether the knowledge condition should enter earlier. It is a test opinion. On the tested batch the identical condition at step four then becomes a repeat. Rewording can defeat exact duplicate detection.

## Execution and limits

[Discovery](DISCOVERY.md) calls [the generator](../intake/automatic.py) after screening. A section run processes screened judgments and creates additional groups for supported later references to known judicial grounds. A run explicitly filtered by a cited decision processes its later matches classified as possible applications or limits. Only the existing Gantz ground has a dedicated baseline for this workflow. Other sections use their actual compiled statutory drafts. Other cited grounds are hypothetical inputs with an explicit prior summary. No one has to supply the questions for a new judgment.

[The model](../intake/auto_read.py) ranks and selects from numbered Hebrew extracts. The ranking uses statute terms, judicial language, citations and available source windows. With DuckDB and the local archive, the selector reads matching texts and verifies their indexed windows. Otherwise only the indexed windows or a supplied public import are available. The model sees a limited selection. It chooses an interpretation by identifying evidence and an effect. A grammar check limits available executable conditions to particular Hebrew constructions. A second classification checks potential independent grounds. The interface presents the constrained interpretation alongside the selected passage. Neither the model nor the lawyer can submit executable Lean.

[The compiler](../intake/auto_chain.py) generates an ordered sequence of [typed operations](../tools/Discovered.lean). Each step can require one finding, exclude one circumstance, open a separate inquiry or leave the prior answer unchanged. A finding can be present, absent or open. A composite factual phrase is a single human finding. Unsupported effects, including possible overruling, require further review. An unchanged result can indicate missing evidence. Dates and chronology need checking. An undated item cannot change the model. Equal dates use stable source order, which does not imply authority.

Each step checks the baseline, a negative control and variations on all active findings. The earlier and later result of each example are both checked by Lean. These are synthetic probes. Lean verifies the computation and statutory preservation for fixed inputs. It cannot decide legal correctness, identify every paraphrase or infer the actual facts. Replay folds the corrected operations over prior findings. It does not ask the model to rewrite the later judgments. New sources and legal conclusions are never auto-approved. The [local worker](../intake/auto_review.py) keeps proposals and responses out of the public queue.

## Reproduction

Use the [offline model setup](../intake/LEGAL.md) and local discovery index. The example below uses the project's existing private DuckDB install at `build/courtdb`. Repeated runs reuse evidence selections pinned to the same sources, engine and draft.

```sh
export HF_HUB_OFFLINE=1
PYTHONPATH=build/courtdb .intake-state/gantz-mlx/bin/python -B -m intake.automatic --section R2962156L47 --cites 'ע"א 2643/97' --batch --lean
lean -DwarningAsError=true build/AutoOverlay.lean
python3 -B -m unittest discover -s tools -p test_auto_review.py
OVERLAY_TEST_LOCAL=1 python3 -B -m unittest discover -s tools -p test_auto_review_local.py
lean -DwarningAsError=true build/AutoOverlayCorrected.lean
```

The optional real-model test uses a temporary opinion database. Its three synthetic corrections are fixtures for replay. The ordinary tests exercise a different encoded section without private data. No live court connection or public deployment is included.
