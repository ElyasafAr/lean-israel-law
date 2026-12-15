# What the pinned citations show

These observations use the [13-page sample](SECTION_VERSIONS.md) and the
[original exports](../results/). Lines count from one in each raw Wikisource
revision. Decoding the sample uses only those titles and an empty redirects
table, so missing targets outside the sample need separate investigation.
The observations describe the editor's markup and structural matches.
Legal intent and dates still require independent review.

## A changed citation in a schedule

The [smoking prevention law](https://he.wikisource.org/w/index.php?oldid=2970201)
at schedule item 9, line 122, marks a forward reference to §1 followed by a
citation naming the railways ordinance and §64. In the [later source](https://he.wikisource.org/w/index.php?oldid=3108153)
at line 122 the latter label reads §46. The second link has no separate target
field in either version. Both decoders inherit the ordinance for §1 and read
the second number as written.

The [railways ordinance](https://he.wikisource.org/w/index.php?oldid=3082725)
has body §1 at line 13 and §46 at line 640, with the local train term at 647.
Its final numbered section is §60 at line 1184. The §64 lookup is unmatched
and the §46 lookup matches on the same target revision. This is an observable
source change. There is no evidence tying it to a particular reported batch.

The later sample also contains a single occurrence of [§20](https://he.wikisource.org/w/index.php?oldid=3108191)
at line 88, [§351ו](https://he.wikisource.org/w/index.php?oldid=3108193)
at line 2937 and [§283](https://he.wikisource.org/w/index.php?oldid=3108283)
at line 2638. The earlier editions contain pairs. Keep both editions when
reviewing deleted links and any apparent improvement in the totals.

## A local lookup with an external qualifier

[חוק הממשלה](https://he.wikisource.org/w/index.php?oldid=3005248) defines
the spaced alias `=חוק היסוד` on line 21 using the named Basic Law. Lines 44
and 48 use `לחוק־היסוד` with a maqaf. The baseline splitter reads no law
qualifier in either link and tries body §§26 and 40 locally. The [recorded
inputs](../Gen/shard-20.lean#L14) preserve both decisions.

The experimental decoder checks for a unique preceding definition. On this
sample it recovers the law's name but still cannot select its page. The
[catalog revision](https://he.wikisource.org/w/index.php?oldid=3102964)
is outside the sample. The [encoded candidate](../Gen/shard-52.lean#L14)
contains §26 and §40(א1). A wider replay also needs to check the preceding
`+` link to §22 on line 44, since it can inherit the next law. Keep all
three decisions open pending review.

In the [expanded 15-page replay](RECONCILE.md#observed-sample), the two
added instruments resolve these candidates. The existing forward link
lands on §22 of [the ordinance](https://he.wikisource.org/w/index.php?oldid=2969076).
The experimental rule selects the Government Basic Law for §§22, 26 and 40.
Both targets have a §22. This change illustrates why a successful structural
match still needs contextual review.

## The health insurance law

[חוק ביטוח בריאות ממלכתי](https://he.wikisource.org/w/index.php?oldid=3081404)
contains two distinct lookup problems.

* Line 1002 immediately follows the second schedule heading. Its unqualified
  §7(א) has a body candidate at lines 131–132 and a schedule candidate at
  1485–1486. Another schedule occurrence starts at 3122 without that label.
  Even a subdivision check leaves two candidates.
* Line 957 in §64 names a 1968 consolidated text. The [indexed National
  Insurance Law](https://he.wikisource.org/w/index.php?oldid=3103918)
  has 1995 in its title at line 1. Line 12 explicitly mentions the earlier
  1968 edition. Preserve the year conflict until the historical text and
  incorporation history have been checked.

## Why 809 classifications can produce 811 ambiguous rows

The [CSV](../results/ambiguous-sections.csv) contains two pairs of range
endpoints at the same source positions. Inspection of the pinned markup and
a sample decoder replay give each pair a single parent link.

| Revision | Line | Marked links and output |
|---|---|---|
| [Workplace facilities regulations](https://he.wikisource.org/w/index.php?oldid=3085537) | 64 | One link `תקנות 2 עד 8` yields rows for 2 and 8. |
| [Taxi fare order](https://he.wikisource.org/w/index.php?oldid=2930749) | 87 | The first link names 2. A second link `ו-4 עד 6` yields rows for 4 and 6. |
| [Legal Aid Law](https://he.wikisource.org/w/index.php?oldid=3087093) | 128 | Two separate `וסעיף 3` links yield identical rows. Both occurrences count. |

These two expansions account for the numerical difference, one extra row
each. The sample cannot certify every parent link in the full corpus.

## Credit data regulations

The [regulations](https://he.wikisource.org/w/index.php?oldid=2933113)
define the alias `=החוק` at line 7. Their editorial note at line 9 discusses
repeal alongside a transition for stored records. The [2002 law](https://he.wikisource.org/w/index.php?oldid=2934604)
carries registry ID 2001409 at line 3 and a repeal note at line 7. The
[published pair](../results/not-in-force-refs.csv#L2) records target
status בטל. The citing regulations lack a parsed registry ID, so the citing
status is unknown in that join. Neither note supplies a registry snapshot date.

Three explicit names and 40 uses of shorthand produce 43 external title
lookups on 36 lines. Their ordered sites agree with [all 43 target entries
at title index 239](../Gen/shard-18.lean#L122). A separate 46 section lookups
include forward references that share a single named law. For example, the
13 preceding links on line 7 inherit the target of link 14.

Each item below identifies the one-based anchor position among all marked
links on its source line, including links to other laws. Multiple positions
on one line are listed in order. Only line 7 has a distinct raw target
(`=החוק`). The other 42 links use the displayed wording directly.
The table records the context to inspect for each citation. No finding has
received human approval.

| Line | Site | Link numbers | Citation context |
|---|---|---|---|
| 7 | `front` | 14 | לחוק שירות נתוני אשראי, התשס"ב-2002 |
| 9 | `front` | 1 | חוק שירות נתוני אשראי, התשס"ב-2002 |
| 154 | `body:13` | 1, 4 | סעיף 31(ז) לחוק · סעיף 31 לחוק |
| 168 | `body:16` | 1, 2 | בסעיף 16(א)(4) לחוק · בסעיף 16(א)(5) לחוק |
| 179 | `body:17` | 1 | סעיף 16(א)(4) לחוק |
| 188 | `body:18` | 1 | סעיף 16(א)(5) לחוק |
| 206 | `body:21` | 1 | סעיף 16(א)(6) לחוק |
| 264 | `body:26` | 2 | החוק |
| 293 | `body:32` | 1 | סעיף 18(ב)(2) לחוק |
| 324 | `body:38` | 1 | החוק |
| 386 | `body:43א` | 1 | בסעיף 28 לחוק |
| 388 | `body:43א` | 1 | החוק |
| 390 | `body:43א` | 1, 2 | בסעיף 31 לחוק · סעיף 31(ו) לחוק |
| 391 | `body:43א` | 1 | סעיף 25 לחוק |
| 392 | `body:43א` | 1 | סעיף 30 לחוק |
| 399 | `body:45` | 1 | סעיף 16 לחוק |
| 400 | `body:45` | 1 | סעיף 16 לחוק |
| 405 | `body:46` | 1 | סעיף 28(א) לחוק |
| 408 | `body:47` | 1 | סעיף 28 לחוק |
| 410 | `body:48` | 1 | החוק |
| 411 | `body:48` | 1, 3 | החוק · ו-29 לחוק |
| 440 | `body:52` | 1 | סעיף 30 לחוק |
| 487 | `body:58א` | 1 | בסעיף 31(ז) לחוק |
| 488 | `body:58א` | 3 | ו-31 לחוק |
| 494 | `body:59` | 1, 2 | בסעיף 31(ו) או (ז) לחוק · סעיף 31 לחוק |
| 509 | `body:61` | 1 | סעיף 31(ד) לחוק |
| 510 | `body:61` | 1 | סעיף 31 לחוק |
| 523 | `body:62` | 1 | סעיף 28 לחוק |
| 557 | `body:65` | 1 | סעיף 9 לחוק |
| 626 | `body:75` | 1 | בחוק |
| 684 | `body:87` | 1 | החוק |
| 685 | `body:87` | 1, 2 | החוק · החוק |
| 692 | `body:88` | 1 | סעיף 32 לחוק |
| 722 | `body:93` | 1 | סעיף 48 לחוק |
| 747 | `body:98` | 2, 3 | בחוק · החוק |
| 767 | `sch3:` | 1 | סעיף 48 לחוק שירות נתוני אשראי, התשס"ב-2002 |
