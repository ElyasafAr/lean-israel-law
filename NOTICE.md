# Sources and licences

## Software

The project's own code and documentation are covered by the
[MIT licence](LICENSE). This includes the hand-written Lean modules,
Python tools, scripts, website code and MCP server source. The MCP bundle
includes dependencies covered by its
[third-party notices](mcp/THIRD_PARTY_NOTICES.txt).

## Legislative data

The editors of the [open law book on Hebrew Wikisource](https://he.wikisource.org/wiki/ספר_החוקים_הפתוח)
maintain the source markup. We thank [OpenLawIL](https://olaw.org.il/) for
feedback on interpreting links and parallel texts. The optional
[OpenLawIL audit](tools/OPENLAW.md) reads a separate export of related
Wikisource markup. That archive is excluded from this distribution. Lean Israel Law extracts section structure,
indexes titles, decodes links and tabulates potential citation problems.
We share the resulting corpus in [the title index](IlLaw/Index.lean),
[generated Lean files](Gen/), [reports](results/) and
[site data](docs/data/) under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The MCP server repackages and indexes portions of the same corpus under
the same licence.

Registry names, identifiers, status and direct subject tags come from the
[Knesset national legislation database](https://main.knesset.gov.il/apps/legislation/main/laws).
This project infers additional search tags from Wikisource references and titles.
The [calculators](https://matanpaul.github.io/lean-israel-law/rules.html)
link to rate tables from the National Insurance Institute and the Israel
Tax Authority. The [pension model notes](blocks/old-age-pension.md)
record the draft's sources and assumptions.

The search index derives from the same Wikisource texts. Bill impact
reports compare the Git revisions identified in each report from
[Live Knesset](https://github.com/sefer-hachukim/laws), which combines
Wikisource text with parliamentary records and proposed amendments.
Reports credit the source and share derived data under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Fonts and acknowledgements

The bundled [DM Sans](site-src/fonts/dm-sans-LICENSE.txt) and
[Rubik](site-src/fonts/rubik-LICENSE.txt) fonts include their SIL Open
Font License 1.1 notices.

[Lean Canadian Law](https://github.com/richardsondx/lean-canadian-law)
and [lean-us-law](https://github.com/lexifina/lean-us-law) inspired the
method. [IlLaw/Basic.lean](IlLaw/Basic.lean) follows the structure of
`CaLaw/Basic.lean`.

This independent project has no affiliation with the Knesset, the
Ministry of Justice, Wikimedia or the projects named above. It provides
research tools. Consult official publications before relying on a result.
