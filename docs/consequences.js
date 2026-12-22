const el = id => document.getElementById("audit-" + id);
const tr = (he,en) => document.documentElement.lang === "he" ? he : en;
const num = n => n.toLocaleString("en-US");
const labels = () => ({
  open:tr("סתירה פתוחה","Open conflict"),
  blocked:tr("הוכרעה לפי קדימות","Resolved by priority"),
  exclusive:tr("לא חלים יחד","Cannot fire together")
});
const topics = () => ({
  "bank.collect_fee":tr("גביית עמלה על שינוי מועד פירעון","Charging a repayment date change fee"),
  "buyer.rely_on_defect":tr("הסתמכות על פגם שהיה ידוע לקונה","Relying on a defect the buyer knew about"),
  "contract.formed_on_original_offer":tr("פקיעת הצעה וקיבול שהתעכב","Lapse of an offer and delayed acceptance"),
  "employer.employ_child":tr("עבודת נוער בחופשה במקום מסוכן","Vacation work in a designated hazardous place"),
  "insurer.pay_benefits":tr("מרמה בתביעת ביטוח חיים","Fraud in a life insurance claim"),
  "mistaken_party.rescind_for_error":tr("ביטול חוזה בשל טעות סופר","Rescinding a contract over a clerical error"),
  "seller.accept_apartment_payment":tr("שובר תשלום ובטוחות לרוכש דירה","Payment vouchers and apartment buyer protections")
});
const modes = () => ({
  duty:tr("חובה","Duty"), forbid:tr("איסור","Prohibition"), permit:tr("היתר","Permission"),
  exempt:tr("פטור","Exemption"), right:tr("זכות","Right"), deny:tr("שלילת זכות","Denial"),
  holds:tr("קביעה","Affirmation"), excludes:tr("שלילה","Exclusion")
});
function add(parent, tag, value, cls) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (cls) node.className = cls;
  parent.append(node);
  return node;
}
function clear(id) {
  el(id).replaceChildren();
  return el(id);
}
const input = el("search"), filter = el("filter");
let data, limit = 30;
const pairLink = p => data.links.find(l => l.atom === p.atom && p.keys.includes(l.winner) && p.keys.includes(l.loser));
const byId = key => data.rules[key];
const linkRoot = () => "https://github.com/matanpaul/lean-israel-law/blob/" + data.revision + "/contributions/";

