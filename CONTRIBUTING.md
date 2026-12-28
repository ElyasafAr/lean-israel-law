# Contributing to Lean Israel Law

## Use a volunteer workspace

[Open the workspace](https://volunteer-production-9d45eae4.up.railway.app/?lang=en) in a browser you control.
No invitation or GitHub account is required. Use the same browser when you return.
Pick one, five or ten related sections, confirm a reservation and submit the JSON.
The workspace runs Lean and shows feedback in **My submissions**. You can correct
one section at a time. The team handles GitHub and the review. See the
[preview and API guide](intake/README.md) for the optional service.

## Let a coding assistant do the setup

[Choose a task size](https://matanpaul.github.io/lean-israel-law/#contribute),
copy the prompt and paste it into your assistant. The default is five related sections in one PR.
Choose **1 or 10** for a different size. Your assistant will show you
each draft and the checks it ran. See the [CLI commands](contributions/README.md#choose-an-assignment).
GitHub posts are public. Only share a draft you are comfortable publishing.
Once you approve sharing, your assistant opens completed submissions that pass
the Lean check as **ready for review**. If checks are pending or you ask to keep
the work in draft, the pull request stays a draft. Human legal review is separate.
See the [volunteer workflow](AGENTS.md) for the instructions your assistant uses.

## Homepage credit

The homepage links public GitHub usernames to their merged pull requests.
To opt out, ask a maintainer to label the PR `no-homepage-credit`.
Maintainers can label before or after merging. Issue-based volunteer credit
continues to follow each reviewer's explicit choice.

The browser requests the 100 most recently updated closed PRs targeting main
from GitHub without credentials. It shows up to eight recent external human
authors and four links each. A tab caches the filtered list for 15 minutes.
If GitHub is unavailable, visitors can still open the complete PR history.
A merged draft does not imply that its legal interpretation was validated.

## Report a finding or review a rule

[Open an issue](https://github.com/matanpaul/lean-israel-law/issues/new)
with the instrument, section, source link and revision or effective date.
For a reference, include the quoted words, what the decoder selected and
where you think the citation points. For a calculation, include the inputs,
expected arithmetic and the official table. Use fictional examples.

The [old-age pension notes](blocks/old-age-pension.md) list the questions
that need human review. To propose another model, start from the
[rules template](blocks/TEMPLATE.md). Record eligibility assumptions,
excluded cases, rounding, effective dates and test cases at each boundary.

## Edit the README or site

Run commands from the repository root. Python 3.9+ is sufficient for
documentation changes. Edit [the template](tools/README.template.md).
The generated README gets its numbers from [counts.json](results/counts.json).

```sh
python3 tools/make-site.py --readme-only
```

For site or calculator changes, install [elan](https://github.com/leanprover/elan).
The [toolchain file](lean-toolchain) selects Lean. Edit `site-src/` and
commit the generated `docs/` alongside it. GitHub Pages serves `docs/` on
`main`. The following commands use the checked-in data.

```sh
lake build IlLaw
python3 tools/make-site.py --ui-only
lake env lean docs/data/CalculatorChecks.lean
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Check Hebrew and English on [localhost](http://127.0.0.1:8000/),
including a narrow viewport. For a formula change, compare
[the Lean definitions](IlLaw/Rules.lean), [table exporter](tools/ExportRules.lean)
and [browser arithmetic](site-src/rules.js). Verify invalid input clears
the answer and that the steps, total and proof agree for valid inputs.

## Check the recorded reference proofs

`lake build IlLaw` checks the library, including the two rules modules.
The generated [reference proofs](Gen/) run separately. To check one
file after building the library, use `sh tools/check-shard.sh Gen/shard-07.lean`.
To replay every file, run `sh tools/build-all.sh 1`.

One file can use several GB of memory. Start with one job and increase
concurrency only if memory permits. The [proof log](results/build-log.txt)
identifies the source commit and the inputs that passed.

The runner reuses successes when the SHA-256 digest of the reference
modules, generated files, Lake configuration and toolchain still matches.
A fresh clone has no cached passes. The site compares the digest, every
filename and the completion status against the log. This comparison
identifies the recorded input files. Only Lean checks the proofs.

## Continuous integration

[CI](.github/workflows/ci.yml) runs on pushes and pull requests. It replays
the calculator statements, tests the decoder and proof log, and checks
that rebuilding the site leaves Git clean. The browser tests cover Hebrew
and English, input limits, proof text, accessibility and a deliberately
corrupted result. Run them locally with Node.js, npm and Google Chrome.

```sh
npm --prefix tools/browser ci --ignore-scripts
npm --prefix tools/browser test
```

The [reference proof workflow](.github/workflows/proofs.yml) runs on changes to
the decoder, Lean reference modules, generated files or proof tooling.
It can also be started manually. Sixteen workers each check one file at
a time. The final job compares the input digest and checks that each
file passed exactly once.

For a change to the Lean inputs, download the successful run's
`reference-proof-log` artifact. Copy its `build-log.txt` into `results/`
and rebuild the site. The fast checks flag a stale record until the new
one is committed. A successful local run of `tools/build-all.sh` produces
the same log format.

For a toolchain upgrade, run `lake update` before replaying the proofs.
Use a checkout with Git's original line endings because the fingerprint
includes file bytes. Check `python3 tools/finding_audit.py` against the
[baseline](tools/fixtures/finding-baseline.json). If only the proof record
changed, refresh its input and log hashes and the matching input hash in
the [recovery pins](tools/fixtures/recovered-sources.json). Keep the
original publication hashes intact. Run `python3 tools/finding_audit.py --check`
and commit the regenerated evidence pages with the proof log.

## Refresh the corpus

For the existing December edition, use the [offline recovery procedure](tools/RECOVERY.md)
before considering a new fetch. Preserve the archived registry and source
bytes, and verify a new proof record separately from the historical log.

Use a separate checkout for a new snapshot. The following commands
regenerate the index, all proof files, the reports, the website and README.
The fetcher downloads several hundred MB and reuses an existing Wikisource
dump. A new fetch can produce a different edition. The original dump and
registry responses stay outside Git.

```sh
(
  set -e
  python3 tools/fetch.py
  python3 tools/parse.py
  python3 tools/refs.py
  python3 tools/generate.py
  sh tools/build-all.sh 1 > build/proof-run.txt
  cp build/proof-run.txt results/build-log.txt
  python3 tools/checks.py
  python3 tools/make-site.py
  python3 -m unittest discover -s tools -p 'test_*.py'
)
```

Review the changed rows against the source revisions in
`source/wikisource/manifest.json`. A new edition, a change to reference
decoding and a change to Lean can each affect the results. Explain which
changed and include a small regression example.

## Areas of law

`tools/law_areas.json` is a snapshot of the Knesset's subject tags. To refresh it:

```sh
python3 tools/fetch.py --knesset
python3 tools/law_areas.py --refresh
python3 tools/make-site.py --ui-only
```

The refresh stops if the Knesset adds an area that has no English name yet.
Other texts can inherit subject tags as search suggestions. Each inferred
assignment records its match method. When several statutes compete, the
builder looks for one visible law name in the opening grant of authority,
excluding editorial notes and approval clauses. Joint grants stay ambiguous.

After a Wikisource update, run `python3 tools/law_areas.py --refresh-clauses`
with the source pages and matching search manifest, then rebuild the site.
`tools/law_area_clauses.json` maps the citing page ID to its revision and the
selected page ID. This keeps UI-only builds reproducible without raw pages.
Add a [regression test](tools/test_law_areas.py) for corrected matches.

## Hebrew search tests

A full search build regenerates `docs/data/search/spelling.json` from
the Wikisource redirect map, the catalog, the CSV reports and indexed
words. Run `python3 tools/search_index.py` with the same source snapshot
to refresh the index. The UI-only build verifies its digest and reuses it.

[The builder](tools/hebrew_spelling.py) looks for one internal י or ו
difference per word. A redirect has to match a catalog title, including
punctuation and numbers. Context evidence comes from distinct pairs of
neighboring indexed words. Duplicate passages alone cannot create a match.
For an unknown word the [search code](site-src/hebrew-spelling.js) considers
title and report words or tokens with at least ten occurrences. Rare observed
words close to these candidates are protected against automatic correction.

[The reviewed list](tools/hebrew_families.txt) covers spellings the learner
cannot establish, such as final ה/א, plural ים/ין, ט/ת in loanwords and
common י/ו variants. Only add spellings of the same word. After an edit run
`python3 tools/search_index.py --families`, which needs only committed files,
then rebuild the site. The command reports reviewed pairs already covered by
the learner and leaves them out of the extra file. Keep the stem if other
inflections still need it. An ending of `*` applies a verified stem, such as
נסיונ=ניסיונ, to its inflections with the same ending on both sides. Check
that no inflected short form is another word. A spelling the snapshot lacks
leads to the forms it has, and is never offered as a variant itself.
The result is in `families.json`, outside the search manifest, because
finding IDs include the manifest digest and reviews depend on those IDs.

An unseen word can also match through its ending (תה/טה/תא/טא, ה/א, ים/ין)
when one indexed word fits. Two observed words are never linked this way.
הפרטה and הפרתה differ only in that letter.

Test both directions, including prefixes, exact-title ranking and a nearby
word that must stay distinct. Run the browser and MCP tests when changing
the shared matcher. Citation decoding and the Lean title index use their
own resolution rules.

## Interpretation notes

- The [parser](tools/parse.py) reads marked links. Plain-text citations
  are outside its scope. A link can produce several lookups.
- The [decoder](tools/refs.py) treats the body, each schedule, form and
  annex as separate numbering contexts. The internal ID `schN` records
  encounter order. Use the source heading for the printed name.
  References from the body and references naming a law target its body
  by default. A simple, explicit schedule reference can select a uniquely
  identified schedule with numbered sections. Unknown or unsupported
  structural anchors stay outside section checks.
- Inside a schedule, an unqualified reference can resolve locally or to
  the body. When both contain the number, [the review file](results/ambiguous-sections.csv)
  records the two possible targets in `target_context`. These references
  are excluded from section and subdivision checks. A range can contribute
  two references from one link.
- The [generator](tools/generate.py) supplies the [Lean checks](IlLaw/Basic.lean)
  with a position for each decoded target. The section context and number
  must match there. Lean checks the supplied positions, while interpretation
  of the citation remains a decoder decision.
- The [Python checks](tools/checks.py) collect subdivisions across repeated
  occurrences of one number within its target context. Only the first
  cited subdivision label is tested, and a match at any depth counts.
  The duplicate report includes schedules and numbering restarts. The
  headline total counts repeats under one heading in the body.
- The registry covers primary legislation. It can lack a status for the
  citing instrument. The cited law's status is a separate field.

See [NOTICE.md](NOTICE.md) for source attribution and licences.

## Review one calculation

Open the [review center](https://matanpaul.github.io/lean-israel-law/review.html).
Choose one question. Read the official source for the applicable year and
write down the section, effective date and your independent result. Work with
fictional cases. For AI assistance, paste the supplied prompt in a new chat
before opening the model answer. Check each quotation yourself, repeat the
arithmetic and record the model used. An agent's answer alone cannot settle
a legal question.

Compare your result with the model. Use the form to prepare a GitHub issue,
check the draft and submit it. GitHub publishes your account name. Credit on
the site is optional. To work without JavaScript, use the same steps and
[open an issue](https://github.com/matanpaul/lean-israel-law/issues/new)
with the question, evidence, method and credit preference.

## Record an accepted contribution

Maintainers check the evidence in the issue. For a specialist question,
record the specialist's decision in the block notes before marking it resolved.
Append an entry to `accepted` in [blocks/reviews.json](blocks/reviews.json).
Use a positive GitHub issue number and the exact display name the reviewer
authorized. Use JSON null for `name` if they declined site credit. Omit private
details. This example illustrates the format only.

```json
{"issue":123,"task":"deferral","block":"pension","version":"2026-12-12.1","date":"2026-12-12","name":null,"ai":true,"resolved":false}
```

Use the task ID from the issue title after `review-`. The pension block
covers `pension`, `deferral`, `base`, `wage`, `rounding` and `currency`.
For `children`, `support` and `tax`, the block and task IDs match.
Set `ai` for AI-assisted work. A useful correction can earn credit while
the question remains open. Set `resolved` only after verifying the answer.
When the underlying rules or review assumptions change, bump the review
version and preserve old entries. Earlier reviews retain credit and leave
the new version open. Rebuild with `python3 tools/make-site.py --ui-only`
and commit the generated pages. Honor removal requests by clearing the name.

AI-only source checks use `"automated": true`, `"ai": true` and
`"resolved": false`. Credit the tool by name. This records evidence,
without implying that a person has reviewed or approved it. Keep a separate
record for the eventual human decision.

## Review an existing finding

Choose a [finding category](https://matanpaul.github.io/lean-israel-law/review.html#help).
Choose **View evidence** to locate the individual citation in a group. Copy
the finding ID, revision and CSV line. An unpinned page needs independent
source identification. Consult the [evidence guide](tools/FINDING_REVIEW.md)
for record format and version checks. Compare it with the official version for that date. Choose “Submit
evidence” in the row and complete the draft. State whether the citation is
intentional, the source or parser needs correction, or the evidence is inconclusive.

For an accepted finding contribution, use the same credit record with
`block` set to `findings`, `task` set to the report type from the URL and
`description` set to the review title in [Hebrew, English] order. Use the
snapshot date as the version. Leave `resolved` false. Attribution alone
does not change the counts generated from the corpus.

## Record a section review

Start in the [review center](https://matanpaul.github.io/lean-israel-law/review.html#new-law).
Choose a section, read the dated official publication and compare the linked
copy. Explain your own reading before comparing it with the Lean assumptions.
Use the prefilled issue to report omissions or counterexamples and identify any
AI assistance. Keep the revision key in the draft. For a worked example see
[Basic Law 2073986](blocks/nation-state.md).

Maintainers review evidence before merging a decision. Append one entry
per section to the law's `reviews` array under `blocks/validation/`.
Use the real issue number and the revision key from the reviewed draft.
For example, a fictional acceptance has this shape.

```json
{"section":"4","revision":"<64 hexadecimal characters from the draft>",
 "kind":"human","automated":false,"issue":123,"date":"2026-12-12",
 "decision":"accepted","evidence":"<source location and reviewer rationale>"}
```

Only include `publicCredit` with explicit consent. Use `reopen` to withdraw
acceptance for that revision. The latest reopening clears earlier decisions
for that section. Multiple reviewers count once. Preserve earlier entries.
The human gate relies on maintainer review of the linked evidence. Opening
an issue, claiming work or submitting AI output never grants approval.

For another law, use a JSON file named by registry ID. Match its title and
numbered section total to the catalog. List stable section IDs, bilingual
labels and questions. Omit `theorem` until a proof exists. Link the model
file and give each proof a unique qualified theorem name. Record AI
comparisons only after reading the pinned sources. Update the edition and
URLs together when the source changes, and revisit the comparison notes.
A change to either source, the edition, the section evidence or the linked
model file invalidates previous approvals. Model edits conservatively reopen
every section that references that file.

Run `python3 tools/make-site.py --ui-only` and commit the regenerated pages
with the records. The build derives the counts, replays proofs and checks
their axioms. CI independently rebuilds the pages and rejects stale output.
