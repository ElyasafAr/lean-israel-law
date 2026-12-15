# Follow-up on the twelve registry ID gaps

The [baseline export](../results/registry-in-force-without-text.csv) still has
twelve gaps. The [local title index](../docs/data/laws.json) comes from the
edition with latest revision 1 December 2026. A zero there means no positive ID.
On 15 December UTC, a separate [Wikisource API](https://he.wikisource.org/w/api.php)
probe found five matching IDs in source revisions dated 14 December. These
candidate matches leave the published counts intact.

| Registry ID | Candidate in local index | Live probe and pinned evidence |
|---|---|---|
| 2000822 | None under tested names | No hit |
| 2000863 | None under tested names | Display title פקודת החוק הפלילי redirected to [חוק העונשין](https://he.wikisource.org/w/index.php?oldid=3088518). No source hit for the requested title |
| 2001140 | ID 0 | [Source page](https://he.wikisource.org/w/index.php?oldid=3019662) without a parsed ID |
| 2001345 | None under tested names | No hit |
| 2001420 | ID 2001052 | [Source page](https://he.wikisource.org/w/index.php?oldid=3019828) has ID 2001052 and year 1981. Registry row specifies 1982 |
| 2222476 | None under tested names | No hit |
| 2244038 | ID 0 | [ID 0](https://he.wikisource.org/w/index.php?oldid=3019266) → [matching ID](https://he.wikisource.org/w/index.php?oldid=3108136) |
| 2245145 | ID 0 under חוק התקציב לשנת הכספים 2026 | [Source page](https://he.wikisource.org/w/index.php?oldid=3021099) without a parsed ID |
| 2245276 | ID 0 | [ID 0](https://he.wikisource.org/w/index.php?oldid=3077184) → [matching ID](https://he.wikisource.org/w/index.php?oldid=3108135) |
| 2245277 | ID 0 | [No ID](https://he.wikisource.org/w/index.php?oldid=3026370) → [matching ID](https://he.wikisource.org/w/index.php?oldid=3108131) |
| 2245278 | ID 0 | [No ID](https://he.wikisource.org/w/index.php?oldid=3025925) → [matching ID](https://he.wikisource.org/w/index.php?oldid=3108137) |
| 2245279 | ID 0 | [No ID](https://he.wikisource.org/w/index.php?oldid=3027047) → [matching ID](https://he.wikisource.org/w/index.php?oldid=3108133) |

Arrows compare selected revisions of the same page. For ID 2245279, the
[intervening revision](https://he.wikisource.org/w/index.php?oldid=3108130)
already carried the matching ID. The earlier IDs in all five pairs agree with
the revision vector in the [published manifest](../docs/data/search/manifest.json).

Run `python3 tools/registry_pages.py` from the repository root for a fresh
read-only check. It probes exact names and names before the first comma in
both the display and מקור namespaces, plus the spelling and budget variants
in `EXTRA`. The JSON output lists queries, redirects, pinned source revisions
and the first numeric מאגר marker outside HTML comments. A missing result
only rules out those title probes at retrieval time. Alternate names, a
redirect or a similar title require independent review. This comparison cannot
establish legal status or identify the exact revisions in the original dump.
