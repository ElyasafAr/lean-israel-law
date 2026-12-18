// Compare extracted definitions. Shared by the website and the MCP server.
// tools/definitions.py does the reading. This file only relates its results.

/** @typedef {{w: string, s: string, to?: number, l?: string[], c?: string, e?: string, u?: boolean, t?: string, f?: string, d?: number[], m?: number[]}} Ref */
// d lists confirmed targets. m lists candidates: shown with a warning, never asserted.
/** @typedef {{id: number, law: number, t: string, n: number, x: string, g: number[], sec?: string, sc?: string, q?: string, r?: string, all?: string[], own?: 1, del?: 1, cut?: 1, refs?: Ref[]}} Definition */
/** @typedef {{id: number, law: number, t: string, sec: string, x: string}} Outside */
/** @typedef {{d: Definition[], c?: [string, [number, string | number, string?][]][], o?: Outside[]}} Entry */
/** @typedef {[type: string, start: (string | number | null)[], gendered?: 1]} Instrument */
/** @typedef {"refers" | "referred" | "maybe-refers" | "maybe-referred" | "same-target" | "same" | "spelling" | "form" | "via" | "own" | "different" | "deleted"} Relation */

/** Must give the key that term_key in tools/definitions.py gives.
 * @param {string} text @param {Record<string, string>} forms */
