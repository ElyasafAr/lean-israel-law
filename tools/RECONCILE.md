# Auditing changes to marked links

The number 117 is a reported edit count. The item list, counting rule and
revision pairs are unverified. No item-level overlap can be inferred from that
number. Keep the published baseline intact. Use this audit locally, with public
source evidence only.

## Prepare four traces

Use a separate clean checkout and output directory for each replay. Restore
the pinned source and registry bytes for the run before decoding. A current
download cannot reproduce a missing historical snapshot. Compare a single
provider with the same registry, normalization settings and toolchain.

| Run | Source snapshot | Decoder |
| --- | --- | --- |
| A | Before the edits | Existing |
| B | After the edits | Existing |
| C | Before the edits | Proposed |
| D | After the edits | Proposed |

Run the comparison from the repository root with Python 3.9 or later.

```sh
python3 tools/reconcile_links.py \
  --a build/A.jsonl --b build/B.jsonl --c build/C.jsonl --d build/D.jsonl \
  --output build/reconciliation.json
```

A→C and B→D isolate decoder changes on fixed inputs. A→B and C→D show
source-side differences under each decoder. Inspect the paired raw links
before attributing a difference to a particular edit. A change elsewhere in
the text or index may alter a lookup. Compare both paths to D against A→D
to detect interactions. A changed link can yield the same lookup result.

For a **negative control**, reuse A for B and C for D to check decoder changes
without a source change. Reuse A for C and B for D to check the source alone.
Repeating A in all four slots must produce zero changes. These controls cannot
establish what happened in an unavailable edition. An absent or inconsistent
trace fails the comparison. Keep any sample run clearly labeled as such.

## Link trace format

Each UTF-8 JSONL file starts with a manifest. Here is a one-link synthetic
example. Replace the example identifiers with content fingerprints and the
actual toolchain before running an audit.

```jsonl
{"type":"manifest","schema_version":1,"snapshot":"before","registry":"fixed","normalization":"fixed","toolchain":"pinned","decoder":"existing","links":1}
{"provider":"fixture","native_id":20,"revision":1,"link_id":"1-1","line":11,"site":"sch1:3","ordinal":1,"text":"סעיף 7","raw_target":"#7","before":"ראו ","after":" להלן","heading_path":["תוספת"],"classification":"internal","checks":[{"kind":"section","context":"sch2","label":"7","sub":"","target":20,"result":"unmatched"}]}
```

* Keep one row per source link, including skipped and unsupported links.
  `links` is the positive number of those rows. `link_id` identifies one
  occurrence within the pinned source and stays unchanged across decoders.
  All checks from a list or range belong to that same row. A check records
  its kind, context, label, subdivision, target and result. Allowed results
  are `matched`, `unmatched`, `ambiguous`, `unsupported` and `unchecked`.
  Classification counts include links with an empty checks array.
* Each provider and native document ID identifies one revision per run.
  Within that revision, the link IDs and source fields must agree. Supply
  `end_line` for a multiline span and `section_occurrence` for repeated sections.
  The raw target may be empty or null. Preserve the original display text.
* Across revisions, only supply `stable_id` for an independently stable
  anchor. Otherwise matching requires the same site, heading path, section
  occurrence and flanking text, together with the same displayed words or
  two nonempty flanks. Each match must be unique on both sides. Moving a
  line or changing the raw target does not break a match. If two candidates
  remain indistinguishable, each unpaired occurrence stays visible. Review
  the old and new counts separately.
* Comparison checks the declared fingerprints and fixed-source identities.
  Preserve the actual input manifests and command logs for verification.
  Keep full traces outside Git. Temporary SQLite storage beside the output
  allows comparison one document at a time.

## Optional reported items

Request public item identifiers, before and after revisions, correction dates,
and the definition of a broken link. When available, pass
`--items build/reported.jsonl` with one object per item. A synthetic row follows.

```jsonl
{"item_id":"example","provider":"fixture","native_id":20,"old_revision":1,"new_revision":2,"old_target":"#7","new_target":"#7b","text":"סעיף 7","manual_disposition":"unreviewed"}
```

Each side needs either its raw target or its exact `old_link_id` or
`new_link_id`. Optional `text` constrains both sides. Include only a public
reference in `evidence`. Missing or conflicting anchors, incomplete pins and
ambiguous matches remain unmatchable. Duplicate item IDs fail validation.
Multiple claims about the same aligned link each get a row, with a single
link counted in the overlap. Without a list, the report omits
`reported_items` and sets `summary.reported` to null.

## Review the output

