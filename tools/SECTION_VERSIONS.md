# Reviewing parallel section texts

The observation report keeps each occurrence of a section in its source order.
It leaves the generated Lean inputs and CSV exports unchanged. Lean still checks
a supplied context and label at the first encoded position. The legacy Python
subdivision report pools labels across occurrences. Neither check establishes
which version applies on a particular day.

## Offline replay

For a local Wikisource snapshot use the first command. For a saved MediaWiki
API response with one revision per page, use the second. Both commands write
`build/section-versions.jsonl` atomically. Keep it local as it contains source
text. `--check-publication` checks the revision ID and every repeated key and
multiplicity for each supplied title against the search manifest and unfiltered
CSV. The full source mode requires every catalog title. It skips empty pages
outside the catalog just as the corpus parser does. The recovered December
dump has one such page (378134, revision 972384). A successful check on a
sample says nothing about omitted pages.

```sh
python3 tools/section_versions.py --source source/wikisource --check-publication
python3 tools/section_versions.py --sample build/pinned-sample.json --check-publication --as-of 2026-12-01
python3 -m unittest discover -s tools -p test_section_versions.py
```

Each line contains source provenance, occurrences, and repeated groups for one
instrument. `observe(inst, text, revid)` takes a `parse_page` result alongside
the original text. Lines are one-based and inclusive. Offsets are zero-based
Unicode code points with an exclusive stop in that text. The cleaned field
removes comments and displays link labels. The raw field retains the original
markup up to the next section or heading. An occurrence ID combines page ID,
revision ID and start line. The zero-based witness index counts numbered
sections only. `groups` keeps distinct heading paths even when one path repeats.

Only a leading, standalone editorial marker in a top-level content line can
supply section dates. A note attached to a labelled subdivision or a passage
stays scoped there. This conservative grammar will miss other formats, including
heading-level notes and prose. The observation keeps unclassified text.
`lookup(rows, "body", "29", as_of="2027-05-20", subdivision="(א)/(1)")`
requires explicit bounds for every candidate and exactly one matching interval.
The structural model includes both stated calendar endpoints. A missing date,
conflicting notes, overlapping candidates or an event condition leave the
selection open. No end date is inferred from a nearby future start. The full
subdivision path must occur in the selected version. A local timing marker
blocks a positive subdivision match pending finer review.

## Pinned examples

The 13 Hebrew Wikisource revisions below came from a MediaWiki
`action=query&prop=revisions&rvslots=main&rvprop=ids|timestamp|content&format=json&formatversion=2`
response using `revids` for these IDs. The [source and licence](../NOTICE.md)
apply to the examples. Only revision-specific URLs and observations are retained here.

```text
3081404|3024225|2970201|3088227|3099044|3005248|3103918|2934604|3082725|3087093|3085537|2933113|2930749
```

All 13 revisions matched the published catalog. The sample contained 2,058
numbered and 72 unnumbered occurrences. All 43 repeated groups and their 104
occurrences reconciled with [the original export](../results/duplicates.csv).
All 43 lookups remained pending using 2026-12-01 as a test date.

| Source and original lines | Observation and open question |
|---|---|
| [חוק הכשרות המשפטית והאפוטרופסות §20](https://he.wikisource.org/w/index.php?oldid=3024225), 88–95 and 96–104 | Different titles and subdivision trees. The later occurrence nests (1) under (א). No scoped timing marker settles the order. |
| [חוק זכות יוצרים §29](https://he.wikisource.org/w/index.php?oldid=3099044), 220–223 and 224–235 | Line 225 supplies a 20 May 2027 start marker for the second occurrence. The first has no explicit end marker. |
| [חוק החברות §351ו](https://he.wikisource.org/w/index.php?oldid=3088227), 2937–2941 and 2942–2946 | Identical displayed text after resolving link labels. Lines 2939 and 2944 differ in link markup. Keep both for editorial review. |
| [חוק ביטוח בריאות ממלכתי, schedule 2](https://he.wikisource.org/w/index.php?oldid=3081404), 1006 and 3050 | Number 1 occurs under separate parts. At line 1925, the numbering annotation belongs to the second (24) in §13. It does not establish a problem with the numbering of §13. |
| [חוק הביטוח הלאומי §§57א and 283](https://he.wikisource.org/w/index.php?oldid=3103918), 632, 654–655 and 2638, 2641–2642 | The second §57א carries a numbering note. The second §283 cites a publication event. It needs evidence of that event before a date can be assigned. |

These are observations about a specific transcription. A reviewer still needs
the applicable publication and commencement provisions for a legal conclusion.