export function termKey(text, forms) {
  const clean = text.normalize("NFKD").replace(/[\p{M}\p{Cf}]/gu, "").replace(/[”“„״‟]/g, '"').replace(/[׳’‘]/g, "'");
  const words = clean.match(/[א-ת]+(?:["'][א-ת]+)?'?|[A-Za-z]+|\d+(?:[.,:/]\d+)*%?/g) ?? [];
  const keys = words.map(word => forms[word] ?? word);
  // המבקשת / המבקש
  if (keys.length === 1 && keys[0][0] === "ה" && (forms[keys[0].slice(1)] ?? "").length > 2) keys[0] = "ה" + forms[keys[0].slice(1)];
  return keys.join(" ").replace(/(^| )(?:בת|בני|בנות) זוג(?= |$)/g, "$1בן זוג");
}

/** @param {string} key */
export function bucket(key) {
  let hash = 0;
  for (let i = 0; i < key.length; i++) hash = (hash * 31 + key.charCodeAt(i)) % 256;
  return hash.toString(16).padStart(2, "0");
}

/** Exact entries first, then terms that contain the query as whole words, then substrings.
 * @param {string} query @param {{forms: Record<string, string>, terms: [string, number, string[]?][]}} index */
export function findTerms(query, index, limit = 12) {
  const key = termKey(query, index.forms);
  if (!key) return { exact: null, related: [] };
  const scored = [];
  let exact = null;
  for (const row of index.terms) {
    const [term, count] = row;
    if (term === key) { exact = row; continue; }
    if (!term.includes(key)) continue;
    scored.push({ row, score: (" " + term + " ").includes(" " + key + " ") ? 2 : term.startsWith(key) ? 1 : 0, count });
  }
  scored.sort((a, b) => b.score - a.score || b.count - a.count || a.row[0].localeCompare(b.row[0], "he"));
  return { exact, related: scored.slice(0, limit).map(item => item.row) };
}

const adopts = (/** @type {Definition} */ d) => d.r === "whole" || d.r === "plus";
const targets = (/** @type {Definition} */ d) => adopts(d) ? (d.refs ?? []).flatMap(ref => ref.d ?? []) : [];
const candidates = (/** @type {Definition} */ d) => adopts(d) ? (d.refs ?? []).flatMap(ref => ref.m ?? []) : [];
/** @type {WeakMap<Definition, string>} */
const addresses = new WeakMap();
/** @param {Definition} d */
function address(d) {
  const known = addresses.get(d);
  if (known !== undefined) return known;
  const made = JSON.stringify((d.refs ?? []).map(ref => [ref.s, ref.to ?? null, ref.l ?? []]));
  addresses.set(d, made);
  return made;
}

/** Both adopt one source, even if its own definition was not located.
 * @param {Definition} a @param {Definition} b */
function sameTarget(a, b) {
  if (!adopts(a) || !adopts(b) || a.refs?.length !== 1 || b.refs?.length !== 1) return false;
  const [x, y] = [a.refs[0], b.refs[0]];
  if (x.to === undefined || x.to !== y.to || x.s !== "resolved" || y.s !== "resolved" || (x.t ?? "") !== (y.t ?? "")) return false;
  // The text names one instrument and the link leads to another, so the source is not certain.
  if (x.e || y.e) return false;
  if (x.d && y.d) return x.d.join() === y.d.join();
  return !x.d && !y.d && !x.u && !y.u && (x.c ?? "") === (y.c ?? "") && JSON.stringify(x.l ?? []) === JSON.stringify(y.l ?? []);
}

/** How definition b stands to definition a, reading from a.
 * Every label that applies is returned, strongest evidence first.
 * @param {Entry} entry @param {number} i @param {number} j @returns {Relation[]} */
export function relations(entry, i, j) {
  const a = entry.d[i], b = entry.d[j];
  if (a.del || b.del) return ["deleted"];
  /** @type {Relation[]} */
  const found = [];
  const ta = targets(a), tb = targets(b);
  if (ta.includes(b.id)) found.push("refers");
  if (tb.includes(a.id)) found.push("referred");
  const possible = [];
  if (candidates(a).includes(b.id)) possible.push(/** @type {const} */ ("maybe-refers"));
  if (candidates(b).includes(a.id)) possible.push(/** @type {const} */ ("maybe-referred"));
  if (sameTarget(a, b)) found.push("same-target");

  const level = a.g.findIndex((group, n) => group === b.g[n]);
  if (level >= 0) {
    // Equal words that cite "this law" or "the law" can point to different provisions.
    const elsewhere = a.law !== b.law && (a.own || b.own) || address(a) !== address(b);
    if (elsewhere) { if (!found.includes("same-target")) found.push("own"); }
    else found.push(/** @type {Relation[]} */ (["same", "spelling", "form"])[level]);
  } else {
    // A pure reference has the text of its target. Compare that text too.
    const full = (/** @type {Definition} */ d, /** @type {number[]} */ t) =>
      d.r === "whole" && t.length === 1 ? entry.d.find(other => other.id === t[0]) : undefined;
    const fa = full(a, ta), fb = full(b, tb);
    const ea = fa ?? a, eb = fb ?? b;
    if ((fa || fb) && ea.id !== eb.id && !ea.own && !eb.own && ea.g.some((group, n) => group === eb.g[n])) found.push("via");
    if (!found.length) found.push("different");
  }
  const weak = (/** @type {Relation} */ name) => name === "own" || name === "different";
  return [...found.filter(name => !weak(name)), ...possible, ...found.filter(weak)];
}

/** Explicitly incompatible values. A different wording alone is never listed.
 * A pair that a reference joins, or may join, is not called a contradiction.
 * @param {Entry} entry @param {number} i @param {number} j */
export function conflict(entry, i, j) {
  if (i === j || relations(entry, i, j).some(r => !["different", "own"].includes(r))) return null;
  for (const [kind, members] of entry.c ?? []) {
    const mine = members.filter(m => m[0] === i).map(m => [m[1], m[2] ?? m[1]]);
    const other = members.filter(m => m[0] === j).map(m => [m[1], m[2] ?? m[1]]);
    const clash = mine.length && other.length && (kind === "scope"
      ? String(mine[0][0]).split(" ")[0] !== String(other[0][0]).split(" ")[0]
      : mine[0][1] !== other[0][1]);
    if (clash) return { kind, values: [mine[0][0], other[0][0]] };
  }
  return null;
}

/** The ladder Basic Law > law or ordinance > executive legislation > internal guideline.
 * @param {string} a @param {string} b @param {Record<string, [number | null, string, string]>} types
 * @returns {"a" | "b" | "equal" | "guideline-a" | "guideline-b" | "unknown"} */
export function authority(a, b, types) {
  const ra = types[a][0], rb = types[b][0];
  if (ra === null || rb === null) return "unknown";
  if (ra === rb) return "equal";
  if (a === "guideline") return "guideline-a";
  if (b === "guideline") return "guideline-b";
  return ra < rb ? "a" : "b";
}

/** @param {Entry} entry @param {number} i */
export function summary(entry, i) {
  /** @type {Record<string, number>} */
  const counts = {};
  let conflicts = 0;
  for (let j = 0; j < entry.d.length; j++) {
    if (j === i) continue;
    for (const label of relations(entry, i, j)) counts[label] = (counts[label] ?? 0) + 1;
    if (conflict(entry, i, j)) conflicts++;
  }
  return { counts, conflicts };
}

/** Word differences for display. Punctuation and spacing stay with their word.
 * @param {string} a @param {string} b @returns {[-1 | 0 | 1, string][]} */
export function difference(a, b) {
  const x = a.split(/\s+/).slice(0, 500), y = b.split(/\s+/).slice(0, 500);
  const bare = (/** @type {string} */ word) => word.replace(/[;.,:]+$/, "");
  const size = y.length + 1;
  const table = new Uint16Array((x.length + 1) * size);
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) {
    table[i * size + j] = bare(x[i]) === bare(y[j]) ? table[(i + 1) * size + j + 1] + 1
      : Math.max(table[(i + 1) * size + j], table[i * size + j + 1]);
  }
  /** @type {[-1 | 0 | 1, string][]} */
  const out = [];
  const add = (/** @type {-1 | 0 | 1} */ kind, /** @type {string} */ word) => {
    const last = out[out.length - 1];
    if (last && last[0] === kind) last[1] += " " + word; else out.push([kind, word]);
  };
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && bare(x[i]) === bare(y[j])) { add(0, y[j]); i++; j++; }
    else if (j === y.length || i < x.length && table[(i + 1) * size + j] >= table[i * size + j + 1]) add(-1, x[i++]);
    else add(1, y[j++]);
  }
  return out;
}
