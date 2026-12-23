# Hebrew source to Lean audit

This snapshot covers 2,148 sufficient-condition drafts from [48 pinned revisions](https://github.com/matanpaul/lean-israel-law/tree/c2280811bf07bb966929b778f4c81ce653c7d62a/contributions/sources).
The drafts, proposed mappings and formal checks have no legal approval. A false trigger leaves the question open.

## What was tested

1. Recompute each source fingerprint, reconstruct the numbered section and check the exact quoted text against the raw line range. For repeated text we show the first occurrence. A matching excerpt can omit a qualification.
2. Screen every section for negation, conjunctions, alternatives, enumerations and exceptions. Look for another line in the instrument mentioning the section number and an exception marker. Numbering can collide across schedules or instruments. Also flag a qualification immediately after the quoted text on the same line and drafts with multiple conclusions. Compare recognizable numeric fragments with the typed conditions. Literal matches can have different meanings. Indirect matches and review flags are leads only. This step prioritizes close reading. It cannot infer Hebrew semantics or cover every cross-reference.
3. Parse both expressions per draft a second time with a standalone precedence parser. Compare the production Z3 formulas with independent formulas over Booleans and unbounded nonnegative integers. Check the necessary implication and every submitted example. Lean verifies the production definitions, examples and equivalence to the second rendering for all inputs. The 2,223 conclusion checks verify the wiring of the original TSV catalogue. They do not prove the chosen labels, later projections or priority assumptions legally correct.
4. Change one occurrence at a time in the condition. Flip a Boolean fact, exchange conjunction and disjunction, switch strict and inclusive inequalities or exchange equality and disequality. Reparse with normal precedence. Ask Z3 for an input that distinguishes each edit and check it concretely in the independent interpreter. Count equivalent edits separately. A gap means all original examples agree with a distinguishable edit. Lean checks both answers for each missed edit and one representative edit per other rule. regressions.json contains supplemental examples deduplicated by rule and input. Different solver witnesses may give a different number of distinct inputs. Adding them in memory catches all 31 missed edits. They describe the original drafts, without deciding which reading matches the law.
5. Compare nine selected interpretations with the original rules. See readings.json for assumptions, sources and typed controls. The first three expose missing statutory exclusions when the local predicates are used independently. The next four test a hypothetical exemption and three interpretations of immediate payment. The final two explore precision at a calendar boundary, including one incorrect subsection citation and one deliberate omission. The original drafts and their examples are unchanged. These are targeted comparisons, not a legal certification of all 2,148 rules.

This adapts independent checking and mutation testing discussed in [Meta’s Code Proof for Everybody](https://research.meta.ai/blog/code-proof-for-everybody). The audit uses this repository’s Lean and Z3 toolchain. No Meta tooling is required.

## Replay

Extract the archive. With the pinned toolchain, run in the extracted directory

```sh
for file in Translation*.lean Readings.lean; do
  lean -DwarningAsError=true "$file" || exit 1
done
```

Each Translation file is self-contained. Find a key in translation-data.json and use its file field.
Draft.KEY.reference_when and reference_requires check the two expressions. probe0 and probe1 replay opposite outcomes.
differenceN names an edit witness, with zero-based numbering in gaps or the single witness when gaps is empty.
The Check.KEY namespace in Readings.lean includes witness, control1 and direction. A linked theorem also checks a referenced exclusion where an existing draft supplies it. Each direction is a one-way implication under the proposed reading.
The dates illustrate the extraDays input, whose calculation and legal classification are external. Source links point to specific revisions. The government PDFs may be earlier enactments or amendments.

To regenerate from the repository, use the project Lean version and Python 3.11 or later.

```sh
python3 -m venv build/translation-env
. build/translation-env/bin/activate
python3 -m pip install -r tools/requirements-discovery.txt
python3 tools/translation_report.py
python3 -m unittest discover -s tools -p 'test_translation*.py'
python3 tools/make-site.py --ui-only
```

The source material is credited in [NOTICE.md](../../NOTICE.md). Hebrew Wikisource contributions are licensed under CC BY-SA 4.0.
