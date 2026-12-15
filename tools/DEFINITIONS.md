# Comparing definitions

The [Definitions page](https://matanpaul.github.io/lean-israel-law/definitions.html)
and the MCP tool `compare_definitions` list every definition of a Hebrew term
that [definitions.py](definitions.py) found in the Wikisource pages. They show
whether a definition refers to another law, matches another definition or
differs from it. One definition can have several of these labels.

This is a comparison of texts. It is not a legal conclusion.

## Labels

| Label | Meaning | Example |
| --- | --- | --- |
| Defined by reference | The text adopts a definition from elsewhere | `מעסיק בפועל` in חוק שכר מינימום refers to section 1 of חוק העסקת עובדים על ידי קבלני כוח אדם |
| Reference with changes | The text adopts a definition and adds to it or limits it | `הסכם קיבוצי` in חוק דמי מחלה adds `לרבות צו הרחבה` |
| Same text | Only vowel points, dash style, spacing or the closing mark differ | `מזמין שירות` in חוק שעות עבודה ומנוחה and חוק עבודת הנוער |
| Same except spelling or punctuation | Spelling pairs come from the site's search index | `עובד במשכורת` in חוק דמי מחלה and חוק פיצויי פיטורים, one comma apart |
| Same except grammatical gender or number | See the first rule below | `כהגדרתו` and `כהגדרתה` with one target |
| Same through the reference | One text matches the definition that the other refers to | `עובד במשכורת` in חוק הודעה מוקדמת, through חוק פיצויי פיטורים, and חוק דמי מחלה |
| Same words that may point to a different provision | Equal words such as `בחוק זה` or `סעיף 2` can mean something else in each law | |
| May refer to it | The text cites this law, but the exact definition is not confirmed. The reference line explains why | `מאגר מידע` in תקנות הגנת הפרטיות cites section 7, and the law now defines it in sections 3 and 23 |
| Different text | None of the labels above applies | `מזמין שירות`: `מקבלן שירות` in חוק עבודת הנוער, `מקבלן` in חוק להגברת האכיפה |

Different text can still have the same meaning. Terms that contain the search
words, such as `עובד זר` for `עובד`, are listed as separate terms and are never
merged. שכר, שכיר and שוכר also stay separate.

## Rules of interpretation

**Gender and number.** Sections 5 and 6 of חוק הפרשנות, התשמ"א-1981 work in both
directions: masculine includes feminine, feminine includes masculine, and the
same holds for singular and plural. Recognized differences of this kind are not
reported as different text. The list of forms is short on purpose, so an
unlisted form can still appear as a difference. Instruments with a
gender-specific title, such as חוק עבודת נשים, carry a label. Some of their
provisions apply to both sexes, so the label asks for a check and excludes nobody.

**Harmony.** Definitions are read together unless they contradict each other
explicitly. This is a working principle of the tool. Section 2 of חוק הפרשנות
itself extends a definition only to regulations made under the same enactment,
and many definitions open with `בחוק זה`. Each result shows its stated scope.

**Explicit contradictions.** The tool reports only three kinds:

- different age limits or minimum ages in a short definition
- different numbers in an otherwise equal sentence. Calendar years and the
  numbers of sections, standards and other cited sources do not count. `22`,
  `22.00` and `22:00` are one time if any of the texts prints that place as a time
- one text that includes exactly what another excludes (`לרבות` and `למעט`)

Each one shows the values, the type of each instrument, its rank and its date.
Other contradictions can exist. A contradiction between two texts can also be
intended, because each definition applies within its own scope.

**Rank.** The type is read from the title.

1. Basic Law
2. Law or ordinance
3. Regulations, orders, rules and other executive acts
4. Internal procedures and guidelines, which do not have the force of law. If one
   contradicts a law, the guideline is incorrect.

Emergency regulations have rank 3, with a note that they can temporarily change
a law under section 39(c) of Basic Law: The Government. Military commander
legislation, the Mandatory defence regulations, agreements and unclear titles
have no rank. The tool does not decide between two texts of equal rank.

**Dates.** A commencement date stated in the text comes first. If the text gives
a rule without a single date, the year of publication appears with that rule.
Otherwise the year of publication is used. A Basic Law without a year in its
title shows its year of adoption. These dates belong to the instrument. An
amendment can have changed the definition later.

## References

References use the links in the Wikisource pages and the same
[decoder](refs.py) as the citation reports. The tool does not guess a target for
words without a link. A result states when a target is not identified, when the
cited year differs, and when the term was not found at the target.

A target is confirmed only if the citation leads to exactly one definition: the
only one in each cited section, or the only one in a law cited as a whole. A
schedule counts separately from the body. Otherwise the definitions found there
are candidates. They stay visible with a warning. The tool does not say that the
text refers to them, does not use them to call texts the same, and does not list
such a pair as a contradiction. These cases give candidates:

- the term is defined in the cited law, but not in the cited section
- the law or the section has several definitions of the term
- the text cites a chapter, part or schedule, or a place that was not decoded
- the cited year differs, or the text names an instrument other than the linked one

Sometimes the text names one instrument and the link leads to another. Section
25 of חוק הפרשנות reads a reference as including a provision that replaced the
cited one, so the link can be right. The result shows both names.

## Limits

- A definition must use the usual form: a term in quotation marks, then a dash,
  `כהגדרתו`, `לרבות` or similar words. Definitions written as ordinary prose are
  usually not detected. The manifest counts marked lines that could not be read.
- An empty result does not prove that a term is undefined. Its meaning can come
  from case law or ordinary use.
- Formulas appear as raw Wikisource markup. Long texts are shortened and say so.
- The text is the Wikisource edition of the site's snapshot, not an official version.

## Rebuild

With the matching [source pages](RECOVERY.md) in `source/wikisource/`:

```sh
python3 tools/definitions.py
python3 tools/definitions.py --term "עובד במשכורת"
python3 tools/make-site.py --ui-only
```

The files in `docs/data/definitions/` are separate from the search index and the
finding IDs. `--check` compares the catalog, the page revisions and the file
hashes. It does not read the source pages, so it cannot find an outdated
extraction. `--check-source` rebuilds everything from the pages and compares each
file. The site build stops if the files belong to another catalog or revision.
