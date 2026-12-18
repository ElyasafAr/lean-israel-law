# Supreme Court pilot for lean-israel-law

From the root of a checkout containing this pilot, use Python 3.11+ and DuckDB 2.0.1. The [law snapshot](https://github.com/matanpaul/lean-israel-law/blob/ec8f760a740a6839ea5c9ccefb75ed56f0bd04d8/blocks/validation/2073986.json) comes from the base revision. Run in the ignored build directory to keep the archive and output out of Git.

    mkdir -p build/supreme-court
    cd build/supreme-court

    python -m pip install duckdb==2.0.1
    curl -fL https://huggingface.co/datasets/LevMuchnik/SupremeCourtOfIsrael/resolve/ebbea2b23eb80748f7efb7a688286fc03ee17f23/cases_all.parquet -o cases.parquet
    python ../../tools/spikes/supreme-court/probe.py cases.parquet ../..

The 2022 snapshot has 751,194 rows. Of these 84,339 carry the judgment label before deduplication. Across all types there are 733,617 distinct non-null document hashes. Preserve the docket associations separately from the text. Check the source terms before redistribution. This package omits the corpus.

The pilot matches HCJ 5555/18 to blocks/validation/2073986.json. It separates 24 decisions from one judgment, then finds 15 docket labels sharing that judgment hash. The printed date is July 8, 2021. VerdictDt is July 7 at 21:00, consistent with UTC if local midnight was intended. meta_verdict_dt is missing. Keep the raw fields and check against the signed text. Across the archive 115 parseable metadata dates precede the docket year.

results.json records 57 direct singular section mentions covering seven sections. Offsets use Python Unicode indices into the original text field, end exclusive. The pattern misses lists and indirect references. It also captures litigants' arguments and dissent. Before surfacing a legal interpretation, review the speaker, disposition, paragraph and relevant statutory edition. Keep citations separate from Lean propositions. The dataset leaves a gap after 2022 until any rolling FTP coverage begins.

## Open questions for review

1. What can we publish under the archive and judiciary terms? Start with docket references and section numbers. Who handles corrections or removal requests, including copies in Git history?
2. Which source can fill the gap between the 2022 snapshot and the first FTP sync? How can we detect missing days or withdrawals once the rolling window expires?
3. Should a shared document hash group dockets automatically? How should a corrected judgment with a new hash relate to the original?
4. How do we resolve discrepancies between the printed date and the timestamps when selecting the statute edition in force?
5. What evidence should reviewers record to distinguish majority reasoning from a quotation, a party’s argument or a dissent? Should a judge and paragraph be required before a link appears on a law page?
6. When should a reviewed interpretation trigger a review of an existing Lean rule? Who approves any resulting change?

## Reproduction check

Before writing results, the script checks the archive totals, the lead docket’s record types, the printed date, the page count, the linked dockets and the citation spans. These checks run even with `python -O`. The expected counts by section are 1 (18), 3 (1), 4 (18), 6 (4), 7 (14), 10 (1) and 11 (1). This single example cannot establish precision or recall for other judgments. Keep cases.parquet and results.json local.

Two SHA-256 fingerprints pin the sorted docket labels and the ordered list of `[section, subsection, start, end]` tuples from this archive. Both use compact ASCII-escaped JSON. A change in either fingerprint needs review against the source text even if all counts still match.

Run the offline regression tests from the repository root without downloading the archive or installing DuckDB.

    python -m unittest discover -s tools -p 'test_supreme_court_probe.py' -v
