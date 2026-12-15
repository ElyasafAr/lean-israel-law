# Reproducing a finding

Run from the repository root. These commands read only local inputs.

```sh
python3 tools/finding_evidence.py
python3 tools/finding_evidence.py --trace build/A.jsonl --output build/trace-evidence-A.jsonl
python3 tools/finding_evidence.py --reviews build/reviews.json --output build/reviewed.jsonl
```

The first command creates `build/finding-evidence.jsonl` from published
inputs. The second needs a [link trace](RECONCILE.md). The third applies
a maintainer's optional local file in the format below. The UI and MCP
rebuild independently of local decisions. Neither publishes review records.

## What the version 1 records mean

Each JSON line separates source, citation, structural result, method,
possible explanation, human decision and provenance. The units differ
between the two input modes.

* The historical sidecar includes all 7,331 CSV records. Physical CSV line
  and file digest distinguish even repeated identical rows. The ID also
  covers the pinned search manifest, source metadata, method, inspected
  decoder and applicable proof digest. The historical CSV files do not
  retain distinct anchors. Raw target, link ID and absent page digests
  stay null. The supplied revision vector is separate from a raw source
  manifest. A matching recorded proof covers the encoded positions.
* A title record has the cited name, which may differ from the original
  words. The CSV nearest title and possible catalog-name alternatives are
  review candidates. The latter use exact normalized names or undated
  variants. They cannot reconstruct every former name or redirect.
  Context choices for ambiguous sections come directly from the CSV.
* Coverage counts registry IDs. A name candidate is independent of ID
  coverage. Registry status is the recorded value and its date is unknown.
  A status-pair or numbering row has no machine verdict on citation
  correctness. Group fields and counts remain in `export.fields`.
* A trace sidecar includes one record per emitted check or explicit
  exclusion. The same parent ID binds range endpoints and different kinds
  of checks. A second occurrence on the same line has a different ID.
  The trace retains the raw target if supplied, the displayed words,
  flanking text, source digest, rule and decoder fingerprint. Its checks
  run in Python. A sample trace cannot replace the full publication.
* For the baseline, the pinned CSV commit identifies the inspected
  checkout. The original [audit inventory](fixtures/finding-baseline.json)
  preserves what the publication recorded. The [recovery report](RECOVERY.md)
  separately identifies the saved source bytes and shows how to verify them.
  A local file date cannot establish a registry effective date.

## Browser payload

A UI rebuild joins the compact records in the existing report order.
The site loads only the requested evidence page. At most 25 groups share
one page, with a budget of 250 underlying records. A larger single group
would stay intact. The measured edition has 149 pages totaling 2,580,783
bytes, with a largest page of 100,923 bytes before compression. The viewer
pages through individual records within a group. Full CSV links remain
available if evidence is unavailable. The published CSV, search index,
results JSON and law table remain byte-identical.

## Recording a finding review

A maintainer verifies the evidence and the human decision. The validator
checks the shape and edition of that record. It cannot verify who wrote it.
A confirmed source issue concerns the particular editorial text. A conclusion
about enacted legislation requires separate legal review.

Start with `{"schema_version":1,"reviews":[],"mappings":[]}`. For each
decision, copy the output of `finding_review.binding(finding)` from the
versioned evidence row and add the following fields to that same object.

| Field | Value |
|---|---|
| `kind`, `automated` | `"human"`, `false` |
| `status` | `needs_specialist`, `confirmed_source_issue`, `confirmed_decoder_issue`, `intentional` or `inconclusive` |
| `date` | Date of the decision in YYYY-MM-DD format |
| `scope` | Instrument, location and precise question checked |
| `evidence` | Public pinned reference, observed text and reason for the decision |
| `public_credit`, `credit_consent` | Optional approved display name and `true`. Omit both unless the reviewer opted in |

Keep private details out of all fields. A binding includes the finding and
parent link IDs, source provider, revision, source digest and source manifest
digest. Keep absent values null. A manifest hash alone cannot identify a
particular source text. A source without a revision needs a verified digest
of its own bytes. Registry coverage rows lacking a verified revision stay
unreviewed.

Use `load_reviews(path)` and `review_for(finding, reviews)` to project a
decision. Passing `None` as the path leaves every finding unreviewed. Keep
one decision per finding in the file. Withdraw a decision by removing that
row and preserve earlier records in version history. A changed binding
suppresses the decision and credit on the new row.

To document a manually established correspondence, add a separate object to
`mappings`. Its `before` and `after` fields each contain a complete binding.
Include the same human, date, scope and evidence fields and omit `status`.
Explain how the two occurrences were aligned. `load_mappings(path)` returns
these correspondences for comparison only. Each new version requires its own
decision. Neither operation changes the recorded machine result or posts an issue.
