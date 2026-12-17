# Roadmap

The [live site](https://matanpaul.github.io/lean-israel-law/) includes a
searchable corpus, reference reports and four 2026 calculators. The next
priority is to make findings easier to verify against their sources.

## Proposals for review on December 12, 2026

- **Live Knesset follow-up.** The [read-only pilot](README.md#check-proposed-amendments)
  compares proposed changes in this repository. Review missing applications
  with Live Knesset and agree on how to surface results on upstream PRs.
  Extend coverage to schedules and subsection changes.
- **Judicial interpretation.** [Review the proposal for court rulings](tools/COURT_RULINGS.md)
  and the [Hebrew legal questions](tools/spikes/supreme-court/legal-review-he.md).
  Use §4 of the Nation-State Basic Law and HCJ 5555/18 to test when a
  citation supports an interpretation and when to reopen a Lean rule.
  Public links and calculator changes await separate decisions.

## Citation checks

The [decoder](tools/refs.py) carries item labels and law names across
connected numbers. [Lean](IlLaw/Basic.lean) checks internal section
numbers in their target body or schedule. The [Python checks](tools/checks.py)
use the same distinction for other instruments and subdivisions.
[Ambiguous section references](results/ambiguous-sections.csv) go to
human review. The reports include the schedule headings from the text.

[CI](.github/workflows/ci.yml) runs the tests, rebuilds the site and
checks both languages. The [proof workflow](.github/workflows/proofs.yml)
replays the entire set of generated reference proofs when their inputs change.

## Before the next corpus release

1. **Review ambiguous schedule citations.** Sample the references from
   schedule headings, check the intended targets in the source and
   add regression cases for any reliable disambiguation rules.

2. **Make a snapshot reproducible.** Record dump identifiers, checksums,
   registry capture dates and Wikisource revision IDs. Link each finding
   to the source revision that produced it. The current fetcher uses
   the latest available dump or a local cached copy.

## Finding review progress

- Show the review completion rate in Hebrew and English, overall and by
  category. Display the number reviewed, the total and the percentage
  for each dated corpus snapshot. Show “unknown” until totals are available.
- Give each finding a stable ID. Count it once overall even if it appears
  in multiple categories. For grouped rows, count only the individual
  findings the reviewer covered.
- Count a review as complete when a maintainer accepts a human reviewer’s
  conclusion. Keep AI-only checks and unresolved cases open. Track fixes
  separately. If the source changes materially, reopen affected findings
  and preserve earlier reviewer credit.

## Rules and review

- Resolve the [six open pension questions](blocks/old-age-pension.md#open-questions-for-a-human-check)
  with a subject specialist. Keep the separate bill comparison labelled
  as a draft until the review is recorded.
- Record sources and effective dates for each rate, preserve previous
  editions and test boundary cases when a new year's rates arrive.
- Provide a way to claim a rules block and credit reviewers. Evaluate
  sponsorship and contributor rankings after there is a review workflow.

## Further research

- Detect quoted terms without a reachable definition and plain-text
  citations without link markup.
- Compare a second text source with Wikisource and connect amendment
  history to affected sections.
- Link official translations where available, starting with Basic Laws.
