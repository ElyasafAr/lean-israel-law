# Replaying the December publication

The [published data](https://github.com/matanpaul/lean-israel-law/tree/cb7112ee6cb369fef24ffc7ab5467bc3281cd791/results)
and [recovered inputs](fixtures/recovered-sources.json) have separate
inventories. A clean replay at [5a08721](https://github.com/matanpaul/lean-israel-law/tree/5a0872124567154e2c2f1d3f641f1d875a905b41)
regenerated 6,239 instruments, 130,628 numbered section occurrences and
258,834 marked links. The index and 64 reference shards were byte-identical
to the publication. The [original proof log](https://github.com/matanpaul/lean-israel-law/blob/cb7112ee6cb369fef24ffc7ab5467bc3281cd791/results/build-log.txt)
and [historical replay](https://github.com/matanpaul/lean-israel-law/actions/runs/49465726230)
used the original toolchain.

The Lean 4.37.0 replay uses the same index and shards. The toolchain and
Lake manifest also enter the proof digest, so compare a fresh run with the
[current proof log](../results/build-log.txt). The audit and recovery
fixtures retain the original hashes under `publication_proof_record` and
`publication_proof_inputs_sha256`. The checks below use `proof_record` and
`proof_inputs_sha256` for the current checkout.

## Which edition was recovered?

The local XML archive matches the December 1 Hebrew Wikisource
[SHA-1](https://dumps.wikimedia.org/hewikisource/20261201/hewikisource-20261201-sha1sums.txt)
and [MD5](https://dumps.wikimedia.org/hewikisource/20261201/hewikisource-20261201-md5sums.txt)
lists. An offline extraction reproduced all 6,240 page files, the manifest
and 1,296,752 redirects byte for byte. Page 378134 was empty. The other
6,239 page IDs, titles and revisions align in order with the catalog and
search index. The latest page timestamp is 2026-12-01T12:00:21Z.

The local Knesset files and fetch record place the capture on December 10,
2026 between 08:00:15 and 08:00:53 UTC. The December 11 reporting checkout
used this same directory. Its four decoded build files agree byte for byte
with the replay. The original project commit predates the saved registry
files. There is no earlier digest proving that first download was identical.
The registry's official revision and as-of date remain unknown.

| Knesset table | Rows | Used by the report generator |
|---|---:|---|
| KNS_IsraelLaw | 2,024 | Yes |
| KNS_IsraelLawName | 2,180 | Yes |
| KNS_IsraelLawBinding | 375 | No |
| KNS_IsraelLawClassificiation | 2,919 | No |

The [recovery pins](fixtures/recovered-sources.json) identify the saved
bytes. SHA-256 of the registry inventory covers the sorted lines
`<hex digest>  <filename>\n` with two spaces. SHA-256 of the page inventory
covers each UTF-8 filename, a zero byte and the binary SHA-256 of the file
in manifest order. The raw data stays outside Git.

## Offline procedure

Restore the saved `source/wikisource/` and `source/knesset/` directories in
an isolated checkout. The former includes the dump saved as
`hewikisource-pages-articles.xml.bz2`, the manifest, redirects and pages.
The [dated dump](https://dumps.wikimedia.org/hewikisource/20261201/hewikisource-20261201-pages-articles.xml.bz2)
can reproduce the Wikisource portion. The registry needs the saved tables.
A new OData response or the moving latest dump can represent a different
edition. Use a separate checkout and retain the original copies.

```sh
set -e
python3 tools/verify_recovery.py
python3 tools/parse.py
python3 tools/refs.py
python3 tools/generate.py
git diff --exit-code -- Gen IlLaw/Index.lean
python3 tools/proof_inputs.py
sh tools/build-all.sh 1 > build/proof-run.txt
python3 tools/checks.py
python3 tools/make-site.py
python3 tools/verify_recovery.py --proof-log build/proof-run.txt
python3 tools/finding_audit.py --check
python3 tools/section_versions.py --source source/wikisource --check-publication --as-of 2026-12-01
python3 tools/link_trace.py --source source/wikisource --registry source/knesset/KNS_IsraelLaw.json --output build/A.jsonl
python3 tools/finding_evidence.py --trace build/A.jsonl --output build/trace-evidence.jsonl
python3 -m unittest discover -s tools -p 'test_*.py' -v
git diff --exit-code -- results docs Gen IlLaw/Index.lean
```

The local command starts with one Lean worker because large shards can
require several GB each. Alternatively, run the reference proof workflow
on the same revision after confirming that the regenerated files have no
diff. Save its separate `reference-proof-log/build-log.txt` artifact as
`build/proof-run.txt`. Check the run URL, revision and success on GitHub.
The verifier checks digest, names, multiplicity, completion markers and
the absence of cached passes. Log validation alone cannot authenticate
the runner. Keep the published proof log intact for an exact replay.

## Results and open cases

* All 7,331 rows in nine exports, counts, law catalog, results JSON and
  all 256 search buckets reproduced byte for byte. The 809 ambiguous links
  comprise 807 single-row parents and two range parents. See the
  [line-by-line examples](CASE_STUDIES.md).
* The section audit reconciled 970 repeated groups with 5,405 occurrences.
  At section scope, 24 groups had a later dated start, one a same-day
  start, eight a conditional or qualified start, eight a temporary marker
  and eight a documented numbering note. The other 921 lacked a recognized
  section marker. All 970 still needed review for a unique as-of witness.
* The opt-in decoder changed 23 links on the frozen publication. Thirteen
  explicit ranges gained 26 endpoint checks. Three Government Law links
  changed targets. Seven list items lost checked coverage under unresolved
  qualifiers. Review [the affected cases](RECONCILE.md#full-catalog-comparison)
  before considering any change to production behavior.
* A later source comparison is separate from this replay. The reported
  117 corrections still lack verified item-level evidence. Neither an edit
  count nor a change in the number of lookups establishes legal intent.