* `runs` reports link classifications separately from checks by kind and
  result. `observations` contains independent deltas and unpaired anchors.
  `summary.unchanged_omitted` counts aligned links with no target, display
  or machine-result change. The per-comparison totals include those links.
* For each item, compare `old` and `new`, the observed `upstream_edit`
  fields, `earlier_finding`, the four `runs`, and the supplied human
  disposition separately. A changed target or display is evidence of an
  edit. It does not establish that the edit corrected the intended meaning.
  An empty edit list means the raw link was unchanged. Null means the pair
  could not be verified.
* `earlier_finding` means A emitted an unmatched or ambiguous check for
  this link. `resolved` requires all replacement checks to match without a
  loss of checked coverage. Other prior findings stay `still_unresolved`.
  `newly_flagged` indicates a first flag on a previously unflagged link.
  `unaffected` concerns flags, even when the selected target changed.
  `unmatchable` includes unpaired occurrences and lost coverage without
  a comparable flag. Reported item status compares A with D.
* Inspect `lost_checks` and `added_checks` for every pair. They count
  changes in matched plus unmatched lookups by kind on each link, before
  aggregation. `added_flags` identifies new unmatched or ambiguous checks
  even if another endpoint of the same range resolved. Review each change
  against a fixture or record its disposition and evidence before release.
  A machine result cannot confirm a legal correction.

Exit status 1 writes the report but flags coverage loss or new flags for
review. Status 2 indicates invalid or missing inputs and leaves an existing
report intact. Status 0 still requires inspection of edits, unsupported
references, omissions and unmatchable items.

## Observed sample

The following replay compared 15 Wikisource pages. Start with the 13
[publication pins](SECTION_VERSIONS.md) and include 3102964 and 2969076
as additional targets in both editions. Fetch the same MediaWiki response
shape as described there, sorting the pages by numeric page ID. For the
later edition substitute the following revisions only.

| Page | Earlier | Later |
|---|---:|---:|
| 5174 | 3024225 | 3108191 |
| 6706 | 2970201 | 3108153 |
| 6710 | 3088227 | 3108193 |
| 283836 | 3103918 | 3108283 |

```sh
python3 tools/link_trace.py --sample build/pinned-15.json --output build/A.jsonl
python3 tools/link_trace.py --sample build/later-15.json --output build/B.jsonl
python3 tools/link_trace.py --sample build/pinned-15.json --experimental --output build/C.jsonl
python3 tools/link_trace.py --sample build/later-15.json --experimental --output build/D.jsonl
python3 tools/reconcile_links.py --a build/A.jsonl --b build/B.jsonl --c build/C.jsonl --d build/D.jsonl --output build/reconciliation.json
```

These are sample-only Python lookups using the 15 titles, empty redirects,
Python 3.9.6 and no registry join. The trace carries page hashes, section
ordinals, visible text, separate targets when present, emitted checks and
the decoder fingerprint. Use `--source source/wikisource` instead of
`--sample` to include the full manifest and redirects. Pass `--registry`
with the same frozen registry file to fingerprint it for a wider replay.

| Sample unit | A | B | C | D |
|---|---:|---:|---:|---:|
| Marked links | 6,533 | 6,519 | 6,533 | 6,519 |
| Internal checks / unmatched | 2,994 / 2 | 2,986 / 2 | 2,992 / 0 | 2,984 / 0 |
| Cross checks / unmatched | 160 / 1 | 160 / 0 | 162 / 1 | 162 / 0 |
| Title checks / unmatched | 1,711 / 1,572 | 1,711 / 1,572 | 1,713 / 1,572 | 1,713 / 1,572 |
| Subdivision checks / unmatched | 968 / 9 | 966 / 9 | 970 / 9 | 968 / 9 |
| Ambiguous rows | 67 | 67 | 67 | 67 |
| Unsupported structural links | 1,244 | 1,239 | 1,244 | 1,239 |

The sample omits most referenced instruments. Its title misses cannot
be compared directly with corpus totals. Of 6,489 aligned links, 6,485
were unchanged across all four comparisons. One [schedule edit](CASE_STUDIES.md)
resolved a lookup under either decoder. Three Government Law lookups
changed under the experimental rules in both editions. Two moved from
internal to cross checks. A third changed target with the same number.
The coverage gate treats the loss of the two original internal checks as
requiring review even though the new cross checks matched.

**Expected exit status 1.** The earlier edition has 44 unpaired links
and the later one 30. The earlier Companies Law has 11 unmatched anchors
in the removed second occurrence. One on each side belongs to the parallel
guardianship texts. The remaining 32 earlier and 29 later anchors are in
the National Insurance Law, including repeated indistinguishable links
and changes around §283. These gaps account for 28 earlier versus 20 later
internal checks, 15 versus 13 subdivision checks and seven title checks
on either side. The seven unpaired later title misses are flagged for
review even though the total stayed constant. Keep those links unpaired
until independently reviewed. No list of reported items was supplied.
No overlap estimate or new legal finding follows from this replay.

