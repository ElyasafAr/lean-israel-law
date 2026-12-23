# Hebrew source to Lean audit

This snapshot covers 2,148 sufficient-condition drafts from [48 pinned revisions](https://github.com/matanpaul/lean-israel-law/tree/4fd681fe9129f130003c508e6f3f1fe84b4cdbcc/contributions/sources).
The drafts, proposed mappings and formal checks have no legal approval. A false trigger leaves the question open.

## What was tested

1. Recompute each source fingerprint, reconstruct the numbered section and check the exact quoted text against the raw line range. For repeated text we show the first occurrence. A matching excerpt can omit a qualification.
2. Screen every section for negation, conjunctions, alternatives, enumerations and exceptions. Look for another line in the instrument mentioning the section number and an exception marker. Numbering can collide across schedules or instruments. Also flag a qualification immediately after the quoted text on the same line and drafts with multiple conclusions. Compare recognizable numeric fragments with the typed conditions. Literal matches can have different meanings. Indirect matches and review flags are leads only. This step prioritizes close reading. It cannot infer Hebrew semantics or cover every cross-reference.
3. Parse both expressions per draft a second time with a standalone precedence parser. Compare the production Z3 formulas with independent formulas over Booleans and unbounded nonnegative integers. Check the necessary implication and every submitted example. Lean verifies the production definitions, examples and equivalence to the second rendering for all inputs. The 2,223 conclusion checks verify the wiring of the original TSV catalogue. They do not prove the chosen labels, later projections or priority assumptions legally correct.
4. Change one token at a time. Flip a Boolean, swap AND and OR, exchange equality with inequality or include and exclude a boundary. Reparse under ordinary precedence. For each edit ask Z3 for a distinguishing input and replay it in the independent interpreter. The 13,350 examples caught 16,280 outcome-changing edits. Another 22 edits are equivalent. Lean checks a representative edit per rule. The separate numeric scan in discovery.json found 1,143 covered changes, 21 equivalent changes and no unknown results.
5. Check all 8,942 inputs individually. Set each Boolean from false to true and each natural number from n to n + 1, holding the other inputs fixed. Ask Z3 separately about gaining and losing support. Replay every feasible direction in Lean (9,449 contrasts). For two inert inputs Lean proves independence for arbitrary replacements. Synthetic inputs can fall outside legal or physical assumptions.
6. For each rule compare potential exceptions, linked provisions and schedules against the condition. Compare modal wording, negation, alternatives, logical direction and catalogue labels. Review numeric units, periods, literal matches and threshold pairs. The separate logic and numeric passes must agree with the concrete input comparisons. Each rule has three findings groups under semantic in translation-data.json. Automation cannot decide whether differently named concepts mean the same thing or whether external facts are correct.
7. Examine flagged passages individually. The 73 scope dispositions are in local.json, payments.json and other.json. The quantitative module comments on all 46 prior flags in 43 drafts. The logic module includes 103 individualized assessments. These sets overlap. Eight prompts remain open in this pass. A limitation identifies a conditional or narrower route. No flag is a guarantee of fidelity. The agents used automated analysis across the corpus and closer reading on selected provisions. No independent lawyer checked the full corpus.

## Changes since the first audit

[The prior snapshot](https://github.com/matanpaul/lean-israel-law/tree/ff76cf5a39cb1de2e8ee1f24a4bf5a790cf48a12) is recoverable by overlaying baseline.json on drafts.json. Its canonical digest is checked before packaging. The exact 27 examples in regressions.json close all 31 previous mutation gaps on 21 prior drafts. All were added to the live rules, along with 68 examples for new conditions. The old month-nine negative example is now explicitly one day past expiry. The exact anniversary has a separate positive example. The prior eleven inputs are preserved on the archived regression for that draft, with extraDays set to zero in the live version.

The 48 comparisons in readings.json include 42 changes to scope, one guard for a valid class exemption and one calendar correction. A guard for an exemption does not assert that any class is exempt today. A §48 flag is specific to the provision, parties and transaction. Four other rules have note-only citation corrections. Three proposed payment interpretations and one deliberately omitted deadline remain for discussion. A statutory exclusion silences the local predicate and makes no conclusion under other law or contract.

This adapts independent checking and mutation testing discussed in [Meta’s Code Proof for Everybody](https://research.meta.ai/blog/code-proof-for-everybody). The audit uses this repository’s Lean and Z3 toolchain. No Meta tooling is required.

## Replay

Extract the archive. With the pinned toolchain, run in the extracted directory

```sh
for file in *.lean; do
  lean -DwarningAsError=true "$file" || exit 1
done
```

Each Translation file is self-contained. Find a key in translation-data.json and use its file field.
Draft.KEY.reference_when and reference_requires check the two expressions. probe0 and probe1 replay opposite outcomes.
differenceN names an edit witness, with zero-based numbering in gaps or the single witness when gaps is empty.
The Check.KEY namespace in Readings.lean includes witness, control1 and direction. For each revision, applied proves equality to the actual updated rule over all inputs. In the Translation files changeI_J checks direction J for input I and invariantI checks independence. The indices start at zero in draft fact order. Each direction is a one-way implication under the proposed reading.
The dates illustrate the extraDays input, whose calculation and legal classification are external. Source links point to specific revisions. The government PDFs may be earlier enactments or amendments.

To regenerate from the repository, use the project Lean version and Python 3.11 or later.

```sh
python3 -m venv build/translation-env
. build/translation-env/bin/activate
python3 -m pip install -r tools/requirements-discovery.txt
python3 tools/package_consequences.py
python3 tools/translation_report.py
python3 -m unittest discover -s tools -p 'test_*.py'
python3 tools/make-site.py --ui-only
```

The source material is credited in [NOTICE.md](../../NOTICE.md). Hebrew Wikisource contributions are licensed under CC BY-SA 4.0.
