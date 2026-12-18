const { after, before, test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

const site = path.resolve(__dirname, "../../docs");
const base = "http://preview.test/lean-israel-law/";
const json = name => JSON.parse(fs.readFileSync(path.join(site, "data", name), "utf8"));
const laws = json("laws.json"), index = json("definitions/terms.json");
let browser, core;

before(async () => {
  core = await import(pathToFileURL(path.join(site, "definitions-core.js")).href);
  browser = await chromium.launch({ channel: "chrome" });
});
after(async () => browser?.close());

function entry(term) {
  const key = core.termKey(term, index.forms);
  return json(`definitions/${core.bucket(key)}.json`)[key];
}
function at(e, title, section) {
  const hits = e.d.map((d, i) => i).filter(i => laws[e.d[i].law][0] === title && (!section || e.d[i].sec === section));
  assert.equal(hits.length, 1, title);
  return hits[0];
}

test("published definitions show each relation and their combinations", () => {
  const salaried = entry("עובד במשכורת");
  const severance = at(salaried, "חוק פיצויי פיטורים"), sick = at(salaried, "חוק דמי מחלה");
  const notice = at(salaried, "חוק הודעה מוקדמת לפיטורים ולהתפטרות");
  assert.deepEqual(core.relations(salaried, sick, severance), ["spelling"]);
  // One definition refers to a second law and, through it, matches a third.
  assert.deepEqual(core.relations(salaried, notice, severance), ["refers"]);
  assert.deepEqual(core.relations(salaried, severance, notice), ["referred"]);
  assert.deepEqual(core.relations(salaried, notice, sick), ["via"]);
  assert.deepEqual(core.relations(salaried, notice, at(salaried, "תקנות הביטוח הלאומי (חישוב שכר העבודה הרגיל)")), ["different"]);

  const client = entry("מזמין שירות");
  const hours = at(client, "חוק שעות עבודה ומנוחה");
  assert.deepEqual(core.relations(client, hours, at(client, "חוק עבודת הנוער")), ["same"]);
  assert.deepEqual(core.relations(client, hours, at(client, "חוק להגברת האכיפה של דיני העבודה")), ["different"]);
});

test("two laws can adopt one source, and grammatical gender alone is no difference", () => {
  const e = entry("הסכם קיבוצי");
  const sitting = at(e, "חוק הזכות לעבודה בישיבה ובתנאים הולמים"), minimum = at(e, "חוק שכר מינימום");
  assert.deepEqual(core.relations(e, sitting, minimum), ["same-target", "form"]);
});

test("equal words that point into each law are not called the same", () => {
  const row = (id, law, extra = {}) => ({ id, law, t: "א", n: 1, x: "כאמור בסעיף 2", g: [0, 0, 0], ...extra });
  assert.deepEqual(core.relations({ d: [row(1, 1, { own: 1 }), row(2, 2, { own: 1 })] }, 0, 1), ["own"]);
  const cites = to => ({ r: "whole", refs: [{ w: "כהגדרתו בחוק", s: "resolved", to }] });
  assert.deepEqual(core.relations({ d: [row(1, 1, cites(7)), row(2, 2, cites(8))] }, 0, 1), ["own"]);
});

const shards = () => fs.readdirSync(path.join(site, "data/definitions"))
  .filter(name => /^[0-9a-f]{2}\.json$/.test(name)).map(name => [name.slice(0, 2), json(`definitions/${name}`)]);

test("every printed term finds its own entry in the published index", () => {
  const known = new Set(index.terms.map(row => row[0])), missed = [];
  let checked = 0;
  for (const [name, shard] of shards()) for (const [key, e] of Object.entries(shard)) for (const d of e.d) {
    checked++;
    if (core.termKey(d.t, index.forms) !== key || core.bucket(key) !== name || !known.has(key)) missed.push([d.id, d.t, key]);
  }
  assert.ok(checked > 59000);
  assert.deepEqual(missed, []);
  for (const term of ["משכנתה", "עמותה"]) assert.equal(core.findTerms(term, index).exact[0], term);
});

test("a candidate target is shown but never asserted", () => {
  // Definition 15769 cites section 7. The law defines the term in sections 3 and 23.
  const e = entry("מאגר מידע");
  const citing = e.d.findIndex(d => d.refs?.[0].w === "כהגדרתם בסעיף 7 לחוק" && d.refs[0].f === "elsewhere");
  const law = at(e, "חוק הגנת הפרטיות", "3");
  assert.deepEqual(e.d[citing].refs[0].m.includes(e.d[law].id), true);
  assert.equal(e.d[citing].refs[0].d, undefined);
  assert.deepEqual(core.relations(e, citing, law), ["maybe-refers", "different"]);
  assert.deepEqual(core.relations(e, law, citing), ["maybe-referred", "different"]);
  for (const [, shard] of shards()) for (const [key, other] of Object.entries(shard)) for (const d of other.d) for (const ref of d.refs ?? []) {
    if (ref.d) assert.ok(ref.s === "resolved" && !ref.e && !ref.u && ["section", "law", undefined].includes(ref.f), key);
    assert.ok(!(ref.d && ref.m), key);
  }
});

test("a candidate neither proves equality nor a contradiction", () => {
  const row = (id, g, extra = {}) => ({ id, law: id, t: "א", n: 1, x: "א", g: [g, g, g], ...extra });
  const citing = extra => row(1, 0, { r: "whole", refs: [{ w: "כהגדרתו בסעיף 7 לחוק", s: "resolved", to: 2, f: "elsewhere", l: ["7"], ...extra }] });
  const e = extra => ({ d: [citing(extra), row(2, 1), row(3, 1)], c: [["value", [[0, "5"], [1, "6"]]]] });
  assert.deepEqual(core.relations(e({ d: [2] }), 0, 2), ["via"]);
  assert.deepEqual(core.relations(e({ m: [2] }), 0, 2), ["different"]);
  assert.equal(core.conflict(e({ m: [2] }), 0, 1), null);
});

test("notation and identifiers do not make a contradiction, a changed threshold does", () => {
  const any = e => e.d.some((_, i) => e.d.some((_, j) => core.conflict(e, i, j)));
  for (const term of ["עבודת לילה", "זמן מנוחה", "ניגוד חזותי"]) assert.equal(any(entry(term)), false, term);
  const small = entry("יצרן קטן");
  const at700 = small.d.findIndex(d => d.x.includes("אינה עולה על 700,000")), at300 = small.d.findIndex(d => d.x.includes("אינה עולה על 300,000"));
  assert.deepEqual(core.conflict(small, at700, at300), { kind: "value", values: ["700,000", "300,000"] });
  const row = id => ({ id, law: id, t: "א", n: 1, x: "א", g: [id, id, id] });
  const times = { d: [row(0), row(1), row(2)], c: [["value", [[0, "22", "22:00"], [1, "22:00", "22:00"], [2, "23:00", "23:00"]]]] };
  assert.equal(core.conflict(times, 0, 1), null);
  assert.deepEqual(core.conflict(times, 0, 2).values, ["22", "23:00"]);
});

test("contradictions are explicit and carry the legal rank", () => {
  const e = entry("עובד");
  const safety = at(e, "פקודת הבטיחות בעבודה"), insurance = at(e, "חוק הביטוח הלאומי", "94");
  assert.deepEqual(core.conflict(e, safety, insurance), { kind: "scope", values: ["לרבות עובד עצמאי", "למעט עובד עצמאי"] });
  assert.equal(core.conflict(e, safety, safety), null);
  const { types } = json("definitions/instruments.json");
  assert.equal(core.authority("law", "ordinance", types), "equal");
  assert.equal(core.authority("basic", "law", types), "a");
  assert.equal(core.authority("order", "law", types), "b");
  assert.equal(core.authority("guideline", "law", types), "guideline-a");
  assert.equal(core.authority("military", "law", types), "unknown");
});

test("search keeps separate terms separate", () => {
  const { exact, related } = core.findTerms("עובדת", index);
  assert.equal(exact[0], "עובד");
  assert.ok(related.some(row => row[0] === "עובד זר"));
  for (const [a, b] of [["שכר", "שכיר"], ["שכיר", "שוכר"], ["חבר", "חברה"]])
    assert.notEqual(core.termKey(a, index.forms), core.termKey(b, index.forms));
});

test("word differences rebuild both texts", () => {
  const a = "מי שמקבל אצלו שירות מקבלן שירות, במסגרת עסקו", b = "מי שמקבל אצלו שירות מקבלן, במסגרת עסקו;";
  const parts = core.difference(a, b);
  assert.deepEqual(parts.filter(p => p[0]).map(p => p[0]).includes(-1), true);
  assert.equal(parts.filter(p => p[0] >= 0).map(p => p[1]).join(" "), b);
});

for (const language of ["he", "en"]) test(`definitions page in ${language}`, async t => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    if (!url.href.startsWith(base)) return route.abort();
    return route.fulfill({ path: path.join(site, url.pathname.slice(new URL(base).pathname.length)) });
  });
  await page.goto(base + "definitions.html");
  if (language === "en") await page.click("#lang");
  await page.fill("#term", "עובד");
  await page.locator(".clashes").waitFor();
  const clashes = await page.locator(".clashes").innerText();
  assert.ok(clashes.includes("לרבות עובד עצמאי") && clashes.includes("1970"));
  assert.ok(clashes.includes(language === "en" ? "Ordinance" : "פקודה"));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);

  await page.fill("#term", "עובד במשכורת");
  await page.locator(".term-head h2", { hasText: "עובד במשכורת" }).waitFor();
  const sick = page.locator(".definition", { hasText: "חוק דמי מחלה, תשל\"ו-1976" });
  await sick.getByRole("button").click();
  await page.locator(".pivot").waitFor();
  const text = await page.locator("#definitions").innerText();
  for (const label of language === "en" ? ["Same except spelling or punctuation", "Same through the reference", "Different text"]
    : ["זהה למעט כתיב או פיסוק", "זהה דרך ההפניה", "נוסח שונה"]) assert.ok(text.includes(label), label);
  await page.evaluate(fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8"));
  const { violations } = await page.evaluate(() => axe.run("#main"));
  assert.deepEqual(violations.map(v => [v.id, v.nodes[0].html]), []);

  await page.goBack();
  await page.locator(".pivot").waitFor({ state: "detached" });
  await page.fill("#term", "מאגר מידע");
  await page.locator(".definition", { hasText: "כהגדרתם בסעיף 7 לחוק" })
    .getByText(language === "en" ? "The exact target is not confirmed. Possible definitions: 2" : "היעד המדויק לא אומת. הגדרות אפשריות: 2").first().waitFor();
  await page.fill("#term", "מונחשאינוקיים");
  await page.getByText(language === "en" ? /No marked definition/ : /לא נמצאה הגדרה מסומנת/).first().waitFor();
});
