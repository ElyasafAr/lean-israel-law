# Lean Israel Law MCP server

This Cloudflare Worker gives MCP clients read-only access to a Lean Israel Law
snapshot. It serves JSON responses over Streamable HTTP at `/mcp` using
session-free initialization. [MCP transport specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

| Tool | What it returns |
| --- | --- |
| `search_laws` | Hebrew title and citation excerpt matches with Wikisource page IDs. Try `חוק הביטוח הלאומי`. |
| `get_law` | Instrument metadata, numbered section labels, subdivisions and available citation excerpts. |
| `get_findings` | Rows from nine upstream reports, with optional filters for report kind and citing instrument. |
| `project_stats` | Corpus and report totals, snapshot provenance and the status of the recorded reference proof run. |

`search_laws` uses the same [corpus-derived spelling index](../tools/hebrew_spelling.py)
as the website. Exact titles rank first, followed by spelling variants,
partial titles and citation excerpts. Pass `exact_spelling: true` to turn
off spelling expansion. Results retain the original Hebrew text.

For the first three tools, pass `next_offset` as `offset` with the same
query or filters to retrieve the next page. `null` marks the end. A
`get_findings` kind is the CSV filename stem in [results/](../results/).
The duplicate report covers all recorded categories. Each row in
`not-in-force-refs` represents a pair of instruments and carries a
`references` count. Each finding includes an `interpretation` with Hebrew
and English labels, method, limitations and CSV units in that order within
each language pair. Title rows count individual citations. The legacy
coverage filename denotes an unmatched registry ID. Page availability and
the registry date remain unknown.

The snapshot contains section structure and selected citation fragments from
the reports. Wikisource links open the live pages for the text and revision
history. CSV and theorem links pin the repository snapshot. An instrument's
registry status is available where the reports record it directly. A
`null` status means the MCP snapshot has no direct status for the instrument.
Check findings against the official text before relying on them.

## Run locally

Use Git, Python 3.9 or later, and Node.js 22 or later. From this directory
in a Git checkout, run the following.

```sh
npm ci
npm run build:data
npm run check
npm run dev -- --port 8794
```

In another terminal, run `npm test` from this directory. Point a local
Streamable HTTP client at `http://127.0.0.1:8794/mcp`.

The data build reads the committed `results/`, `docs/data/`,
`IlLaw/Index.lean` and `Gen/` inputs. It checks the catalog, report counts,
Lean definitions and recorded proof inputs, then writes `mcp/assets/`. It
checks the spelling index against its manifest and uses the last commit
that changed the snapshot inputs for the source links.
The build works offline and requires no Lean installation. The proof flag
reports whether the recorded run matches the checked-in inputs. To refresh
the assets, check out the desired corpus revision, rerun `npm run build:data`
and restart Wrangler.

## Optional hosting

The maintainer can deploy this Worker from `mcp/` after running
`npm ci`, `npm run build:data` and `npm run check`. Set the non-secret
`vars.MCP_HOST` value in the deployment's Wrangler configuration to the
public hostname, such as `mcp.example.org`, and use the project's
Cloudflare account to deploy with Wrangler. Supply the resulting HTTPS URL
ending in `/mcp` to server-to-server MCP clients. [Cloudflare deployment documentation](https://developers.cloudflare.com/workers/wrangler/commands/)

The endpoint is public and unauthenticated. It rejects requests carrying a
browser `Origin` and accepts only the configured Host, or loopback hosts
when `MCP_HOST` is unset. Keep `run_worker_first` enabled so the Worker
handles direct asset paths. Verify CPU usage for broad Hebrew searches on
the chosen plan before advertising a public endpoint. [Cloudflare Workers limits](https://developers.cloudflare.com/workers/platform/limits/)

## Attribution and licences

Lean Israel Law is by Matan-Paul Shetrit. Legislative data comes from the
Hebrew Wikisource open law book and its contributors. Registry information
comes from the Knesset national legislation database. The MCP repackages
and indexes the legislative data under CC BY-SA 4.0. The project's MCP
source is under MIT. See the source credits and keep the third-party
licence notices with any redistributed Worker bundle. [Project notice](../NOTICE.md) ·
[MIT licence](../LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.txt)
