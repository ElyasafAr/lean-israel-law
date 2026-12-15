import { authority, bucket, conflict, difference, findTerms, relations, summary, termKey } from "./definitions-core.js";

const version = new URL(import.meta.url).search;
const box = document.getElementById("definitions");
const input = document.getElementById("term");
const status = document.getElementById("definition-status");
const he = () => document.documentElement.lang === "he";
const tr = (hebrew, english) => he() ? hebrew : english;
const PAGE = 25;
let ready, current = null, request = 0;
const state = { term: "", pivot: null, filter: "", shown: PAGE };

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function hebrew(tag, text, className) {
  const node = el(tag, text, className);
  node.lang = "he";
  node.dir = "rtl";
  return node;
}
function bdi(text) {
  const node = el("bdi", text);
  node.lang = "he";
  return node;
}
const count = n => n.toLocaleString("en-US");

async function json(path) {
  const response = await fetch(path + version);
  if (!response.ok) throw new Error(path);
  return response.json();
}
function load() {
  ready ??= Promise.all([json("data/laws.json"), json("data/search/manifest.json"),
    json("data/definitions/terms.json"), json("data/definitions/instruments.json")])
    .then(([laws, manifest, terms, instruments]) => ({ laws, revisions: manifest.revisions, terms, ...instruments }))
    .catch(error => { ready = undefined; throw error; });
  return ready;
}

// Read from the selected definition towards the card that carries the label.
const labels = {
  refers: ["ההגדרה הנבחרת מפנה לכאן", "The selected definition refers here", "ref"],
  referred: ["מפנה להגדרה הנבחרת", "Refers to the selected definition", "ref"],
  "maybe-refers": ["ייתכן שההגדרה הנבחרת מפנה לכאן", "The selected definition may refer here", "warn"],
  "maybe-referred": ["ייתכן שמפנה להגדרה הנבחרת", "May refer to the selected definition", "warn"],
  "same-target": ["מפנות לאותו מקור", "Both adopt the same source", "ref"],
  same: ["נוסח זהה", "Same text", "same"],
  spelling: ["זהה למעט כתיב או פיסוק", "Same except spelling or punctuation", "same"],
  form: ["זהה למעט מין או מספר דקדוקי", "Same except grammatical gender or number", "same"],
  via: ["זהה דרך ההפניה", "Same through the reference", "same"],
  own: ["אותן מילים, אך ייתכן שהן מפנות להוראה אחרת", "Same words that may point to a different provision", "warn"],
  different: ["נוסח שונה", "Different text", ""],
  deleted: ["הגדרה שנמחקה", "Repealed definition", "warn"],
};
const tag = ([hebrewText, english, style], extra = "") => el("span", tr(hebrewText, english) + extra, "tag " + style);

const clashText = {
  "age-under": ["תקרת גיל שונה", "Different age limit"],
  "age-from": ["גיל מזערי שונה", "Different minimum age"],
  value: ["ערך שונה באותו משפט", "A different value in the same sentence"],
  scope: ["נוסח אחד כולל מה שאחר מחריג", "One text includes what another excludes"],
};

function started(meta) {
  const [kind, value, rule] = meta[1];
  if (kind === "date") {
    const [y, m, d] = String(value).split("-").map(Number);
    return tr("תחילה: ", "In force from: ") + `${d}.${m}.${y}`;
  }
  if (kind === "adopted") return tr("שנת קבלה: ", "Adopted: ") + value;
  const year = value ? tr("שנת פרסום: ", "Published: ") + value : tr("שנת הפרסום אינה ידועה", "Publication year unknown");
  return kind === "rule" ? year + tr(" (כלל התחילה בנוסח: ", " (commencement rule in the text: ") + rule + ")" : year;
}
const typeName = (data, d) => data.types[data.rows[d.law][0]][he() ? 1 : 2];
function place(d) {
  const node = el("span", d.sec ? tr("סעיף ", "§ ") : tr("ללא מספר סעיף", "no section number"));
  if (d.sec) node.append(bdi(d.sec));
  return node;
}
function source(data, law, words) {
  const a = el("a", tr("למקור", "View source"), "link");
  a.href = "https://he.wikisource.org/w/index.php?oldid=" + data.revisions[law] +
    (words ? "#:~:text=" + encodeURIComponent(words) : "");
  return a;
}

