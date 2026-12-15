# OpenLawIL source comparison

**Decision for this release — audit only.** Keep Hebrew Wikisource as the
public comparison baseline and the Knesset registry for status. OpenLawIL's
[format guide](https://olaw.org.il/SRC/source_desc.md) identifies Wikisource's
מקור pages as the current source of the annotated texts. Both providers
therefore share an editorial lineage. Agreement alone cannot independently
confirm a reading. No revisions are supplied with the export and the archive's
redistribution terms remain unverified. Leave downloaded bytes out of Git and
out of public artifacts.

## Isolated snapshots

Python 3.9+ and a maintained system **libarchive** with 7zip support are needed.
Use the system library on macOS or `libarchive13t64` on Ubuntu 24.04.
The adapter loads the library with Python's standard `ctypes` module. It
requires neither a 7z executable nor the upstream bot. Run from the repository
root. Only the first command accesses the provider.

```sh
python3 tools/openlaw_source.py fetch source/openlaw/run-01
python3 tools/openlaw_source.py replay source/openlaw/run-01
python3 -m unittest discover -s tools -p 'test_openlaw_source.py' -v
```

Choose a new directory for each fetch. Supply `--checksums pins.json` to
`fetch` to require exact SHA-256 digests for all three files, for example the
ones below. The [provider directory](https://olaw.org.il/SRC/) listed no
upstream checksum file on inspection. These values identify locally observed
bytes. A changed file will require a separate snapshot for comparison.

```json
{
  "source_desc.md": "213f580a498284634a250be76ccfcaea665a092fb4ec23060f6e236181208834",
  "source_list.tsv": "0e84ec3f1dca9acc9d9cc6fe3434bed5d9c15e760f2b6b892e37cca60d530357",
  "source_files.7z": "5078f7de3f36758db08e9e2609ea703c0efb5aed68b5f866f6122b23e79a8995"
}
```

The fetcher validates HTTP status, media type, size, structure and optional
pins in a private temporary directory. Its archive reader accepts flat UTF-8
text files only, rejects links and duplicate names including case and Unicode
collisions, and caps expansion at 15,000 files, 16 MiB each and 512 MiB in
total. It stores the unmodified bytes by digest without using provider names
as filesystem paths. A failure discards staging and leaves earlier snapshots
alone. A successful run atomically moves the staged directory into place.

`manifest.json` records the source URLs, UTC retrieval times, HTTP modification
dates, hashes, byte counts, adapter version and individual source records. The
snapshot ID hashes the sorted mapping of input names to content digests.
Keep an independent hash of the manifest when transferring it. Replay checks
the three local inputs, re-reads the archive, verifies the extracted files and
compares the reconstructed records. It cannot authenticate an untrusted
manifest. To inspect an exact line without executing or rendering the markup,
use `read_source(snapshot, record).decode("utf-8-sig").splitlines()[line - 1]`
after `replay(snapshot)`. Both functions are in [openlaw_source.py](openlaw_source.py).

## What was inspected

The [catalog](https://olaw.org.il/SRC/source_list.tsv) and
[archive](https://olaw.org.il/SRC/source_files.7z) were last modified on
14 December 2026 at 17:51 and 21:29 UTC respectively, according to HTTP.
Neither timestamp dates the law or identifies a Wikisource revision.
The snapshot fetched on 15 December UTC and successfully replayed offline
had ID `ea4fe1d7a1a1e594ca9c9ecf43aa833fd7d96e290d924a5a12b5455d55c3e95a`.

* The index called `index.tsv` in the guide is served separately as
  `source_list.tsv`. Each UTF-8 line has six tab-separated literal fields
  (`File Name`, `Type`, `Name`, `Other Names`, `Wikisource URL`, `Knesset URL`).
  Quotes are ordinary characters. Preserve the raw file and row number.
  Split older names at semicolons and treat them as candidates.
* All 6,210 catalog filenames were unique and present among 6,214 files in the
  archive. Four extra files have no catalog metadata. Preserve these with
  null titles and identifiers. Catalog rows lacking text remain unreadable.
  A filename can be truncated and a title can recur.
* The Wikisource URL points to a display page. Native IDs and revisions remain
  null. The Knesset URL contains a foreign `lawitemid` when known. There were
  4,962 blank registry links, two all-zero placeholders and nine distinct
  positive IDs used by multiple records. Keep each record and the raw URL.
* Two inspected samples confirm annotated source markup. In catalog row 933
  (חוק זכות יוצרים, registry ID 2000641), lines 220 and 224 introduce §29
  twice with `@` markers. A parenthesized commencement note appears at line
  225. In row 405 (חוק ביטוח בריאות ממלכתי, ID 2000111), schedule headings
  occur at lines 1001 and 1007 and a numbering annotation at line 1932.
  Row 649 (חוק הממשלה) has marked references at lines 44 and 48, including
  separate target and display fields. These observations apply only to the
  pinned export. Do not project them onto the December 1 baseline.

## Parser and attribution

The [public GitLab project](https://git.org.il/resource-il/openlaw-bot)
exposed default branch `master` at
[6c1dcf8a](https://git.org.il/resource-il/openlaw-bot/-/tree/6c1dcf8a2bcb997777ec0e54d894c47a847b7ac7).
Its tree contains `SyntaxLaw.pm`, `SyntaxWiki.pm`, `SyntaxHTML.pm`,
`scripts/code-test.sh`, `scripts/container-test.sh` and `scripts/fixtures/`.
The [MIT licence](https://git.org.il/resource-il/openlaw-bot/-/blob/6c1dcf8a2bcb997777ec0e54d894c47a847b7ac7/LICENSE)
concerns the software. No bot code was imported or executed. Compare outputs
on pinned samples before considering parser reuse. Verify the maintained
destination and data terms before any migration.

The small [fixture](../tests/fixtures/openlaw/) contains only invented text.
Its two-file 7z archive exercises exact line endings, a marked link and a
schedule heading. Its three-row catalog includes a deliberately absent file.
Tests replay the synthetic snapshot offline and exercise rejection paths.

## Crosswalk and page checks

```sh
python3 tools/compare_sources.py source/openlaw/run-01 --output build/openlaw-comparison.json
python3 tools/test_compare_sources.py
python3 tools/registry_pages.py > build/registry-probes.json
```

The first command verifies the archive and writes the full local report.
The second writes a synthetic CI example at `build/openlaw-sample.json`.
The last command is a separate network check of current titles, redirects
and IDs. See the [12 registry probes](REGISTRY_PAGES.md). The pinned
comparison leaves live page existence unknown without a dated probe.

The public catalog and provider row arrays use zero-based positions. Each
provider record retains its original metadata, normalized search keys,
registry hits and possible name matches. Shared registry IDs on either
side require review. Disjoint identifiers and title evidence are conflicts.
Title-only hits remain candidates even when unique. A record without
readable source bytes stays in the comparison. Public records with neither
an ID nor a title hit have their own rows.

| Observed class | Rows |
|---|---:|
| Unique registry match | 1,218 |
| Title or alias candidate | 4,806 |
| Ambiguous | 175 |
| Conflicting | 0 |
| OpenLawIL only | 15 |
| Unreadable | 0 |
| Wikisource only, separate unit | 32 |

The first six rows partition 6,214 archive records. The last counts public
pages with no candidate. One candidate can point to several of the 6,239
public pages. Five of the twelve active IDs absent from the local join
appear in this later export. This observation leaves the historical join
unchanged. The report reproduced byte for byte in two offline replays.
The local manifest SHA-256 was
`b56fc57fca0c8e044d003b413a3b971f2dc43ef0d236f5a158c491ee31d24f81`.
