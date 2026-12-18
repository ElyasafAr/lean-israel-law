import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

const endpoint = new URL(process.argv[2] ?? "http://127.0.0.1:8794/mcp");
const headers = { Accept: "application/json, text/event-stream", "Content-Type": "application/json" };
const readJSON = async path => JSON.parse(await readFile(new URL(path, import.meta.url), "utf8"));
const [snapshot, catalog, manifest, ambiguousPage] = await Promise.all([
  readJSON("../assets/snapshot.json"), readJSON("../../docs/data/laws.json"),
  readJSON("../../docs/data/search/manifest.json"), readJSON("../../docs/data/evidence/ambiguous-0.json"),
]);
const methods = ["compare_definitions", "get_findings", "get_law", "project_stats", "search_laws"];

function post(body, extraHeaders = {}) {
  return fetch(endpoint, { method: "POST", headers: { ...headers, ...extraHeaders }, body });
}

const initialize = JSON.stringify({
  jsonrpc: "2.0", id: 0, method: "initialize",
  params: { protocolVersion: "2025-11-25", capabilities: {}, clientInfo: { name: "raw-smoke", version: "1.0.0" } },
});
const initialized = await post(initialize);
assert.equal(initialized.status, 200);
assert.match(initialized.headers.get("content-type"), /^application\/json\b/);
assert.equal(initialized.headers.get("mcp-session-id"), null);
assert.equal((await initialized.json()).result.protocolVersion, "2025-11-25");
for (const Origin of ["https://example.org", "null", endpoint.origin]) {
  const rejected = await post(initialize, { Origin });
  assert.equal(rejected.status, 403);
  assert.equal(rejected.headers.has("access-control-allow-origin"), false);
}
// Fetch sets its own Host header. Use Node's HTTP client for this check.
const hostStatus = await new Promise((resolve, reject) => {
  const send = endpoint.protocol === "https:" ? httpsRequest : httpRequest;
  const request = send(endpoint, {
    method: "POST", headers: { ...headers, Host: "unexpected.example" },
  }, response => {
    response.resume();
    resolve(response.statusCode);
  });
  request.on("error", reject);
  request.end(initialize);
});
assert.equal(hostStatus, 403);
assert.equal((await fetch(endpoint, { method: "OPTIONS", headers: { Origin: endpoint.origin } })).status, 403);
const ping = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "ping" });
for (const body of [ping, initialize]) {
  assert.equal((await post(body, { "MCP-Protocol-Version": "1900-01-01" })).status, 400);
}
const syntaxError = await post("{");
assert.equal(syntaxError.status, 400);
assert.equal((await syntaxError.json()).error.code, -32700);
for (const body of ["[]", "[" + ping + "]", "null", "{}"]) {
  const response = await post(body);
  assert.equal(response.status, 400);
  assert.equal((await response.json()).error.code, -32600);
}
assert.equal((await post(ping, { Accept: "text/plain" })).status, 406);
assert.equal((await post(ping, { "Content-Type": "text/plain" })).status, 415);
assert.equal((await post(" ".repeat(17 * 1024))).status, 413);
const unsupported = await fetch(endpoint, { headers: { Accept: "text/event-stream" } });
assert.equal(unsupported.status, 405);
assert.equal(unsupported.headers.get("allow"), "POST");
assert.equal((await fetch(new URL("/snapshot.json", endpoint))).status, 404);
const notification = await post(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }));
assert.equal(notification.status, 202);
assert.equal(await notification.text(), "");
const unknownMethod = await post(JSON.stringify({ jsonrpc: "2.0", id: 2, method: "unknown" }));
assert.equal(unknownMethod.status, 200);
assert.equal((await unknownMethod.json()).error.code, -32601);
console.log("PASS JSON initialize, empty notification response, error codes, Origin/Host, private assets");