function rule(parent,key) {
  const r = byId(key);
  const box = add(parent,"div",undefined,"audit-rule");
  const [rev,line] = key.slice(1).split("L");
  add(box,"a",key,"link").href = linkRoot() + "drafts/" + key + ".json";
  add(box,"span"," · ");
  const source = add(box,"a",r.title + " · §" + r.section,"link");
  source.href = linkRoot() + "sources/" + rev + ".txt#L" + line;
  source.dir = "auto";
  add(box,"blockquote",r.quote).dir = "rtl";
  add(box,"p",r.effect).dir = "auto";
  add(box,"pre",r.when + "\n→ " + r.conclusions.map(([m,a]) => m + "  " + a).join("\n→ "));
  add(box,"small",r.limits).dir = "auto";
}
function pair(parent,p) {
  const edge = pairLink(p), binding = data.bindings[p.atom];
  const applied = edge.basis === "express";
  add(parent,"h3",tr("סוגיה משותפת","Shared issue"));
  add(parent,"pre",p.atom + "\n" + p.keys.map((key,i) => key + "  " + modes()[p.modes[i]]).join("\n"));
  add(parent,"p",binding.reason).dir = "auto";
  add(parent,"h3",applied ? tr("קדימות במודל","Priority in the model") : tr("הצעת קדימות שלא הופעלה","Proposed priority, inactive"));
  add(parent,"pre",edge.winner + "  ≻  " + edge.loser);
  add(parent,"p",edge.reason).dir = "auto";
  const facts = p.effective || p.raw;
  if (facts) {
    add(parent,"h3",p.effective ? tr("מקרה שנותר אחרי קדימות","Witness after priorities") : tr("מקרה לפני קדימות","Witness before priorities"));
    add(parent,"pre",Object.entries(facts).map(([key,values]) =>
      key + "\n" + Object.entries(values).map(([n,v]) => "  " + n + " = " + v).join("\n")).join("\n\n"));
  }
  add(parent,"h3",tr("תנאים משותפים","Shared constraints"));
  add(parent,"pre",binding.conditions.join("\n\n"));
  add(parent,"h3",tr("משפטים בקובץ ההוכחות","Theorems in the proof file"));
  add(parent,"pre","Consequences.lean  ·  raw" + p.id + (p.raw ? "  ·  effective" + p.id : ""));
  for (const key of p.keys) rule(parent,key);
}
function list(keep = new Set()) {
  const needle = input.value.toLowerCase().trim();
  const rules = filter.value === "rules";
  const items = rules ? Object.keys(data.rules) : data.pairs.filter(p => {
    if (filter.value === "cross") return p.keys[0].split("L")[0] !== p.keys[1].split("L")[0];
    return filter.value === "pairs" || filter.value === p.verdict;
  });
  const names = topics();
  const hits = items.filter(item => {
    if (!needle) return true;
    const keys = rules ? [item] : item.keys;
    const parts = rules ? [] : [names[item.atom],pairLink(item).reason];
    for (const k of keys) {
      const r = byId(k);
      parts.push(k,r.title,r.section,r.effect,r.when,r.conclusions.flat().join(" "));
    }
    return parts.join(" ").toLowerCase().includes(needle);
  });
  const box = clear("list");
  box.hidden = hits.length === 0;
  el("more").hidden = hits.length <= limit;
  el("count").textContent = num(Math.min(limit,hits.length)) + tr(" מתוך "," of ") + num(hits.length);
  for (const item of hits.slice(0,limit)) {
    const row = add(box,"details");
    row.id = rules ? item : "pair-" + item.id;
    const summary = add(row,"summary");
    const title = rules ? byId(item).title : names[item.atom] || item.atom.replace(/[._]/g," ");
    const name = add(summary,"span",title);
    name.dir = "auto";
    add(name,"small",rules ? item : item.keys.join("  ·  ")).dir = "ltr";
    if (!rules) add(summary,"small",labels()[item.verdict],item.verdict);
    const expand = () => {
      if (row.children.length > 1) return;
      if (rules) {
        rule(row,item);
        const related = data.pairs.filter(p => p.keys.includes(item));
        if (related.length) {
          for (const p of related) {
            const button = add(row,"button",p.keys.join(" ↔ ") + " · " + labels()[p.verdict],"link");
            button.onclick = () => focusPair(p);
            add(row,"br");
          }
        } else add(row,"p",tr("לא נמצא כלל מנוגד במיפוי הזה. אין קדימות פעילה.","No opposing rule mapped. No active priority."));
      } else pair(row,item);
    };
    row.ontoggle = () => { if (row.open) expand(); };
    if (keep.has(row.id)) { expand(); row.open = true; }
  }
}
function focusPair(p) {
  input.value = p.keys[0];
  filter.value = p.verdict;
  limit = data.pairs.length;
  const id = "pair-" + p.id;
  list(new Set([id]));
  const row = document.getElementById(id);
  row.querySelector("summary").focus({preventScroll:true});
  row.scrollIntoView({block:"start"});
}
const expanded = () => new Set([...el("list").querySelectorAll("details[open]")].map(d => d.id));
function render() {
  const s = data.summary, v = s.results, counts = clear("counts");
  const openIssues = new Set(data.pairs.filter(p => p.verdict === "open").map(p => p.atom)).size;
  for (const [label,n] of [
    [tr("טיוטות שמופו","Drafts mapped"),s.drafts],
    [tr("זוגות עם תוצאות מנוגדות","Pairs with opposing outcomes"),s.comparisons],
    [tr("לא חלים יחד","Cannot fire together"),v.exclusive],
    [tr("הוכרעו לפי קדימות","Resolved by priority"),v.blocked],
    [tr("סתירות פתוחות ב־"+openIssues+" סוגיות","Open conflicts across "+openIssues+" issues"),v.open]
  ]) {
    const row = add(counts,"div");
    add(row,"span",label);
    add(row,"strong",num(n));
  }
  const stories = clear("stories");
  for (const [k,l,title,body] of [
    ["R2935355L60","R2935355L75",tr("מי ידע על הפגם?","Who knew about the defect?"),
     tr("הקונה ידע בעת כריתת החוזה. המוכר לא גילה את העובדות והקונה הודיע מיד. טיוטה אחת מאפשרת להסתמך על הפגם והאחרת שוללת זאת.","The buyer knew at signing. The seller failed to disclose the facts and the buyer gave immediate notice. One draft allows reliance on the defect and the other denies it.")],
    ["R3084928L303","R3104344L122",tr("שעות נוספות בהיריון","Overtime during pregnancy"),
     tr("בחודש החמישי, כשהמעסיק יודע על ההיריון ואין הסכמה בכתב, ההגבלה גוברת במודל על היתר לשעות נוספות.","In month five, the employer knows about the pregnancy and lacks written consent. The model gives the restriction priority over a general overtime permission.")],
    ["R3099043L1517","R3099043L599",tr("שיחה חוזרת לבקשת הצרכן","A requested callback"),
     tr("העוסק יכול להוכיח שהצרכן ביקש שיחה חוזרת. החריג כבר כלול בתנאי האיסור הנוגע למאגר. שני הכללים אינם חלים יחד.","The dealer can prove the customer requested a callback. The registry ban already checks for this exception, so the two rules cannot fire together.")]
  ]) {
    const p = data.pairs.find(p => p.keys.includes(k) && p.keys.includes(l));
    const card = add(stories,"article",undefined,"audit-paper");
    add(card,"small",labels()[p.verdict],p.verdict);
    add(card,"h3",title);
    add(card,"p",body);
    add(card,"button",tr("בדיקת הזוג ←","Inspect pair →"),"link").onclick = () => focusPair(p);
  }
  el("scope").textContent = tr(
    "מיפינו "+num(s.effects)+" תוצאות ב־"+s.revisions+" גרסאות מקור. מתוך "+num(s.issues)+" סוגיות, "+s.shared_issues+" משותפות לכמה כללים. רק ב־"+s.opposed_issues+" סוגיות נמצאו תוצאות מנוגדות, ב־"+s.opposed_rules+" טיוטות. כל יתר הסוגיות נותרו ללא הכרעת קדימות.",
    "We mapped "+num(s.effects)+" consequences across "+s.revisions+" source revisions. Of "+num(s.issues)+" issues, "+s.shared_issues+" are shared by multiple drafts. Only "+s.opposed_issues+" issues contain opposing outcomes, involving "+s.opposed_rules+" drafts. All other issues have no priority decision.");
  el("priorities").textContent = tr(
    "קודדנו "+s.priorities.express+" יחסי קדימות לפי הוראות מפורשות. כלל חזק יותר גובר רק אם הוא חל ולא נדחה בעצמו. "+s.priorities.candidate+" הצעות נוספות לא הופעלו.",
    "We encoded "+s.priorities.express+" priorities based on explicit provisions. A stronger rule overrides another only if it applies and survives its own exceptions. We left "+s.priorities.candidate+" proposed priorities inactive.");
  list(expanded());
}
try {
  const response = await fetch("consequences-data.json" + new URL(import.meta.url).search);
  if (!response.ok) throw Error();
  data = await response.json();
  input.oninput = filter.onchange = () => { limit = 30; list(); };
  el("reset").onclick = () => { input.value = ""; filter.value = "open"; filter.onchange(); };
  el("more").onclick = () => { limit += 50; list(expanded()); };
  render();
  el("results").hidden = false;
  document.addEventListener("langchange",render);
} catch {
  el("counts").textContent = tr("טעינת הנתונים נכשלה. אפשר להוריד את קובץ הראיות.","The data could not load. Download the evidence archive to inspect the results.");
}
