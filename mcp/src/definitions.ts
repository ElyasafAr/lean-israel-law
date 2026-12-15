import {
  authority, bucket, conflict, findTerms, relations, summary, termKey,
} from "../../site-src/definitions-core.js";
import type { SnapshotData } from "./data";

type Entry = Parameters<typeof relations>[0];
type Definition = Entry["d"][number];
type Reference = NonNullable<Definition["refs"]>[number];
type Terms = Parameters<typeof findTerms>[1];
type Instruments = {
  types: Record<string, [rank: number | null, hebrew: string, english: string]>;
  rows: [type: string, start: [kind: string, value: string | number | null, rule?: string], gendered?: 1][];
};
type LawRow = [id: string, title: string, displayTitle: string, revision: number];

const roles: Record<string, string> = {
  whole: "by_reference", plus: "by_reference_with_changes", part: "own_text_using_a_reference", alias: "short_name_for_an_instrument",
};
// Labels read from the selected definition towards the listed one.
const names = {
  refers: "selected_definition_refers_to_this", referred: "refers_to_selected_definition", "same-target": "same_reference_target",
  same: "same_text", spelling: "same_except_spelling_or_punctuation", form: "same_except_gender_or_number",
  via: "same_through_reference",
  "maybe-refers": "selected_definition_may_refer_to_this", "maybe-referred": "may_refer_to_selected_definition",
  own: "same_words_possibly_different_provision", different: "different_text", deleted: "repealed",
} as const;
const statuses: Record<string, string> = {
  resolved: "resolved", year: "cited_year_differs", several: "several_targets", ambiguous: "ambiguous",
  unresolved: "target_not_identified", unlinked: "not_linked_in_source",
};
const located: Record<string, string> = {
  section: "in_cited_section", law: "in_cited_instrument", elsewhere: "in_cited_instrument_but_another_section", none: "not_located",
};
const notes = [
  "This compares texts. It is not a legal conclusion.",
  "Interpretation Law ss. 5-6: masculine and feminine, and singular and plural, include one another. Recognized differences of this kind are not reported as different text.",
  "Harmony is the tool's working principle: definitions are read together unless an explicit contradiction is listed. Interpretation Law s. 2 itself extends a definition only to regulations made under the same enactment. Check each scope.",
  "Rank: Basic Law (1), law or ordinance (2), regulations, orders and other executive acts (3), internal guideline (4, no force of law). Null means that the title does not settle the rank. Emergency regulations can temporarily change a law (Basic Law: The Government, s. 39(c)).",
  "confirmed_definitions are reached through the exact instrument and section that the text cites. possible_definitions are candidates only: do not state that the text refers to them.",
  "Contradictions are limited to ages, numbers in the same sentence, and including what another text excludes. Others can exist.",
];