const client = new Client({ name: "lean-israel-law-smoke", version: "1.0.0" });
try {
  await client.connect(new StreamableHTTPClientTransport(endpoint));
  await client.ping();
  const { tools } = await client.listTools();
  assert.deepEqual(tools.map(tool => tool.name).sort(), methods);
  for (const tool of tools) assert.equal(tool.annotations?.readOnlyHint, true);
  console.log("PASS SDK initialize, ping and tools/list");

  for (const [name, args] of [
    ["search_laws", { query: "חוק", limit: 26 }],
    ["get_law", { id: "../snapshot", offset: -1 }],
    ["get_findings", { kind: "unknown" }],
    ["project_stats", { unexpected: true }],
    ["compare_definitions", { term: "עובד", compare_to: -1 }],
  ]) {
    const result = await client.callTool({ name, arguments: args });
    assert.equal(result.isError, true);
    assert.match(result.content[0].text, /Input validation error/);
  }
  console.log("PASS strict argument validation for all five tools");

  async function call(name, args = {}, isError = false) {
    const result = await client.callTool({ name, arguments: args });
    assert.equal(Boolean(result.isError), isError, JSON.stringify(result.content));
    const value = result.structuredContent;
    assert.ok(value, name);
    assert.deepEqual(JSON.parse(result.content[0].text), value);
    assert.equal(value.attribution.author, "Matan-Paul Shetrit");
    assert.equal(value.attribution.data_license, "CC BY-SA 4.0");
    assert.equal(value.snapshot.commit, snapshot.commit);
    return value;
  }

  const query = "חוק הביטוח הלאומי";
  const search = await call("search_laws", { query, limit: 1 });
  const [insurance] = search.laws;
  assert.equal(insurance.title, query);
  assert.equal(insurance.matched_on, "title");
  assert.match(insurance.wikisource_url, /^https:\/\/he\.wikisource\.org\/wiki\//);
  assert.equal(search.next_offset, 1);
  const next = await call("search_laws", { query, offset: 1, limit: 1 });
  assert.notEqual(next.laws[0].id, insurance.id);
  const vocalized = await call("search_laws", { query: "חוֹק הַבִּיטּוּחַ הַלְּאוּמִּי", limit: 1 });
  assert.equal(vocalized.laws[0].id, insurance.id);
  const taxes = await call("search_laws", { query: "פקודת המסים (גביה)" });
  assert.equal(taxes.laws[0].title, "פקודת המסים (גביה)");
  for (const query of ["פקודת המיסים (גביה)", "פקודת המסים (גבייה)", "פקודת המיסים (גבייה)"]) {
    const variant = await call("search_laws", { query });
    assert.deepEqual(variant.laws, taxes.laws);
    assert.equal(variant.total, taxes.total);
  }
  for (const [query, title] of [
    ["חוק שרות התעסוקה", "חוק שירות התעסוקה"],
    ["חוק פקוח על בתי ספר", "חוק פיקוח על בתי ספר"],
    ["חוק מסוי מיקרקעין", "חוק מיסוי מקרקעין (שבח ורכישה)"],
    ["פקודת הנזיקים", "פקודת הנזיקין"],
    ["חוק העונשים", "חוק העונשין"],
  ]) {
    const expanded = await call("search_laws", {query, limit: 1});
    assert.equal(expanded.laws[0].title, title);
    const literal = await call("search_laws", {query, exact_spelling: true});
    assert.ok(!literal.laws.some(law => law.title === title));
  }
  for (const query of ["ייכנס", "פטורין"]) {
    const expanded = await call("search_laws", { query });
    const literal = await call("search_laws", { query, exact_spelling: true });
    assert.deepEqual(expanded.laws, literal.laws);
    assert.equal(expanded.total, literal.total);
  }
  const fragment = await call("search_laws", {
    query: "גמלאות זקנה ושאירים מיוחדות לתושבי ישראל",
  });
  assert.ok(fragment.laws.some(law => law.id === insurance.id && law.matched_on === "citation_excerpt"));
  const wages = await call("search_laws", { query: "שכר" });
  const employment = await call("search_laws", { query: "שכר", area: "תעסוקה" });
  assert.ok(employment.total > 0 && employment.total < wages.total);
  assert.ok(employment.laws.every(law => law.areas.some(area => area.en === "Employment")));
  assert.equal((await call("search_laws", { query: "שכר", area: "employment" })).total, employment.total);
  const unknownArea = await call("search_laws", { query: "שכר", area: "unknown" }, true);
  assert.ok(unknownArea.areas.some(area => area.he === "תעסוקה"));
  const [breaks] = (await call("search_laws", { query: "תקנות שעות עבודה בשמירה", limit: 1 })).laws;
  assert.equal((await call("get_law", { id: breaks.id, limit: 1 })).areas_from, "חוק שעות עבודה ומנוחה");
  for (const [id, method, from] of [
    ["1700749", "authority_clause", "חוק גמלאות לנושאי-משרה ברשויות השלטון"],
    ["469572", "title", "חוק הטיס"],
    ["321005", "ambiguous", "חוק בתי המשפט"],
    [insurance.id, "knesset", null],
  ]) {
    const law = await call("get_law", { id, limit: 1 });
    const [match] = (await call("search_laws", { query: law.title, limit: 1 })).laws;
    assert.equal(match.id, id);
    for (const result of [law, match]) {
      assert.equal(result.areas_method, method);
      assert.equal(result.areas_from, from);
      assert.equal(result.areas_inferred, from !== null);
    }
    if (id === "1700749") {
      assert.deepEqual(law.areas.map(a => a.he), ["פנסיה, ביטוח ושוק ההון", "שירות הציבור"]);
      assert.equal((await call("search_laws", { query: law.title, area: "Public service" })).laws[0].id, id);
    }
  }
  await call("search_laws", { query: "״״" }, true);
  const pastSearchEnd = await call("search_laws", { query, offset: Number.MAX_SAFE_INTEGER });
  assert.equal(pastSearchEnd.total, search.total);
  assert.equal(pastSearchEnd.next_offset, null);
  assert.deepEqual(pastSearchEnd.laws, []);
  console.log("PASS search_laws title, Hebrew spelling, area of law, niqqud, excerpt and pagination");

  const law = await call("get_law", { id: insurance.id, limit: 1 });
  assert.equal(law.sections[0].label, "1");
  assert.equal(law.next_offset, 1);
  const second = await call("get_law", { id: law.id, offset: 1, limit: 1 });
  assert.notDeepEqual(second.sections, law.sections);
  assert.match(law.lean_proofs.internal.url, /\/Gen\/shard-\d+\.lean#L\d+$/);
  assert.equal(law.revision, manifest.revisions[catalog.findIndex(row => row[0] === law.title)]);
  assert.equal(law.pinned_source_url, `https://he.wikisource.org/w/index.php?oldid=${law.revision}`);
  assert.equal(second.revision, law.revision);
  assert.equal(law.lean_proofs.internal.proof_digest, snapshot.proof_digest);
  if (snapshot.upstream_reports_proofs_verified) assert.match(snapshot.proof_digest, /^[a-f0-9]{64}$/);
  else assert.equal(snapshot.proof_digest, null);
  assert.equal(law.registry_status, null);
  assert.equal(law.in_force, null);
  const [repealed] = (await call("search_laws", { query: "חוק שירות נתוני אשראי", limit: 1 })).laws;
  const status = await call("get_law", { id: repealed.id, limit: 1 });
  assert.equal(status.registry_status, "בטל");
  assert.equal(status.in_force, false);
  await call("get_law", { id: "999999999999" }, true);
  console.log("PASS get_law sections, proof, recorded and unavailable status, and unknown ID");

  const findings = await call("get_findings", { law_id: law.id, kind: "external-faults", limit: 1 });
  assert.equal(findings.total, law.lean_checks.external_faults);
  assert.equal(findings.findings[0].fields.instrument, query);
  assert.deepEqual(findings.findings[0].lean_proof, law.lean_proofs.external);
  assert.match(findings.findings[0].source.url, /\/external-faults\.csv#L\d+$/);
  const { evidence, source } = findings.findings[0];
  assert.ok(evidence.id);
  assert.equal(evidence.line, source.line);
  assert.equal(evidence.revision, law.revision);
  assert.equal(evidence.pinned_source_url, law.pinned_source_url);
  assert.ok(source.url.includes(`/blob/${snapshot.csv_commit}/results/`));
  const count = snapshot.finding_counts["external-faults"];
  const chunkEdge = await call("get_findings", { offset: 99, limit: 2, kind: "external-faults" });
  assert.equal(chunkEdge.findings.length, 2);
  assert.equal(chunkEdge.findings[1].source.line, chunkEdge.findings[0].source.line + 1);
  assert.notEqual(chunkEdge.findings[0].evidence.id, chunkEdge.findings[1].evidence.id);
  const kindEdge = await call("get_findings", { offset: count - 1, limit: 2 });
  assert.deepEqual(kindEdge.findings.map(finding => finding.kind), ["external-faults", "internal-faults"]);
  const coverage = await call("get_findings", { kind: "registry-in-force-without-text", limit: 1 });
  assert.equal(coverage.findings[0].interpretation.method[1], "Registry ID match");
  assert.equal(findings.findings[0].interpretation.unit[1], "citations");
  assert.equal(coverage.findings[0].law_id, null);
  assert.equal(coverage.findings[0].lean_proof, null);
  assert.equal(coverage.findings[0].evidence.revision, null);
  assert.equal(coverage.findings[0].evidence.pinned_source_url, null);
  assert.equal(coverage.findings[0].evidence.explanation, "registry_id_gap");

  const kind = "ambiguous-sections";
  const [ambiguous] = (await call("get_findings", { kind, limit: 1 })).findings;
  assert.equal(ambiguous.lean_proof, null);
  assert.equal(ambiguous.evidence.result, "ambiguous");
  assert.deepEqual(ambiguous.evidence.candidates, ambiguous.fields.target_context.split("|"));
  const { pinned_source_url, ...item } = ambiguous.evidence;
  assert.deepEqual(item, ambiguousPage.groups[0][0]);
  assert.equal(pinned_source_url, `https://he.wikisource.org/w/index.php?oldid=${item.revision}`);
  const same = await call("get_findings", { kind, law_id: ambiguous.law_id, limit: 1 });
  assert.deepEqual(same.findings[0], ambiguous);
  console.log("PASS get_findings filters, pagination, pinned evidence, candidates and website parity");

  const salaried = await call("compare_definitions", { term: "עובד במשכורת" });
  const definitionIn = (result, title) => result.definitions.find(item => item.instrument.title === title);
  const severance = definitionIn(salaried, "חוק פיצויי פיטורים");
  const notice = definitionIn(salaried, "חוק הודעה מוקדמת לפיטורים ולהתפטרות");
  const sick = definitionIn(salaried, "חוק דמי מחלה");
  assert.equal(notice.kind, "by_reference");
  assert.deepEqual(notice.references[0].target, { law_id: severance.instrument.law_id, title: "חוק פיצויי פיטורים", sections: ["12"] });
  assert.equal(notice.references[0].confirmed_definitions[0].definition_id, severance.definition_id);
  const citing = (await call("compare_definitions", { term: "מאגר מידע", limit: 25 })).definitions
    .flatMap(item => item.references ?? []).find(ref => ref.definition === "in_cited_instrument_but_another_section");
  assert.equal(citing.target_confirmed, false);
  assert.equal(citing.confirmed_definitions, undefined);
  assert.ok(citing.possible_definitions.length);
  assert.equal((await call("compare_definitions", { term: "משכנתה" })).term, "משכנתה");
  assert.equal((await call("compare_definitions", { term: "עבודת לילה", contradictions_only: true })).matches, 0);
  assert.deepEqual(severance.instrument.in_force, { date: "1964-01-01", basis: "commencement_stated_in_text" });
  const compared = await call("compare_definitions", { term: "עובד במשכורת", compare_to: notice.definition_id });
  assert.equal(compared.definitions[0].definition_id, notice.definition_id);
  assert.deepEqual(definitionIn(compared, "חוק פיצויי פיטורים").relations, ["selected_definition_refers_to_this"]);
  assert.deepEqual(definitionIn(compared, "חוק דמי מחלה").relations, ["same_through_reference"]);
  assert.deepEqual(definitionIn(await call("compare_definitions", { term: "עובד במשכורת", compare_to: severance.definition_id }),
    "חוק דמי מחלה").relations, ["same_except_spelling_or_punctuation"]);
  assert.equal((await call("get_law", { id: sick.instrument.law_id, limit: 1 })).pinned_source_url, sick.instrument.source_url);
  const clashes = await call("compare_definitions", { term: "עובדות", contradictions_only: true });
  assert.equal(clashes.term, "עובד");
  const safety = definitionIn(clashes, "פקודת הבטיחות בעבודה").contradictions[0];
  assert.equal(safety.kind, "included_versus_excluded");
  assert.equal(safety.higher_rank_law_id, null);
  assert.equal(safety.with.type.rank, 2);
  const firstPage = await call("compare_definitions", { term: "עובד", limit: 2 });
  assert.equal(firstPage.next_offset, 2);
  assert.ok(firstPage.related_terms.some(item => item.term === "עובד זר"));
  assert.equal((await call("compare_definitions", { term: "מונחשאינוקיים" })).matches, 0);
  await call("compare_definitions", { term: "עובד", compare_to: 99999999 }, true);
  console.log("PASS compare_definitions reference, combination, contradiction, rank and pagination");

  const stats = await call("project_stats");
  assert.deepEqual(stats.counts, snapshot.counts);
  assert.equal(stats.lean_checks_total, stats.counts.kernel_proved.internal_refs_checked
    + stats.counts.kernel_proved.external_refs_checked);
  assert.deepEqual(stats.report_row_counts, snapshot.finding_counts);
  assert.equal(stats.proof_digest, snapshot.proof_digest);
  console.log("PASS project_stats counts, revision and attribution");

  if (process.argv.includes("--examples")) {
    const examples = {
      search_laws: { total: search.total, next_offset: search.next_offset, laws: search.laws },
      get_law: { id: law.id, knesset_id: law.knesset_id, total: law.total, in_force: law.in_force,
        revision: law.revision, pinned_source_url: law.pinned_source_url,
        next_offset: law.next_offset, sections: law.sections },
      get_findings: { total: findings.total, next_offset: findings.next_offset, findings: findings.findings },
      project_stats: { instruments: stats.counts.instruments, sections: stats.counts.sections,
        lean_checks_total: stats.lean_checks_total, snapshot: stats.snapshot, attribution: stats.attribution },
    };
    console.log(JSON.stringify(examples, null, 2));
  }
} finally {
  await client.close();
}
