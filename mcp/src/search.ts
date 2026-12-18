import { createSpellingSearch } from "../../site-src/hebrew-spelling.js";
import spellingData from "../../docs/data/search/spelling.json";
import reviewedSpellings from "../../docs/data/search/families.json";

const { spellingPattern } = createSpellingSearch(spellingData, reviewedSpellings);

type Title = [id: string, title: string, displayTitle: string, areas: number[],
  areasFrom: string | null, areasMethod: string | null];
type Excerpt = [titleOffset: number, site: string, field: string, text: string];

export function normalizeSearch(text: string): string {
  return text.normalize("NFKD").toLowerCase()
    .replace(/['"׳״‘’“”]|\p{M}/gu, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

// Each generated line is JSON metadata, a tab, and normalized search keys.
// Search only the keys and decode metadata only for matches.
function* matchingLines(index: string, query: string, pattern: string | null) {
  const variants = pattern ? new RegExp(pattern, "g") : null;
  let cursor = 0;
  for (;;) {
    if (variants) variants.lastIndex = cursor;
    const hit = variants ? variants.exec(index)?.index ?? -1 : index.indexOf(query, cursor);
    if (hit === -1) return;
    const end = index.indexOf("\n", hit);
    const separator = index.lastIndexOf("\t", end);
    if (hit < separator) {
      cursor = separator + 1;
      continue;
    }
    cursor = end + 1;
    yield { start: index.lastIndexOf("\n", hit) + 1, separator, end };
  }
}

export function findMatches(titles: string, excerpts: string, query: string, offset: number, limit: number, exactSpelling = false,
  area: number | null = null) {
  const exact: number[] = [];
  const alternate: number[] = [];
  const partial: number[] = [];
  const pattern = exactSpelling ? null : spellingPattern(query);
  const wholeKey = pattern ? new RegExp("(?:^|[|])" + pattern + "(?:[|]|$)") : null;
  const titleMatches = new Set<number>();
  const firstKey = query + "|";
  const secondKey = "|" + query;
  for (const { start, separator, end } of matchingLines(titles, query, pattern)) {
    const keys = titles.slice(separator + 1, end);
    if (keys === query || keys.startsWith(firstKey) || keys.endsWith(secondKey)) exact.push(start);
    else if (wholeKey?.test(keys)) alternate.push(start);
    else partial.push(start);
    titleMatches.add(start);
  }

  const excerptMatches = new Map<number, number>();
  for (const { start } of matchingLines(excerpts, query, pattern)) {
    // The first field is a numeric title offset. Decode the full excerpt
    // only when its instrument survives deduplication and lands on this page.
    const titleOffset = Number(excerpts.slice(start + 1, excerpts.indexOf(",", start)));
    if (!titleMatches.has(titleOffset) && !excerptMatches.has(titleOffset)) {
      excerptMatches.set(titleOffset, start);
    }
  }

  const entry = (start: number): Title => JSON.parse(titles.slice(start, titles.indexOf("\t", start)));
  const found = [...exact, ...alternate, ...partial, ...excerptMatches.keys()];
  // An area narrows the matches and keeps their order.
  const order = area === null ? found : found.filter(start => entry(start)[3].includes(area));
  const items = order.slice(offset, offset + limit).map(start => {
    const [id, title, display_title, areas, areas_from, areas_method] = entry(start);
    const law = { id, title, display_title, areas, areas_from, areas_method };
    const excerptStart = excerptMatches.get(start);
    if (excerptStart === undefined) return { ...law, matched_on: "title" };
    const [, site, field, text]: Excerpt = JSON.parse(
      excerpts.slice(excerptStart, excerpts.indexOf("\t", excerptStart)),
    );
    return { ...law, matched_on: "citation_excerpt", excerpt: { site, field, text } };
  });
  return { items, total: order.length };
}