function reference(data, ref) {
  const node = el("p", null, "meta");
  const at = ref.l?.length ? [tr(", סעיף ", ", § "), bdi(ref.l.join(", "))] : [];
  node.append(tr("הפניה: ", "Reference: "), bdi("״" + ref.w + "״"), tr(" · היעד: ", " · Target: "));
  if (ref.s === "resolved" || ref.s === "year") {
    node.append(bdi(data.laws[ref.to][1]), ...at);
    if (ref.s === "year") node.append(tr(" · השנה בהפניה אינה תואמת את שם דבר החקיקה. יש לבדוק.", " · The cited year does not match the title. Check the target."));
    if (ref.u) node.append(tr(" · ההפניה היא לפרק, לסימן או לתוספת", " · Cites a chapter, part or schedule"));
    if (ref.f === "none") node.append(tr(" · הגדרת המונח לא אותרה שם", " · No definition of the term was located there"));
    if (ref.f === "elsewhere") node.append(tr(" · המונח מוגדר שם, אך לא בסעיף שצוין", " · Defined there, but not in the cited section"));
    if (ref.m) node.append(tr(` · היעד המדויק לא אומת. הגדרות אפשריות: ${ref.m.length}`, ` · The exact target is not confirmed. Possible definitions: ${ref.m.length}`));
  } else {
    node.append({
      several: tr("כמה יעדים. ראו את נוסח ההגדרה", "several. See the definition text"),
      ambiguous: tr("לא חד־משמעי", "ambiguous"),
      unresolved: tr("לא זוהה", "not identified"),
      unlinked: tr("לא פוענח, כי אין קישור במקור", "not decoded, because the source has no link"),
    }[ref.s]);
  }
  if (ref.e) {
    const warn = el("strong", tr(" · בנוסח כתוב ", " · The text names "));
    warn.append(bdi(ref.e), tr(", אך בוויקיטקסט הקישור הוא לדבר חקיקה אחר. ייתכן שהוא בא במקומו (סעיף 25 לחוק הפרשנות).",
      ", but Wikisource links to another instrument. It may be a replacement (Interpretation Law, section 25)."));
    node.append(warn);
  }
  return node;
}

function ownTags(d) {
  const text = {
    whole: ["הגדרה בדרך של הפניה", "Defined by reference", "ref"],
    plus: ["הפניה בתוספת שינויים", "Reference with changes", "ref"],
    part: ["נוסח עצמאי שנעזר בהפניה", "Own text that uses a reference", "ref"],
    alias: ["שם מקוצר לדבר חקיקה", "Short name for an instrument", "ref"],
  }[d.r];
  return [...(d.del ? [tag(labels.deleted)] : []), ...(text ? [tag(text)] : [])];
}

function standing(data, entry, i, j) {
  const a = data.rows[entry.d[i].law][0], b = data.rows[entry.d[j].law][0];
  const verdict = authority(a, b, data.types);
  const parts = [];
  const guideline = () => tr("לנוהל או להנחיה פנימית אין תוקף של חוק. אם יש סתירה, ההנחיה שגויה. ",
    "An internal guideline has no force of law. If the two contradict, the guideline is incorrect. ");
  if (verdict === "equal") parts.push(tr("אותו דרג נורמטיבי. הכלי אינו קובע איזה נוסח גובר. ", "Same rank. The tool does not decide which text prevails. "));
  else if (verdict === "unknown") parts.push(tr("לא ניתן לקבוע את הדרג לפי שם דבר החקיקה. ", "The rank cannot be read from the title. "));
  else {
    const higher = verdict === "a" || verdict === "guideline-b" ? i : j;
    parts.push(tr("בדרג גבוה יותר: ", "Higher rank: "), bdi(data.laws[entry.d[higher].law][1]), ". ");
    if (verdict.startsWith("guideline")) parts.push(guideline());
  }
  if (a === "emergency" || b === "emergency") parts.push(tr("תקנות שעת חירום יכולות לשנות חוק באופן זמני. ", "Emergency regulations can temporarily change a law. "));
  return parts;
}

function button(text, action) {
  const node = el("button", text, "link");
  node.type = "button";
  node.onclick = action;
  return node;
}

