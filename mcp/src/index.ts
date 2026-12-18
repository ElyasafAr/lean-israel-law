import {
  isJsonContentType, McpServer, parseJSONRPCMessage, preloadSchemas, readRequestBody,
  WebStandardStreamableHTTPServerTransport, type CallToolResult, type StandardSchemaWithJSON,
} from "@modelcontextprotocol/server";
import * as z from "zod/v4";
import { kinds, SnapshotData, type Assets, type Finding, type Proof, type Snapshot } from "./data";
import { findMatches, normalizeSearch } from "./search";
import { readDefinitions } from "./definitions";

preloadSchemas();

const protocolVersions = ["2025-11-25", "2025-06-18", "2025-03-26"];
const maxRequestBytes = 16 * 1024;
const repo = "https://github.com/matanpaul/lean-israel-law";
const revisionUrl = (snapshot: Snapshot, path: string, line?: number) =>
  `${repo}/blob/${snapshot.commit}/${path}${line ? "#L" + line : ""}`;
const csvUrl = (snapshot: Snapshot, kind: string, line: number) =>
  `${repo}/blob/${snapshot.csv_commit}/results/${kind}.csv#L${line}`;
const pinnedSource = (revision: number | null) =>
  revision === null ? null : `https://he.wikisource.org/w/index.php?oldid=${revision}`;
const wikisource = (title: string) =>
  "https://he.wikisource.org/wiki/" + encodeURIComponent(title.replaceAll(" ", "_"));

const attribution = {
  project: "Lean Israel Law",
  author: "Matan-Paul Shetrit",
  project_url: "https://matanpaul.github.io/lean-israel-law/",
  repository_url: repo,
  legislative_source: "The open law book on Hebrew Wikisource and its contributors",
  legislative_source_url: wikisource("ספר החוקים הפתוח"),
  registry_source_url: "https://main.knesset.gov.il/apps/legislation/main/laws",
  data_license: "CC BY-SA 4.0",
  data_license_url: "https://creativecommons.org/licenses/by-sa/4.0/",
  upstream_code_license: "MIT",
  changes: "Repackaged and indexed for MCP, with links to the snapshot's CSV rows and Lean theorems.",
};

const annotations = {
  readOnlyHint: true,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false,
};
const lawId = z.string().regex(/^[1-9][0-9]{0,11}$/).describe("Wikisource page ID from search_laws");
const offsetSchema = z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER).optional()
  .describe("Zero-based offset. Use next_offset from the preceding page.");
const searchInput = z.strictObject({
  query: z.string().trim().min(2).max(200).describe("Search phrase, for example חוק הביטוח הלאומי"),
  exact_spelling: z.boolean().optional().describe("Skip Hebrew spelling expansion. Defaults to false."),
  area: z.string().trim().min(2).max(100).optional()
    .describe("Keep only one area of law, in Hebrew or English, for example תעסוקה or Employment. An unknown name returns the full list."),
  offset: offsetSchema,
  limit: z.number().int().min(1).max(25).optional().describe("Default 10 instruments"),
});
const lawInput = z.strictObject({
  id: lawId,
  offset: offsetSchema,
  limit: z.number().int().min(1).max(50).optional().describe("Default 20 numbered sections"),
});
const findingsInput = z.strictObject({
  law_id: lawId.optional(),
  kind: z.enum(kinds).optional().describe("CSV filename stem. Omit to include all report kinds."),
  offset: offsetSchema,
  limit: z.number().int().min(1).max(30).optional().describe("Default 10 findings"),
});
const statsInput = z.strictObject({});
const definitionsInput = z.strictObject({
  term: z.string().trim().min(2).max(120).describe("Defined Hebrew term, for example עובד or מעסיק"),
  compare_to: z.number().int().nonnegative().optional()
    .describe("definition_id from an earlier result. Every other definition is then compared with it."),
  contradictions_only: z.boolean().optional().describe("Only definitions with an explicitly incompatible value. Defaults to false."),
  offset: offsetSchema,
  limit: z.number().int().min(1).max(25).optional().describe("Default 10 definitions"),
});

