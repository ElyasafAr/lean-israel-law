// Search suggestions only. Preserve source spellings, IDs and Lean witnesses.
// tools/hebrew_spelling.py builds the evidence and vocabulary for each snapshot.
// Reviewed families come from tools/hebrew_families.txt.
const prefixes = "ובכלמשה";
// Similar contexts can join dismissal to exemption, or entering to convening.
// Veto only these edges, including prefixed forms and guesses for unseen words.
const distinct = new Map([
  ["פטורין", "פיטורין"], ["פטורים", "פיטורים"],
  ["יכנס", "ייכנס"], ["יכנסו", "ייכנסו"],
]);

/** @param {string} a @param {string} b */
function differentWords(a, b) {
  if (a.length > b.length) [a, b] = [b, a];
  if (b.length !== a.length + 1) return false;
  for (let i = 0; i <= 3; i++) {
    if (distinct.get(a.slice(i)) === b.slice(i)) return true;
    if (a[i] !== b[i] || !prefixes.includes(a[i])) break;
  }
  return false;
}

const endings = [["תה", "טה", "תא", "טא"], ["ה", "א"], ["ים", "ין"]];

/** Same groups as ending_forms in the index builder. @param {string} word */
function* endingEdits(word) {
  if (word.length < 5 || word.length > 32) return;
  for (const group of endings) {
    const ending = group.find(end => word.endsWith(end));
    if (!ending) continue;
    for (const other of group) {
      if (other !== ending) yield word.slice(0, -ending.length) + other;
    }
    return;
  }
}

/** @param {string} word */
function* edits(word) {
  // Bound the work per token and retain both anchors and grammatical endings.
  if (word.length < 4 || word.length > 32) return;
  for (let i = 1; i < word.length; i++) {
    const end = word.slice(i);
    const start = word.slice(0, i);
    // Same ending guards as shorter_forms in the index builder.
    const allowed = (letter, tail) => tail.length > 1 ||
      (!("תםן".includes(tail) && word[i-1] !== letter) && !(letter === "י" && "וי".includes(tail)));
    for (const letter of "יו") {
      if (allowed(letter, end)) yield start + letter + end;
    }
    if (word.length > 4 && end.length > 1 && "יו".includes(word[i]) &&
        allowed(word[i], end.slice(1))) yield start + end.slice(1);
  }
}

/**
 * @param {{pairs: string[][], words: string, protected: string}} data
 * @param {{families: string[][], aliases: string[][], protected: string}} reviewed
 */
export function createSpellingSearch(data, reviewed = { families: [], aliases: [], protected: "" }) {
  const known = new Set(data.words.split(" "));
  const rare = new Set([...data.protected.split(" "), ...reviewed.protected.split(" ")]);
  const evidence = new Map();
  for (const family of [...data.pairs, ...reviewed.families]) {
    for (const word of family) {
      if (!evidence.has(word)) evidence.set(word, new Set());
      for (const other of family) if (other !== word) evidence.get(word).add(other);
    }
  }

  // Spellings the corpus lacks. They lead to its forms, never the reverse.
  for (const [word, ...forms] of reviewed.aliases) {
    evidence.set(word, new Set([...evidence.get(word) || [], ...forms]));
  }

  /** @param {string} word */
  function supported(word) {
    // Check both the whole word and stems with attached prepositions or articles.
    const forms = new Set([word]);
    for (let i = 0; i <= 3; i++) {
      const stem = word.slice(i);
      const alternatives = evidence.get(stem);
      if (alternatives) {
        for (const other of alternatives) forms.add(word.slice(0, i) + other);
      }
      if (stem.length <= 4 || !prefixes.includes(stem[0])) break;
    }
    return forms;
  }

  /** @param {string} word */
  function candidatesFor(word) {
    const forms = supported(word);
    // Only guess for an unobserved spelling. Require a single real word, even
    // when a query has several possible edits. Spellings of one word agree.
    if (forms.size > 1 || known.has(word) || rare.has(word)) return [...forms];
    for (const guesses of [edits(word), endingEdits(word)]) {
      const candidates = new Set([...guesses].filter(other => known.has(other)));
      if (!candidates.size) continue;
      const [first] = candidates;
      const family = supported(first);
      return [...candidates].every(other => family.has(other)) ? [word, ...family] : [word];
    }
    return [word];
  }

  /** @param {string} word */
  function spellings(word) {
    return candidatesFor(word).filter(other => !differentWords(word, other));
  }

  /** @param {string} text */
  function spellingPattern(text) {
    let changed = false;
    const source = text.replace(/[.*+?$^{}()|[\]\\]/g, "\\$&").replace(/[א-ת]+/g, word => {
      const forms = spellings(word);
      if (forms.length === 1) return word;
      changed = true;
      return "(?:" + forms.join("|") + ")";
    });
    return changed ? source : null;
  }
  return { spellings, spellingPattern };
}