function card(data, entry, j, pivot = null) {
  const d = entry.d[j], meta = data.rows[d.law];
  const compared = pivot !== null && pivot !== j;
  const related = compared ? relations(entry, pivot, j) : [];
  const clash = compared ? conflict(entry, pivot, j) : null;
  const node = el("article", null, "definition" + (pivot === j ? " pivot" : ""));
  const title = el("h3");
  title.append(bdi(data.laws[d.law][1]), " · ", place(d));
  node.append(title, el("p", [typeName(data, d), started(meta)].join(" · "), "meta"));

  const tags = el("div", null, "tags");
  tags.append(...ownTags(d));
  const contradiction = ["סתירה מפורשת", "Explicit contradiction", "clash"];
  if (compared) {
    if (clash) tags.append(tag(contradiction));
    tags.append(...related.filter(name => name !== "deleted" || !d.del).map(name =>
      tag(name === "deleted" ? ["ההגדרה הנבחרת נמחקה", "The selected definition was repealed", "warn"] : labels[name])));
  } else {
    const { counts, conflicts } = summary(entry, j);
    if (conflicts) tags.append(tag(contradiction, ": " + conflicts));
    for (const name of ["same", "spelling", "form", "via", "same-target", "referred", "maybe-referred", "own", "different"]) {
      if (counts[name]) tags.append(tag(name === "referred" ? ["הגדרות שמפנות לכאן", "Definitions that refer here", "ref"]
        : name === "maybe-referred" ? ["הגדרות שייתכן שמפנות לכאן", "Definitions that may refer here", "warn"] : labels[name], ": " + counts[name]));
    }
  }
  if (meta[2]) tags.append(tag(["שם החוק מתייחס למין מסוים", "Gender-specific title", "warn"]));
  node.append(tags);

  if (d.all || d.t !== entry.key) node.append(el("p", tr("המונחים בנוסח: ", "Terms as written: ") + (d.all ?? [d.t]).join(" · "), "meta"));
  if (d.sc || d.q) node.append(el("p", tr("תחולה: ", "Scope: ") + [d.sc, d.q].filter(Boolean).join(" · "), "meta"));
  const quote = hebrew("blockquote", d.del ? "(נמחקה)" : d.x);
  if (related.some(r => ["different", "spelling", "form"].includes(r))) {
    quote.replaceChildren();
    for (const [kind, words] of difference(entry.d[pivot].x, d.x)) quote.append(el(kind < 0 ? "del" : kind > 0 ? "ins" : "span", words), " ");
  }
  node.append(quote);
  if (d.cut) node.append(el("p", tr("הנוסח קוצר. ההמשך במקור.", "Text shortened. See the source for the rest."), "meta"));
  for (const ref of d.refs ?? []) {
    node.append(reference(data, ref));
    // A single candidate is shown too, under the warning in the line above it.
    const shown = ref.d ?? ref.m ?? [];
    if (d.r !== "part" && shown.length === 1) {
      const target = entry.d.find(x => x.id === shown[0]) ?? entry.o?.find(x => x.id === shown[0]);
      if (target?.x) node.append(hebrew("blockquote", target.x, "target"));
    }
  }
  if (meta[2]) node.append(el("p", tr("ייתכן שחלק מהוראות החוק חלות גם על המין האחר. יש לבדוק את ההוראה עצמה.", "Some provisions may also apply to the other sex. Check the provision itself."), "meta"));
  if (clash) {
    const line = el("p", null, "standing");
    line.append(tr(...clashText[clash.kind]) + ": ", bdi(String(clash.values[0])), tr(" לעומת ", " versus "), bdi(String(clash.values[1])), ". ", ...standing(data, entry, pivot, j));
    node.append(line);
  } else if (related.includes("different")) {
    node.append(el("p", tr("לא אותרה סתירה מפורשת. לפי עיקרון ההרמוניה החקיקתית ההגדרות נקראות יחד, בכפוף להקשר.",
      "No explicit contradiction was detected. Under the harmony principle the definitions are read together, subject to context."), "standing"));
  }
  const row = el("div", null, "row");
  if (pivot === j) row.append(button(tr("חזרה לכל ההגדרות", "Back to all definitions"), () => go(state.term)));
  else if (entry.d.length > 1) row.append(button(tr("השוואה לשאר ההגדרות", "Compare with the others"), () => go(state.term, d.id)));
  row.append(source(data, d.law, d.x.split(" ").slice(0, 4).join(" ")));
  node.append(row);
  return node;
}