function proofRef(snapshot: Snapshot, [claim, path, line]: Proof) {
  return { claim, path, line, url: revisionUrl(snapshot, path, line), proof_digest: snapshot.proof_digest };
}

function reportRow(snapshot: Snapshot, [kind, law_id, line, fields, proof, evidence]: Finding) {
  return {
    kind, law_id, fields, interpretation: snapshot.finding_categories[kind],
    source: { path: `results/${kind}.csv`, line, url: csvUrl(snapshot, kind, line) },
    evidence: { ...evidence, pinned_source_url: pinnedSource(evidence.revision) },
    lean_proof: proof ? proofRef(snapshot, proof) : null,
  };
}

function areaNames(snapshot: Snapshot, areas: number[]) {
  return areas.map(index => ({ he: snapshot.areas[index][0], en: snapshot.areas[index][1] }));
}

function page(offset: number, length: number, total: number) {
  const next = offset + length;
  return { offset, total, next_offset: next < total ? next : null };
}

function createServer(data: SnapshotData) {
  const server = new McpServer({
    name: "lean-israel-law",
    title: "Lean Israel Law",
    version: "1.0.0",
  }, {
    supportedProtocolVersions: protocolVersions,
    capabilities: { tools: { listChanged: false } },
    instructions: "Read-only snapshot of Lean Israel Law by Matan-Paul Shetrit, with legislative data from Hebrew Wikisource and Knesset registry references. The data is CC BY-SA 4.0. Search in Hebrew and consult the linked sources when reviewing findings.",
  });

  function registerReadTool<Args>(
    name: string,
    config: { title: string; description: string; inputSchema: StandardSchemaWithJSON<unknown, Args> },
    read: (args: Args) => Promise<CallToolResult>,
  ) {
    server.registerTool(name, { ...config, annotations }, async (args: Args) => {
      try {
        return await read(args);
      } catch {
        return {
          content: [{ type: "text", text: "Snapshot data is temporarily unavailable." }],
          isError: true,
        };
      }
    });
  }

  function reply(snapshot: Snapshot, payload: Record<string, unknown>, isError = false) {
    const body = {
      ...payload,
      snapshot: { commit: snapshot.commit, latest_revision: snapshot.counts.latest_revision },
      attribution: {
        ...attribution,
        notice_url: revisionUrl(snapshot, "NOTICE.md"),
        upstream_code_license_url: revisionUrl(snapshot, "LICENSE"),
      },
    };
    return {
      content: [{ type: "text" as const, text: JSON.stringify(body) }],
      structuredContent: body,
      ...(isError && { isError: true }),
    };
  }

  const snapshotData = () => data.json<Snapshot>("snapshot.json");

  registerReadTool("search_laws", {
    title: "Search legislation / חיפוש חקיקה",
    description: "Inferred areas are search suggestions. Check areas_method for how they were assigned. Find instruments by Hebrew title or published citation excerpt. Searches normalized substrings with Hebrew spelling variants, ranks exact titles first, and returns Wikisource links. Set area to separate meanings, such as employment and tenancy. The snapshot supplies citation excerpts for search and section labels for browsing.",
    inputSchema: searchInput,
  }, async ({ query, exact_spelling = false, area, offset = 0, limit = 10 }) => {
    const needle = normalizeSearch(query);
    const snapshot = await snapshotData();
    if (needle.length < 2) return reply(snapshot, { error: "Enter at least two searchable characters." }, true);
    const wanted = area?.toLowerCase();
    const areaIndex = area ? snapshot.areas.findIndex(names => names.some(name => name.toLowerCase() === wanted)) : null;
    if (areaIndex === -1) {
      return reply(snapshot, { error: "Unknown area of law. Use one of these names.", areas: snapshot.areas.map(([he, en]) => ({ he, en })) }, true);
    }
    const [titles, excerpts] = await Promise.all([data.index("titles.bin"), data.index("excerpts.bin")]);
    const { items, total } = findMatches(titles, excerpts, needle, offset, limit, exact_spelling, areaIndex);
    return reply(snapshot, {
      query, exact_spelling, area: area ?? null, ...page(offset, items.length, total),
      laws: items.map(law => ({
        ...law, areas: areaNames(snapshot, law.areas), areas_inferred: law.areas_from !== null,
        wikisource_url: wikisource(law.title),
      })),
    });
  });

  registerReadTool("get_law", {
    title: "Read law structure / מבנה דבר חקיקה",
    description: "Read the pinned Wikisource revision, instrument metadata, numbered sections and subdivisions from Lean, and citation excerpts when available. Registry status is null when this snapshot lacks a direct status for the instrument.",
    inputSchema: lawInput,
  }, async ({ id, offset = 0, limit = 20 }) => {
    const [snapshot, law] = await Promise.all([snapshotData(), data.law(id)]);
    if (!law) return reply(snapshot, { error: "Unknown law ID. Use an ID from search_laws.", id }, true);
    const sections = law.sections.slice(offset, offset + limit).map(([context, label, subdivisions, excerpts]) => ({
      context, label, subdivisions,
      citation_excerpts: (excerpts ?? []).map(([field, text]) => ({ field, text })),
    }));
    const status = law.registry_status;
    return reply(snapshot, {
      id, title: law.title, display_title: law.display_title, wikisource_url: wikisource(law.title),
      revision: law.revision, pinned_source_url: pinnedSource(law.revision),
      knesset_id: law.knesset_id,
      areas: areaNames(snapshot, law.areas), areas_from: law.areas_from,
      areas_method: law.areas_method, areas_inferred: law.areas_from !== null,
      areas_source_url: snapshot.areas_source, areas_retrieved: snapshot.areas_retrieved,
      registry_status: status?.[0] ?? null,
      in_force: status ? status[0] === "תקף" : null,
      registry_status_source_url: status ? csvUrl(snapshot, "not-in-force-refs", status[1]) : null,
      lean_checks: law.lean_checks,
      lean_proofs: { internal: proofRef(snapshot, law.proofs.internal), external: proofRef(snapshot, law.proofs.external) },
      section_text_coverage: "citation_excerpts_only",
      ...page(offset, sections.length, law.sections.length),
      sections,
    });
  });

  registerReadTool("get_findings", {
    title: "Read citation findings / ממצאי בדיקת הפניות",
    description: "Read version-specific evidence and pinned source links where available for the nine findings CSVs. Filter by the citing instrument and/or CSV kind. The three Lean report kinds link to their exact per-instrument claims. Internal-unchecked marks citations in instruments without numbered sections.",
    inputSchema: findingsInput,
  }, async ({ law_id, kind, offset = 0, limit = 10 }) => {
    const snapshot = await snapshotData();
    let result;
    if (law_id) {
      const law = await data.law(law_id);
      if (!law) return reply(snapshot, { error: "Unknown law ID. Use an ID from search_laws.", id: law_id }, true);
      const rows = law.has_findings ? await data.json<Finding[]>(`law-findings/${law_id}.json`) : [];
      const selected = kind ? rows.filter(row => row[0] === kind) : rows;
      result = { items: selected.slice(offset, offset + limit), total: selected.length };
    } else {
      result = await data.findings(snapshot, kind, offset, limit);
    }
    return reply(snapshot, {
      law_id: law_id ?? null, kind: kind ?? null, ...page(offset, result.items.length, result.total),
      findings: result.items.map(row => reportRow(snapshot, row)),
    });
  });

  registerReadTool("compare_definitions", {
    title: "Compare definitions / השוואת הגדרות",
    description: "List every extracted definition of a Hebrew term with its instrument, section, scope and text. Labels show a definition by reference, the same text, a different text, or several of these at once. Explicit contradictions come with the type, rank and date of each instrument. The result compares texts and is not a legal conclusion. An empty result does not prove that the term is undefined.",
    inputSchema: definitionsInput,
  }, async ({ term, compare_to, contradictions_only = false, offset = 0, limit = 10 }) => {
    const snapshot = await snapshotData();
    const result = await readDefinitions(data, { term, compare_to, contradictions_only, offset, limit });
    if ("error" in result) return reply(snapshot, result, true);
    return reply(snapshot, { ...result, ...page(offset, result.definitions.length, result.matches) });
  });

  registerReadTool("project_stats", {
    title: "Project totals / נתוני הפרויקט",
    description: "Read upstream totals, Wikisource data revision, snapshot commit, and attribution.",
    inputSchema: statsInput,
  }, async () => {
    const snapshot = await snapshotData();
    const { internal_refs_checked, external_refs_checked } = snapshot.counts.kernel_proved;
    return reply(snapshot, {
      counts: snapshot.counts,
      lean_checks_total: internal_refs_checked + external_refs_checked,
      snapshot_commit_date: snapshot.commit_date,
      report_row_counts: snapshot.finding_counts,
      report_categories: snapshot.finding_categories, registry_as_of: null,
      upstream_reports_proofs_verified: snapshot.upstream_reports_proofs_verified,
      proof_digest: snapshot.proof_digest,
      counts_source_url: revisionUrl(snapshot, "results/counts.json"),
      proof_log_url: revisionUrl(snapshot, "results/build-log.txt"),
    });
  });

  return server;
}