export async function readDefinitions(data: SnapshotData, options: {
  term: string; compare_to?: number; contradictions_only: boolean; offset: number; limit: number;
}) {
  const index = await data.json<Terms>("definitions/terms.json");
  const key = termKey(options.term, index.forms);
  const found = findTerms(options.term, index);
  const related_terms = found.related.map(([term, instruments]) => ({ term, instruments }));
  if (!found.exact) {
    return { term: options.term, matches: 0, definitions: [], related_terms, notes };
  }
  const [shard, instruments, laws] = await Promise.all([
    data.json<Record<string, Entry>>(`definitions/${bucket(key)}.json`),
    data.json<Instruments>("definitions/instruments.json"),
    data.json<LawRow[]>("definitions/laws.json"),
  ]);
  const entry = shard[key];
  const pivot = options.compare_to === undefined ? -1 : entry.d.findIndex(d => d.id === options.compare_to);
  if (options.compare_to !== undefined && pivot === -1) {
    return { error: "Unknown definition_id for this term. Use an ID from a result without compare_to.", term: options.term };
  }

  const typeOf = (i: number) => instruments.rows[entry.d[i].law][0];
  const rank = (i: number) => instruments.types[typeOf(i)][0] ?? 9;
  const instrument = (law: number) => {
    const [id, title, display_title, revision] = laws[law];
    const [type, [kind, value, rule], gendered] = instruments.rows[law];
    const [level, hebrew, english] = instruments.types[type];
    return {
      law_id: id, title, display_title, type: { name: english, hebrew, rank: level },
      in_force: kind === "date" ? { date: value, basis: "commencement_stated_in_text" }
        : kind === "rule" ? { year: value, basis: "publication_year", commencement_rule: rule }
        : { year: value, basis: kind === "adopted" ? "adoption_year" : "publication_year" },
      ...(gendered && { gender_specific_title: true }),
      source_url: `https://he.wikisource.org/w/index.php?oldid=${revision}`,
    };
  };
  const target = (id: number) => {
    const inside = entry.d.find(d => d.id === id);
    const other = inside ?? entry.o?.find(d => d.id === id);
    return other && { definition_id: id, law_id: laws[other.law][0], title: laws[other.law][1], section: other.sec ?? null, text: other.x };
  };
  const reference = (ref: Reference) => ({
    words: ref.w, status: statuses[ref.s],
    ...(ref.to !== undefined && { target: { law_id: laws[ref.to][0], title: laws[ref.to][1], sections: ref.l ?? [] } }),
    ...(ref.f && { definition: located[ref.f] }),
    ...(ref.d && { confirmed_definitions: ref.d.slice(0, 5).map(target), confirmed_definition_count: ref.d.length }),
    ...(ref.m && { possible_definitions: ref.m.slice(0, 5).map(target), possible_definition_count: ref.m.length, target_confirmed: false }),
    ...(ref.e && { named_in_text: ref.e, warning: "Wikisource links these words to a different instrument. It may be a replacement under Interpretation Law s. 25." }),
  });
  const contradiction = (i: number, j: number) => {
    const clash = conflict(entry, i, j);
    if (!clash) return null;
    const verdict = authority(typeOf(i), typeOf(j), instruments.types);
    const higher = verdict === "a" || verdict === "guideline-b" ? i : verdict === "b" || verdict === "guideline-a" ? j : null;
    return {
      kind: { "age-under": "age_limit", "age-from": "minimum_age", value: "number", scope: "included_versus_excluded" }[clash.kind],
      values: clash.values,
      with: { definition_id: entry.d[i].id, section: entry.d[i].sec ?? null, scope: entry.d[i].sc ?? null, ...instrument(entry.d[i].law) },
      higher_rank_law_id: higher === null ? null : laws[entry.d[higher].law][0],
      ...(verdict.startsWith("guideline") && { guideline: "An internal guideline has no force of law. If it contradicts a law, the guideline is incorrect." }),
    };
  };
  const clashesOf = (j: number) => (pivot >= 0 ? [pivot] : entry.d.map((_, i) => i)).filter(i => conflict(entry, i, j));

  let order = entry.d.map((_, i) => i);
  if (options.contradictions_only) order = order.filter(j => clashesOf(j).length);
  if (pivot >= 0) {
    const labels = Object.keys(names);
    const score = (j: number) => j === pivot ? -2 : conflict(entry, pivot, j) ? -1 : labels.indexOf(relations(entry, pivot, j)[0]);
    const scores = entry.d.map((_, j) => score(j));
    order.sort((a, b) => scores[a] - scores[b] || rank(a) - rank(b));
  } else order.sort((a, b) => rank(a) - rank(b));

  const definitions = order.slice(options.offset, options.offset + options.limit).map(j => {
    const d = entry.d[j];
    const clashes = clashesOf(j);
    const { counts } = summary(entry, j);
    return {
      definition_id: d.id, term: d.t, ...(d.all && { all_terms: d.all }), instrument: instrument(d.law),
      section: d.sec ?? null, scope: [d.sc, d.q].filter(Boolean).join(" · ") || null,
      kind: d.del ? "repealed" : d.r ? roles[d.r] : "own_text", text: d.x, ...(d.cut && { text_shortened: true }),
      ...(d.refs && { references: d.refs.map(reference) }),
      ...(pivot >= 0 && j !== pivot
        ? { compared_with: options.compare_to, relations: relations(entry, pivot, j).map(name => names[name]) }
        : { relation_counts: {
          same_text: counts.same ?? 0, same_except_spelling_or_punctuation: counts.spelling ?? 0,
          same_except_gender_or_number: counts.form ?? 0, same_through_reference: counts.via ?? 0,
          same_reference_target: counts["same-target"] ?? 0, referred_to_by: counts.referred ?? 0, possibly_referred_to_by: counts["maybe-referred"] ?? 0,
          same_words_possibly_different_provision: counts.own ?? 0, different_text: counts.different ?? 0,
        } }),
      contradictions: clashes.slice(0, 5).map(i => contradiction(i, j)), contradiction_count: clashes.length,
    };
  });
  return { term: key, forms: found.exact[2] ?? [key], matches: order.length, definitions, related_terms, notes };
}