function clashes(data, entry) {
  // A pair joined by a reference agrees, whatever numbers appear in it.
  const sets = (entry.c ?? []).filter(([, m]) => m.some(([i]) => m.some(([j]) => conflict(entry, i, j))));
  if (!sets.length) return null;
  const typeOf = i => data.rows[entry.d[i].law][0];
  const rank = i => data.types[typeOf(i)][0];
  const node = el("section", null, "clashes");
  node.append(el("h3", tr("סתירות מפורשות בין הגדרות", "Explicit contradictions between definitions")),
    el("p", tr("כל הגדרה מוגבלת לתחולה שנקבעה בה. ערך שונה עשוי להיות מכוון.", "Each definition is limited to its stated scope. A different value may be intended.")));
  for (const [kind, members] of sets) {
    const wrap = el("div", null, "clash-table"), table = el("table"), head = el("tr");
    wrap.tabIndex = 0;
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", tr(...clashText[kind]));
    for (const name of [tr(...clashText[kind]), tr("דבר חקיקה", "Instrument"), tr("סוג", "Type"),
      tr("תחילה או שנה", "In force or year"), tr("תחולה", "Scope")]) head.append(el("th", name));
    table.append(head);
    for (const [i, value] of [...members].sort((a, b) => (rank(a[0]) ?? 9) - (rank(b[0]) ?? 9))) {
      const d = entry.d[i], line = el("tr"), name = el("td"), shown = el("td");
      const open = el("a", null, "link");
      open.href = "#" + new URLSearchParams({ term: state.term, d: d.id });
      open.append(bdi(data.laws[d.law][1]));
      name.append(open, " · ", place(d));
      shown.append(bdi(String(value)));
      line.append(shown, name, el("td", typeName(data, d)), el("td", started(data.rows[d.law])), hebrew("td", d.sc ?? d.q ?? ""));
      table.append(line);
    }
    const ranks = new Set(members.map(([i]) => rank(i))), types = new Set(members.map(([i]) => typeOf(i)));
    let note = ranks.size === 1 && !ranks.has(null) ? tr("כל ההגדרות האלה באותו דרג נורמטיבי. הכלי אינו קובע איזו מהן גוברת.", "These definitions have the same rank. The tool does not decide which prevails.")
      : tr("מסודר לפי הדרג הנורמטיבי, מהגבוה לנמוך.", "Listed by rank, highest first.");
    if (types.has("guideline")) note += tr(" לנוהל או להנחיה פנימית אין תוקף של חוק. אם יש סתירה לחוק, ההנחיה שגויה.", " An internal guideline has no force of law. If it contradicts a law, the guideline is incorrect.");
    if (types.has("emergency")) note += tr(" תקנות שעת חירום יכולות לשנות חוק באופן זמני.", " Emergency regulations can temporarily change a law.");
    wrap.append(table);
    node.append(wrap, el("p", note));
  }
  return node;
}

const order = ["refers", "referred", "same-target", "same", "spelling", "form", "via", "maybe-refers", "maybe-referred", "own", "different", "deleted"];
const filters = {
  "": ["כל ההגדרות", "All definitions"], ref: ["הגדרות בדרך של הפניה", "Defined by reference"],
  same: ["הגדרות עם נוסח זהה במקום אחר", "Same text elsewhere"], unique: ["נוסח שאינו מופיע במקום אחר", "Text found nowhere else"],
  clash: ["סתירות מפורשות", "Explicit contradictions"],
};
function passes(entry, i) {
  if (!state.filter) return true;
  const d = entry.d[i];
  if (state.filter === "ref") return d.r === "whole" || d.r === "plus";
  const { counts, conflicts } = summary(entry, i);
  if (state.filter === "clash") return conflicts > 0;
  const same = Boolean(counts.same || counts.spelling || counts.form || counts.via);
  return state.filter === "same" ? same : !same && !d.del;
}

function relatedTerms(rows) {
  if (!rows.length) return null;
  const node = el("div", null, "related");
  node.append(el("span", tr("מונחים נפרדים שמכילים את החיפוש:", "Separate terms that contain the search:")));
  for (const [term, n] of rows) {
    const a = el("a");
    a.append(bdi(term), ` (${count(n)})`);
    a.href = "#" + new URLSearchParams({ term });
    node.append(a);
  }
  return node;
}