function rpcError(status: number, code: number, message: string) {
  return Response.json({ jsonrpc: "2.0", id: null, error: { code, message } }, { status });
}

export default {
  async fetch(request: Request, env: { DATA: Assets; MCP_HOST?: string }): Promise<Response> {
    if (new URL(request.url).pathname !== "/mcp") return new Response(null, { status: 404 });
    // This connector accepts server-to-server requests. Reject browser origins,
    // including DNS-rebound local requests whose Origin matches their Host.
    if (request.headers.has("origin")) return new Response(null, { status: 403 });
    const host = request.headers.get("host")?.toLowerCase() ?? "";
    const hostAllowed = env.MCP_HOST ? host === env.MCP_HOST.toLowerCase()
      : /^(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?$/.test(host);
    if (!hostAllowed) return new Response(null, { status: 403 });
    if (request.method !== "POST") return new Response(null, { status: 405, headers: { Allow: "POST" } });
    if (!isJsonContentType(request.headers.get("content-type"))) {
      return rpcError(415, -32000, "Content-Type must be application/json.");
    }
    const version = request.headers.get("mcp-protocol-version");
    if (version !== null && !protocolVersions.includes(version)) {
      return rpcError(400, -32600, "Unsupported MCP protocol version.");
    }

    let parsedBody: unknown;
    try {
      const body = await readRequestBody(request, maxRequestBytes);
      if (body.tooLarge) return rpcError(413, -32000, "Request body exceeds 16 KiB.");
      parsedBody = JSON.parse(body.text);
    } catch {
      return rpcError(400, -32700, "Invalid JSON.");
    }
    if (!parsedBody || typeof parsedBody !== "object" || Array.isArray(parsedBody)) {
      return rpcError(400, -32600, "Expected one JSON-RPC message.");
    }
    try {
      parsedBody = parseJSONRPCMessage(parsedBody);
    } catch {
      return rpcError(400, -32600, "Invalid JSON-RPC message.");
    }

    try {
      const server = createServer(new SnapshotData(env.DATA));
      const transport = new WebStandardStreamableHTTPServerTransport({ enableJsonResponse: true });
      try {
        await server.connect(transport);
        return await transport.handleRequest(request, { parsedBody });
      } finally {
        await server.close();
      }
    } catch {
      return rpcError(500, -32603, "Internal server error.");
    }
  },
};
