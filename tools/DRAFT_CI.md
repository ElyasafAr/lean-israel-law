# Draft pull request checks

The two [CI jobs](../.github/workflows/ci.yml) run concurrently. Check both
before merging. There is no automatic approval or change to reservation rules.

* **Rule review** reads the changed Git blobs. The merge commit's first
  parent supplies the source texts, reviewer cases, checker and Z3 pin. A
  volunteer cannot change the cases used to review their own draft in that PR.
* **Lean, decoder, site and calculators** keeps the pinned Lean build with
  warnings as errors. For a single eligible assignment it runs
  `python3 tools/contribute.py check` with every added key in source order.
  This compiles the typed conditions, proves their necessary conditions and
  replays their examples. The remaining repository tests, site regeneration,
  browser tests and preview uploads are reserved for full runs.

## When the fast path applies

Only a pull request can qualify. The scope step reads [draft_ci.py](draft_ci.py)
from the same first parent and checks the complete change using Git. There must
be exactly 1, 5 or 10 additions in one eligible run of adjacent sections under
one heading. Every file must be an ordinary non-executable
`contributions/drafts/KEY.json` with a key in the trusted source inventory.
The classifier never reads volunteer JSON as code. Both jobs can still reject
invalid contents.

An edit, deletion, rename, extra file, unusual mode, unknown key or special
[interaction](rule_interactions.py) requires full CI. So do pushes, manual
runs and pull requests without a positive classification. A missing merge
parent prevents the trusted reviewer from running and blocks the review.
Checks also fail on missing required tools. Never bypass a failed review.

The first PR introducing this classifier runs the full suite because its base
does not contain the classifier. The full suite runs again on main after
a merge. Check the branch status and inspect the Hebrew text, dates and
exceptions even when both checks are green.

## Reproduce a decision locally

From a trusted checkout of the first parent, with the two commits already
available in a local Git repository, run

```sh
python3 tools/draft_ci.py /path/to/repo "$BASE_SHA" "$MERGE_SHA"
python3 tools/review_drafts.py --repo /path/to/repo --diff "$BASE_SHA" "$MERGE_SHA"
python3 -m unittest discover -s tools -p test_draft_ci.py
```

The first command prints a line beginning with `keys=` only for a qualifying
batch. The second needs [the pinned solver](requirements-discovery.txt).
To reproduce the Lean step, place only the eligible JSON files in a clean
trusted checkout and pass the printed keys to `python3 tools/contribute.py check`.