function draw() {
  box.replaceChildren();
  if (!current) return;
  const { data, entry, found } = current;
  const links = relatedTerms(found.related);
  if (!entry) {
    const text = tr("לא נמצאה הגדרה מסומנת למונח הזה. ייתכן שהוא מוגדר במשפט רגיל, או שמשמעותו נקבעה בפסיקה.",
      "No marked definition of this term was found. It may be defined in ordinary prose, or its meaning may come from case law.");
    box.append(el("p", text));
    status.textContent = text;
    if (links) box.append(links);
    return;
  }
  const instruments = new Set(entry.d.map(d => d.law)).size, total = entry.d.length;
  const size = tr(`${total === 1 ? "הגדרה אחת" : count(total) + " הגדרות"} ב${instruments === 1 ? "דבר חקיקה אחד" : "־" + count(instruments) + " דברי חקיקה"}`,
    `${count(total)} ${total === 1 ? "definition" : "definitions"} in ${count(instruments)} ${instruments === 1 ? "instrument" : "instruments"}`);
  const head = el("div", null, "term-head");
  head.append(hebrew("h2", entry.key), el("p", size));
  status.textContent = size;
  box.append(head);
  if (found.exact?.[2]) box.append(el("p", tr("כולל צורות של מין ומספר: ", "Includes gender and number forms: ") + found.exact[2].join(" · "), "caption"));
  if (links) box.append(links);

  const at = state.pivot === null ? -1 : entry.d.findIndex(d => d.id === state.pivot);
  const pivot = at < 0 ? null : at;
  const rank = i => data.types[data.rows[entry.d[i].law][0]][0] ?? 9;
  const year = i => parseInt(data.rows[entry.d[i].law][1][1]) || 9999;
  let list = entry.d.map((_, i) => i);
  if (pivot !== null) {
    box.append(card(data, entry, pivot, pivot));
    const score = list.map(i => i === pivot ? 0 : conflict(entry, pivot, i) ? -1 : order.indexOf(relations(entry, pivot, i)[0]));
    list = list.filter(i => i !== pivot).sort((a, b) => score[a] - score[b] || rank(a) - rank(b) || year(a) - year(b));
    if (list.length) box.append(el("p", tr("ביחס להגדרה שבמסגרת: קו תחתון מסמן מילים שנוספו, וקו חוצה מסמן מילים שאינן מופיעות.", "Compared with the framed definition, underlined words are added and struck words are absent."), "caption"));
  } else {
    const panel = clashes(data, entry);
    if (panel) box.append(panel);
    if (total > 3) {
      const label = el("label", null, "control"), select = el("select");
      label.append(el("span", tr("סינון ההגדרות", "Filter definitions"), "sr"), select);
      for (const [value, text] of Object.entries(filters)) {
        const option = el("option", tr(...text));
        option.value = value;
        select.append(option);
      }
      select.value = state.filter;
      select.onchange = () => { state.filter = select.value; state.shown = PAGE; draw(); box.querySelector("select").focus(); };
      box.append(label);
    }
    list = list.filter(i => passes(entry, i)).sort((a, b) => rank(a) - rank(b) || year(a) - year(b));
    if (!list.length) box.append(el("p", tr("אין הגדרות שמתאימות לסינון.", "No definitions match the filter.")));
  }
  box.append(...list.slice(0, state.shown).map(i => card(data, entry, i, pivot)));
  const left = list.length - state.shown;
  if (left > 0) {
    const more = button(tr(`הצגת עוד (${count(left)})`, `Show more (${count(left)})`), () => {
      const next = state.shown;
      state.shown += PAGE;
      draw();
      const first = box.querySelectorAll(".definition")[next + (pivot === null ? 0 : 1)];
      first.tabIndex = -1;
      first.focus();
    });
    more.className = "more-definitions";
    box.append(more);
  }
}

function go(term, pivot = null) {
  const params = new URLSearchParams({ term });
  if (pivot !== null) params.set("d", pivot);
  location.hash = params;
}

async function read() {
  const params = new URLSearchParams(location.hash.slice(1));
  const term = params.get("term") ?? "", pivot = params.has("d") ? Number(params.get("d")) : null;
  const turn = ++request;
  const moved = state.pivot !== pivot;
  if (state.term !== term) state.filter = "";
  Object.assign(state, { term, pivot, shown: PAGE });
  if (input.value.trim() !== term) input.value = term;
  if (!term.trim()) {
    current = null;
    status.textContent = "";
    draw();
    return;
  }
  if (!current) box.replaceChildren(el("p", tr("טוען…", "Loading…")));
  try {
    const data = await load();
    const key = termKey(term, data.terms.forms);
    const found = findTerms(term, data.terms);
    const entry = found.exact ? (await json("data/definitions/" + bucket(key) + ".json"))[key] : null;
    if (turn !== request) return;
    current = { data, found, entry: entry && { ...entry, key } };
    draw();
    if (moved) {
      box.focus({ preventScroll: true });
      box.scrollIntoView();
    }
  } catch {
    if (turn !== request) return;
    current = null;
    box.replaceChildren(el("p", tr("לא ניתן לטעון את ההגדרות. נסו שוב.", "Definitions are unavailable. Please try again.")));
  }
}

let timer;
input.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    const term = input.value.trim();
    history.replaceState(null, "", term ? "#" + new URLSearchParams({ term }) : location.pathname + location.search);
    read();
  }, 250);
});
addEventListener("hashchange", read);
document.addEventListener("langchange", draw);
read();