## Full catalog comparison

The [recovered edition](RECOVERY.md) supports a full replay, independent
of the earlier sample. A second input set applied the public Hebrew
Wikisource source-namespace revisions observed through December 14, 2026
at 23:59:59 UTC. It changed 136 existing pages, including one move, and
added 13. The 153 additional revision texts, including four pre-day pins,
were checked against their MediaWiki hashes and lengths. The registry,
normalization, toolchain and December 1 redirect map stayed fixed.
This is a controlled source comparison. It cannot reproduce a live site
whose redirects changed. Only A supplied the historical Lean inputs.

The [revision pairs](fixtures/comparison-revisions.tsv) contain public
identifiers only. Start each later input set from a separate copy of the
recovered directory. For each row, verify the dump revision or the absence
of that page ID for a new page. Retrieve the chosen UTC end-of-day revision
by ID with the [MediaWiki query](SECTION_VERSIONS.md#pinned-examples),
including the size and SHA-1 in `rvprop`. Verify the page ID and content,
use the pinned page title and timestamp, then write the text and updated
manifest in numeric page order. Page 1726890 moved to a new title before
both later cutoffs. Keep the original redirects and registry in all runs.
Use the trace commands above with `--source` and `--registry` in place of
`--sample`. The same comparison starting from the December 13 endpoint
isolates the 73 pages edited on December 14 UTC.

| Unit | A · Dec 1 | B · later | C · Dec 1 experimental | D · later experimental |
|---|---:|---:|---:|---:|
| Instruments | 6,239 | 6,252 | 6,239 | 6,252 |
| Marked links | 258,834 | 259,006 | 258,834 | 259,006 |
| Internal positions / unmatched | 88,795 / 87 | 88,830 / 80 | 88,814 / 85 | 88,849 / 78 |
| Without numbered sections, within positions | 12 | 12 | 12 | 12 |
| Title checks / unmatched | 96,457 / 4,610 | 96,519 / 4,612 | 96,459 / 4,610 | 96,521 / 4,612 |
| Cross-law checks / unmatched | 57,708 / 121 | 57,739 / 111 | 57,708 / 121 | 57,739 / 111 |
| Subdivision checks / unmatched | 47,740 / 203 | 47,738 / 202 | 47,739 / 203 | 47,737 / 202 |
| Ambiguous rows | 811 | 807 | 811 | 807 |
| Unsupported structural links | 42,090 | 42,152 | 42,077 | 42,139 |

A → B aligned 258,431 parent links. Of these, 68 had changed targets or
displayed text, 22 of which previously had a flag. Across aligned links,
14 went from flagged to matched without losing checked coverage and
two became newly flagged. A further 403 earlier and 575 later anchors
could not be paired. One new flag followed a target ending in
`#` on [line 6](https://he.wikisource.org/w/index.php?oldid=3107916).
Another citation kept its wording while a preceding definition disappeared
between [lines 55 and 62](https://he.wikisource.org/w/index.php?oldid=2991769)
and the [later line 51](https://he.wikisource.org/w/index.php?oldid=3108217).

A → C and B → D each changed 23 parent links. In addition to the three
[Government Law cases](CASE_STUDIES.md), 13 explicit schedule ranges
produced two endpoint checks each. The seven links below now inherit an
unresolved qualifier. They lost five internal checks, two cross checks
and three subdivision checks. Keep the candidate rules opt-in.

| Pinned earlier source | Line | Link ordinals | Evidence needed |
|---|---:|---|---|
| [Notaries regulations](https://he.wikisource.org/w/index.php?oldid=2934691) | 8 | 2, 3 | Inspect the forward marker and the final named law. |
| [Foreign worker deposit](https://he.wikisource.org/w/index.php?oldid=3080324) | 52 | 2 | Check the local subregulation wording next to the numeric anchor. |
| [Flight regulations](https://he.wikisource.org/w/index.php?oldid=3103395) | 2690 | 18, 19 | Check whether the parenthetical aside ends the preceding list. |
| [Subregulation list](https://he.wikisource.org/w/index.php?oldid=2972087) | 376 | 2, 3 | Check the formatted qualifier and references 14(2) and 16(9). |

The comparison exited 1 as intended because coverage and flags require
review. No upstream item list was supplied. The observed edits cannot
be assigned to the reported 117.
