# Private judgment discovery

[Automatic interpretations and correction replay](AUTOMATIC.md) covers the AI review, verified examples and the ten-case local test.

The [local discovery screen](http://127.0.0.1:8796/legal?track=link&section=R2962156L47&lang=he&discover=1&cites=%D7%A2%22%D7%90%202643%2F97) is available when the index exists. Open another encoded section and choose **איתור פסקי דין המזכירים את הסעיף**. The service reads candidates separately from approved court sources and opinions. No judgment enters the statute model or the public site through this path.

## Access routes

* The supplied version 2.4.20 software-house specification, pages 6 and 8–14, describes an identified case and a represented-party authorization model. A document ID enables a subsequent authorized retrieval. The law and clause tables on pages 20–21 are reference data. They do not supply a judgments-by-section search. Keep cancellation metadata separate from judicial treatment. Never ingest a law firm's private case responses into this collection.
* [The Courts Administration, paragraphs 11–15](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/info_268/he/info268.pdf#page=3) describes a rolling 30-day FTP service for published decisions. [Paragraphs 5–7 of the follow-up](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/info_269/he/info269.pdf#page=2) discuss access and cost. Obtain the current [undertaking](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/info_268/he/att268.pdf) and review access, removal, privacy, attribution and reuse obligations before activation. [Draft inquiry](ACCESS-HE.txt). No request has been sent by this implementation.
* The [historical Supreme Court archive](https://huggingface.co/datasets/LevMuchnik/SupremeCourtOfIsrael) is a third-party research snapshot. The [project pilot](../tools/spikes/supreme-court/README.md) pins the revision and records format caveats. Do not conflate it with a complete, current or officially cleared publication feed.

## Local reproduction

Run from the repository root. Use Python 3.11+ with DuckDB for the archive import and the existing local MLX environment for the optional batch pass. The command below assumes the archive from the pilot is in the private directory.

```sh
python -m intake.discovery --archive .intake-state/discovery/cases.parquet
HF_HUB_OFFLINE=1 .intake-state/gantz-mlx/bin/python -B -m intake.discovery --batch --section R2962156L47 --cites 'ע"א 2643/97' --assess 40
python3 -B -m intake.legal_local
```

The importer selects Hebrew judgment rows, filters unusable docket metadata, groups by source document hash, and looks for direct singular section references with an explicit law title. It excludes numbered schedules, ambiguous section labels and indirect matches. Short names and multi-section lists can be missed. Homonyms, abbreviated titles and different versions can still produce false links. Dates are tentative readings near the end of the text checked against timestamps. Check the signed document. Only a known earlier date permits treatment classification.

A match records the exact source window and Unicode character offset. The matching algorithm limits the docket list to 50 references near the section, prioritizing those in the case library. For known cases it also extracts a separate window around the first citation and, where available, a later named reference. The model proposes the role of the section and possible treatment of earlier decisions. A reported position can differ from the final reasoning. Review attribution, final disposition and legal effect independently. The UI is read-only. Screening saves no opinion and changes no approved relationship.

## Connecting the rolling publication service

Actual connection details, secure transport, file names, document formats and correction signals must come from the provider. No live FTP client or timer is enabled. The implemented input boundary is a **project-specific** UTF-8 JSON Lines file, not a claim about the provider's schema. Once access terms permit processing, map only public, cleared records from the authorized transfer into this format. Preserve the authority's stable publication ID. The withdrawal ID must match the original ID.

```json
{"id":"sample-1","status":"published","court":"בית משפט לדוגמה","case":"ע״א 555/21","date":"2021-05-03","kind":"judgment","text":"דוגמה בלבד לפי סעיף 9 לחוק המקרקעין"}
{"id":"sample-1","status":"withdrawn"}
```

```sh
HF_HUB_OFFLINE=1 .intake-state/gantz-mlx/bin/python -B -m intake.discovery --publications /private/path/to/cleared.jsonl --batch --assess 50
```

The second command supports incremental screening across sections without a lawyer. Repeated identical records are safe to replay. Replacing a record invalidates its AI result. A withdrawal removes its active hits, citation windows and metadata, leaving an ID tombstone against reimport. The importer rejects unrecognized fields and nonpublic statuses. It relies on the upstream clearance decision. No automatic clearance is performed. Disappearance from the rolling window is not a withdrawal signal.

Before scheduling a sync, verify receipt of corrections and withdrawal notices separately, handle missed publication days, and arrange immediate removal from upstream files, private archives, caches and backups. Deleting one indexed source does not purge other copies. Follow the undertaking's notification and destruction instructions if nonpublic material is encountered. Keep all documents, credentials and intermediate exports outside Git and public deployments.
