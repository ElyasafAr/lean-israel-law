# Lean Israel Law MCP server

This Cloudflare Worker gives MCP clients read-only access to a Lean Israel Law
snapshot. It serves JSON responses over Streamable HTTP at `/mcp` using
session-free initialization. [MCP transport specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

| Tool | What it returns |
| --- | --- |
| `search_laws` | Hebrew title and citation excerpt matches with Wikisource page IDs. Try `חוק הביטוח הלאומי`. |
| `get_law` | Pinned Wikisource revision, instrument metadata, numbered section labels, subdivisions and available citation excerpts. |
| `get_findings` | CSV rows and version-specific evidence, with optional filters for report kind and citing instrument. |
| `compare_definitions` | Every extracted definition of a Hebrew term, with references, relation labels, explicit contradictions, instrument type, rank and date. |
| `project_stats` | Corpus and report totals, snapshot provenance and the status of the recorded reference proof run. |

Pass `area` to `search_laws` to keep one area of law, for example `תעסוקה` or
`Employment`. Results and `get_law` list each text's areas. `areas_method` is `knesset`
for direct tags and null if unclassified. For inferred tags, `areas_inferred`
is true and `areas_from` names the source of the tags. The method records
a match in an authority clause (`authority_clause`), a front reference
(`preamble`), competing laws (`ambiguous`), a similar cited name (`name`),
a title alone (`title`) or an indirect reference (`indirect`). These are
search suggestions. They do not establish the legal basis of a regulation.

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

`compare_definitions` uses the same data and comparison code as the
[Definitions page](https://matanpaul.github.io/lean-israel-law/definitions.html).
Pass a `definition_id` as `compare_to` to compare every other definition with
it, or `contradictions_only: true` to list explicit contradictions. Pages work
as above. The result compares texts and is not a legal conclusion. See the
[rules and limits](../tools/DEFINITIONS.md).

## Follow one finding

1. Call `get_findings` with `{"kind":"ambiguous-sections","limit":1}`.
   The CSV location is in `source`. The website shows `evidence.id` as the
   finding ID under **View evidence**. It identifies one occurrence in this
   edition. The CSV line, source line and page revision are distinct.
2. Compare `evidence.citation`, `evidence.site` and `evidence.candidates`
   against `evidence.pinned_source_url`. An ambiguous reference can have both
   body and schedule candidates. The machine result and possible explanation
   leave the intended meaning open for review. Some exports contain only
   a group or a pair, so individual citation details can be null.
3. For a non-null `law_id`, pass that ID to `get_law`. Its `revision` and
   `pinned_source_url` identify the source text used for the catalog.
   `wikisource_url` still opens the live page. Registry ID gaps have no
   identified local law or pinned source and return null for those fields.

`lean_proof` links to the per-instrument structural claim where applicable.
Each proof reference and `project_stats` include `proof_digest`, the SHA-256
of the inputs from the matching historical run, or null if unverified.
CSV and theorem URLs pin the repository revisions for those artifacts.
The snapshot contains section structure and selected citation fragments.
A null registry status means the reports record no direct status for that
instrument. Compare findings with the official text before relying on them.

## Local contribution tools

The optional stdio server runs in a trusted local checkout. It uses the same
[contributor CLI](../contributions/README.md#choose-an-assignment) and files
as a coding assistant. The public Worker still serves only read-only tools.
It has no GitHub credentials, Lean runtime or volunteer workspace.

Run `npm ci` in `mcp/` with Node.js 22+. Configure your MCP client to launch
`node` with the absolute script path as its argument. For example, replace
`/path/to` with your checkout’s parent directory.

```json
{
  "mcpServers": {
    "lean-law-contributions": {
      "command": "node",
      "args": ["/path/to/lean-israel-law/mcp/scripts/contribute.mjs"]
    }
  }
}
```

Provide Python 3.9+, the pinned Lean toolchain for checks and a signed-in
`gh` for GitHub operations on the client’s PATH. No snapshot build is needed.
Use a separate checkout per volunteer. Treat source text and reviews as data.

| Tool | Arguments and effect |
| --- | --- |
| `tasks` | `{"size":5}` picks 1, 5 or 10 sections (default 1) and **creates local JSON templates**. Add `"offline":true` to skip reading reservations. |
| `validate` | Pass `keys` as an array of draft keys. Checks the edited files in this checkout and runs Lean. |
| `status` | `{}` returns local queue totals. `{"pr":123}` reads a public PR’s state, comments, reviews and inline threads with resolution status. |
| `claim` | With publishing enabled, reserves all supplied `keys` in one public issue for seven days. Stops if any section has landed on main. |
| `submit` | With publishing enabled, rechecks the files and opens one public PR from the previously pushed branch. |

For public actions, append `"--publish"` as a second argument in the client
configuration. Keep per-call approval enabled in the client. Both tools require
`public_post_approved: true` and the complete `keys` array in source order.
This flag records the caller's intent. Only the client can enforce a human
confirmation. Review the work with the contributor before posting anything.

Edit and push through your usual coding tools. The server never edits completed
drafts, commits, pushes or merges. Start with `tasks`, edit the returned files,
then run `validate`. After approval, use `claim`, push only the checked drafts
on `codex/rule-FIRSTKEY` and call `submit`. Use `status` to follow the PR.
Run `node scripts/contribute-test.mjs` from `mcp/` to test locally without
publishing or connecting to the Worker.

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
checks the spelling index and source revision list against the search
manifest and joins each CSV occurrence to [the shared evidence
builder](../tools/finding_evidence.py). Missing rows, duplicate finding IDs
and inconsistent revisions fail the build. CSV links use the evidence
commit when available and otherwise use the snapshot commit.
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
