const el = id => document.getElementById("audit-" + id);
const tr = (he,en) => document.documentElement.lang === "he" ? he : en;
const num = n => n.toLocaleString("en-US");
const labels = () => ({
  separate:tr("הכרעות נפרדות","Separate decisions"),
  open:tr("סתירה פתוחה","Open conflict"),
  blocked:tr("הוכרעה לפי קדימות","Resolved by priority"),
  exclusive:tr("לא חלים יחד","Cannot fire together")
});
const topics = () => ({
  "zjoin.unemployment_voluntary_stop":tr("עזיבה מרצון ודמי אבטלה","Voluntary departure and unemployment benefits"),
  "zjoin.guided_tour_hearing_system":tr("מערכת עזר לשמיעה בסיור","Hearing assistance on a guided tour"),
  "planning_member.cast_vote_on_matter":tr("הצבעה מכרעת ועניין אישי","A tie-breaking vote and a personal interest"),
  "permit_applicant.pay_permit_fee":tr("אגרת שינוי תוכנית ופטור לרשות מקומית","An amendment fee and a local authority exemption"),
  "stair_door.allow_reentry_under_32114":tr("חזרה מחדר מדרגות בבניין מגורים","Reentry from a residential stairwell"),
  "residential_door.selected_general_requirement_applies":tr("חריג לדרישה כללית בדלת מגורים","Exception to a general residential door requirement"),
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
  if (r.basis) add(box,"small",tr("בסיס הסיווג המקומי המוצע · ","Provisional local classification · ") + r.basis);
  const revised = data.pairs.find(p => p.review?.projection?.key === key)?.review.projection;
  if (revised) add(box,"small",tr("תוצאה במיפוי המקורי","Original mapping"));
  add(box,"pre",r.when + "\n→ " + r.conclusions.map(([m,a]) => m + "  " + a).join("\n→ "));
  if (revised) {
    add(box,"small",tr("תוצאה לאחר הבדיקה","Reviewed consequence"));
    add(box,"pre","→ " + revised.mode + "  " + revised.atom);
  }
  add(box,"small",r.limits).dir = "auto";
}
function witness(parent, facts) {
  add(parent,"pre",Object.entries(facts).map(([key,values]) =>
    key + "\n" + Object.entries(values).map(([n,v]) => "  " + n + " = " + v).join("\n")).join("\n\n"));
}
function review(parent,p) {
  const r = p.review;
  const type = {
    case:tr("קדימות לפי הנמקת בית המשפט","Priority from judicial reasoning"),
    statutory:tr("קדימות לפי פרשנות החוק","Priority inferred from legislation"),
    open:tr("השאלה נשארה פתוחה","Question left open"),
    guard:tr("תנאי תחולה מדויק יותר","Narrowed conditions"),
    separate:tr("הפרדת התוצאות","Separate decisions")
  };
  const box = add(parent,"div",undefined,"audit-review");
  add(box,"h3",type[r.treatment]);
  if (document.documentElement.lang === "he") add(box,"p",r.he);
  const analysis = add(box,"div");
  analysis.lang = "en";
  analysis.dir = "ltr";
  add(analysis,"p",r.analysis);
  if (r.scope) {
    for (const [title,key] of [["Legislative history","history"],["What the courts decided","case"],
      ["How the model applies it","recommendation"]]) {
      add(analysis,"h4",title);
      add(analysis,"p",r[key]);
    }
    if (r.limits) add(analysis,"p",r.limits);
    add(analysis,"h4","Conditions for this priority");
    const conditions = add(analysis,"ul");
    for (const value of Object.values(r.scope)) add(conditions,"li",value);
    add(analysis,"h4","What changes the result?");
    add(analysis,"p",r.comparison);
    add(analysis,"p","If a condition is unconfirmed, leave the case for review. Switching off this priority reproduces the earlier overlap.");
  } else {
    add(analysis,"p",r.case);
    add(analysis,"p",r.recommendation);
  }
  if (r.projection) add(box,"pre",r.projection.key + " → " + r.projection.mode + "  " + r.projection.atom);
  add(box,"h3",tr("חקיקה ופסיקה","Legislation and case law"));
  for (const {label,url} of r.sources) {
    const link = add(box,"a",label,"link");
    link.href = url;
    link.dir = "ltr";
    link.lang = "en";
  }
}
function pair(parent,p) {
  const edge = pairLink(p), binding = data.bindings[p.atom];
  add(parent,"a",tr("קישור לזוג הזה","Link to this pair"),"link").href = "?pair=" + p.keys.join("-");
  if (p.review) review(parent,p);
  const applied = edge.basis !== "candidate";
  add(parent,"h3",p.review?.projection ? tr("ההשוואה המקורית","Original comparison") : tr("סוגיה משותפת","Shared issue"));
  add(parent,"pre",p.atom + "\n" + p.keys.map((key,i) => key + "  " + modes()[p.modes[i]]).join("\n"));
  add(parent,"p",binding.reason).dir = "auto";
  if (applied || !p.review) {
    add(parent,"h3",applied ? tr("קדימות במודל","Priority in the model") : tr("הצעת קדימות שלא הופעלה","Proposed priority, inactive"));
    add(parent,"pre",edge.winner + "  ≻  " + edge.loser);
    if (!p.review) add(parent,"p",edge.reason).dir = "auto";
  }
  const facts = p.effective || p.raw;
  if (facts && !p.review?.projection) {
    add(parent,"h3",p.effective ? tr("מקרה שנותר אחרי קדימות","Witness after priorities") : tr("מקרה לפני קדימות","Witness before priorities"));
    witness(parent,facts);
  }
  if (p.firstWitness) {
    const first = add(parent,"details");
    add(first,"summary",tr("המקרה לאחר הבדיקה הראשונה","Witness after the first review"));
    witness(first,p.firstWitness);
  }
  if (p.original) {
    const original = add(parent,"details");
    add(original,"summary",tr("הדוגמה המקורית לפני הבדיקה","Original witness before review"));
    witness(original,p.original);
  }
  add(parent,"h3",tr("תנאים משותפים","Shared constraints"));
  add(parent,"pre",binding.conditions.join("\n\n"));
  add(parent,"h3",tr("משפטים בקובץ ההוכחות","Theorems in the proof file"));
  const proofs = ["raw" + p.id];
  if (p.raw) proofs.push("effective" + p.id);
  if (p.original) proofs.unshift("Original.effective" + p.id);
  if (p.firstWitness) {
    proofs.push("FirstReview.effective" + p.id, "scope" + p.id, p.id === 14 ? "noticeAndKnowledge" : "grossAndPayable");
  }
  if (p.review?.winner || (p.atom.startsWith("zjoin.") && p.verdict === "blocked")) proofs.push("override" + p.id, "control" + p.id);
  if (p.review?.projection) proofs.push("joint" + p.id);
  if (p.review?.condition && !applied) proofs.push("reachable" + p.id + "_0", "reachable" + p.id + "_1");
  add(parent,"pre","Consequences.lean  ·  " + proofs.join("  ·  "));
  for (const key of p.keys) rule(parent,key);
}
function list(keep = new Set()) {
  const needle = input.value.toLowerCase().trim();
  const x = data.expansion;
  const rules = {rules:Object.keys(data.rules), newRules:data.update.rules, expandedRules:x.rules,
                 batchRules:x.batch.added, repairs:x.batch.repairs}[filter.value];
  const batch = new Set(x.batch.added);
  const items = rules || data.pairs.filter(p => {
    if (filter.value === "expansion") return x.pairs.includes(p.id);
    if (filter.value === "batchPairs") return p.keys.some(k => batch.has(k));
    if (filter.value === "scoped") return !!p.firstWitness;
    if (filter.value === "reviewed") return !!p.review;
    if (filter.value === "newPairs") return data.update.pairs.includes(p.id);
    if (filter.value === "cross") return p.keys[0].split("L")[0] !== p.keys[1].split("L")[0];
    return filter.value === "pairs" || filter.value === p.verdict;
  });
  const names = topics();
  for (const pair of data.pairs) {
    if (names[pair.atom]) continue;
    const [a,b] = pair.keys.map(byId);
    const english = pair.atom.replace(/^zjoin\./, "").replace(/[._]/g," ");
    const hebrew = a.title + " §" + a.section + " · " + (a.title === b.title ? "" : b.title + " ") + "§" + b.section;
    names[pair.atom] = tr(hebrew, english.charAt(0).toUpperCase() + english.slice(1));
  }
  const hits = items.filter(item => {
    if (!needle) return true;
    const keys = rules ? [item] : item.keys;
    const parts = rules ? [] : [names[item.atom],pairLink(item).reason,data.bindings[item.atom].reason,JSON.stringify(item.review)];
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
    const title = rules ? byId(item).title : tr(names[item.atom],item.review?.title || names[item.atom]) || item.atom.replace(/[._]/g," ");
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
const expanded = () => new Set([...el("list").querySelectorAll(":scope > details[open]")].map(d => d.id));
function render() {
  const s = data.summary, v = s.results, counts = clear("counts");

  for (const [label,n] of [
    [tr("טיוטות שמופו","Drafts mapped"),s.drafts],
    [tr("זוגות עם תוצאות מנוגדות","Pairs with opposing outcomes"),s.comparisons],
    [tr("לא חלים יחד","Cannot fire together"),v.exclusive],
    [labels().separate,v.separate],
    [tr("הוכרעו לפי קדימות","Resolved by priority"),v.blocked],
    [tr("סתירות שנותרו בתנאים שנבדקו","Open conflicts within the stated conditions"),v.open]
  ]) {
    const row = add(counts,"div");
    add(row,"span",label);
    add(row,"strong",num(n));
  }
  const x = data.expansion, g = data.screen, d = data.discovery;
  const batch = new Set(x.batch.added);
  const pairs = data.pairs.filter(p => p.keys.some(k => batch.has(k)));
  const linked = new Set(pairs.flatMap(p => p.keys).filter(k => batch.has(k)));
  const blocked = pairs.filter(p => p.verdict === "blocked").length;
  const exclusive = pairs.filter(p => p.verdict === "exclusive").length;
  const snapshot = clear("snapshot");
  const repository = "https://github.com/matanpaul/lean-israel-law/";
  add(snapshot,"a",tr("גרסת הקורפוס","Corpus snapshot") + " · " + data.revision.slice(0,8),"link").href = repository + "tree/" + data.revision + "/contributions/drafts";
  add(snapshot,"span"," · Z3 " + data.z3 + " · " + data.lean.split(":").pop());
  el("growth").textContent = tr(
    `מאז הדוח על ${num(x.previous)} טיוטות נוספו ${num(x.rules.length)} טיוטות. בדקנו ${x.pairs.length} זוגות מנוגדים נוספים. ב־${x.results.exclusive} מהם התנאים אינם יכולים להתקיים יחד וב־${x.results.blocked} הקדימות הכריעה.`,
    `We mapped ${num(x.rules.length)} drafts added since the ${num(x.previous)}-draft report. Of ${x.pairs.length} new opposing pairs, ${x.results.exclusive} cannot trigger together and ${x.results.blocked} need a priority to prevent a conflict.`);
  el("batch").textContent = tr(
    `מתוך ${num(batch.size)} התוספות בקבוצה האחרונה, ${linked.size} טיוטות משתתפות ב־${pairs.length} זוגות מנוגדים. ב־${exclusive} התנאים שוללים זה את זה וב־${blocked} הופעלה קדימות. נכללו גם ${x.batch.repairs.length} טיוטות שתוקנו בעקבות משוב.`,
    `Of the ${num(batch.size)} additions in the latest batch, ${linked.size} participate in ${pairs.length} opposing pairs. In ${exclusive}, the triggers exclude one another. In ${blocked}, a priority applies. The audit also covers ${x.batch.repairs.length} drafts corrected after review.`);
  el("screen").textContent = tr(
    `מתוך ${num(g.total_pairs)} זוגות אפשריים, ב־${num(g.shared_pairs)} יש קלט באותו שם וטיפוס. בדקנו אותם בהנחה שהקלט משותף. ב־${num(g.factored_pairs)} זוגות אפשר לשלב דוגמאות נפרדות כשהדגל המשותף היחיד כבוי. שם זהה אינו מוכיח זהות משפטית.`,
    `Of ${num(g.total_pairs)} possible pairs, ${num(g.shared_pairs)} share an input name and type. We tested what happens if these inputs refer to the same facts. For ${num(g.factored_pairs)} pairs we could combine individual witnesses with the sole shared flag set to false. A matching name does not establish a legal connection.`);
  el("mutations").textContent = tr(
    `Lean בדקה ${num(d.examples)} דוגמאות ואת התנאים ההכרחיים בכל הטיוטות. Z3 בדק ${num(d.inequalities)} שינויים בגבולות. הדוגמאות זיהו ${num(d.mutations.covered)} שינויים ו־${d.mutations.equivalent} היו שקולים למקור.`,
    `Lean checked ${num(d.examples)} examples and every draft’s necessary condition. Z3 tested ${num(d.inequalities)} boundary edits. Examples caught ${num(d.mutations.covered)} and ${d.mutations.equivalent} were equivalent to the original.`);
  const cards = clear("examples");
  for (const [atom,body] of [
    ["zjoin.unemployment_voluntary_stop",tr(
      "במודל, מבוטח שעומד בתנאי הזכאות הכלליים ועזב מרצונו ללא הצדקה מפעיל גם את החריג בימים 1–90. החריג גובר רק לגבי היום שנבדק.",
      "A worker meets the general eligibility test and left voluntarily without justification. On days 1–90 the modeled exclusion defeats the general claim for the day under review.")],
    ["zjoin.guided_tour_hearing_system",tr(
      "באותו סיור, הפטור חל במודל עד 200 מ״ר או בפחות מ־30 סיורים בשנה. החובה שנבדקה דורשת שטח גדול יותר ולפחות 30 סיורים. אין חפיפה.",
      "The modeled exemption covers up to 200 m² or fewer than 30 tours a year. The duty requires a larger area and at least 30 tours. Using the same area and count rules out overlap.")]
  ]) {
    const p = data.pairs.find(pair => pair.atom === atom);
    const card = add(cards,"article",undefined,"audit-paper");
    add(card,"small",labels()[p.verdict],p.verdict);
    add(card,"h3",topics()[atom]);
    add(card,"p",body);
    add(card,"button",tr("בדיקת הזוג ←","Inspect pair →"),"link").onclick = () => focusPair(p);
  }
  el("delta").textContent = tr(
    "הבדיקה הראשונה צמצמה את מספר הסתירות מ־"+s.baseline.open+" ל־"+s.firstReview.open+". בעקבות עיון נוסף בפסיקה, בתקנות ובהיסטוריה החקיקתית הוספנו שתי קדימויות מותנות. בתנאים שנבדקו לא נותרה סתירה. אם תנאי חסר, המקרה דורש בדיקה נוספת.",
    "The first review reduced "+s.baseline.open+" conflicts to "+s.firstReview.open+". After checking judgments, regulations and legislative history, we added two conditional priorities. No conflict remains within those conditions. Cases outside them still need review.");
  const stories = clear("stories");
  for (const [k,l,title,body] of [
    ["R2935355L60","R2970213L51",tr("האם הודעה בזמן מספיקה?","Is timely notice enough?"),
     tr("הקונה הודיע בזמן. אם המוכר הוכיח שהקונה ידע על אותו ליקוי בעת החתימה ולא היה צפוי תיקון, ההודעה לבדה אינה מקימה זכות לתיקון במודל.","The buyer gave notice on time. If the seller proves the buyer knew of that same defect at signing and no correction was expected, notice alone cannot support the modeled repair claim.")],
    ["R3098661L7956","R3098661L7980",tr("מה קורה לאגרת השינוי?","What happens to the fee?"),
     tr("האגרה מחושבת גם כשיש פטור. המודל פוטר מתשלום רק כשזו אגרת אותו היתר והעבודה לאחר השינוי היא לצורכי הרשות עצמה.","The gross charge is still calculated. The model exempts payment only for the same permit fee when the changed work serves the municipal applicant’s own needs.")],
  ]) {
    const p = data.pairs.find(p => p.keys.includes(k) && p.keys.includes(l));
    const card = add(stories,"article",undefined,"audit-paper");
    const basis = p.review?.treatment === "case" ? tr("יישום פסיקה","Case law") : tr("פרשנות חקיקה","Statutory interpretation");
    add(card,"small",basis,p.verdict);
    add(card,"h3",title);
    add(card,"p",body);
    add(card,"button",tr("בדיקת הזוג ←","Inspect pair →"),"link").onclick = () => focusPair(p);
  }
  for (const [id,keys,theorem] of [
    ["door-links",["R3098661L1081","R3098661L8141"],"panicThreshold"],
    ["payment-links",["R3099041L3024","R3099041L3027"],"paymentBoundary"]
  ]) {
    const links = clear(id);
    for (const k of keys) {
      add(links,"a","§" + byId(k).section,"link").href = linkRoot() + "drafts/" + k + ".json";
      add(links,"span"," · ");
    }
    add(links,"bdi","Scenarios.lean · " + theorem);
  }
  el("scope").textContent = tr(
    "מיפינו "+num(s.effects)+" תוצאות ב־"+s.revisions+" גרסאות מקור. מתוך "+num(s.issues)+" סוגיות, "+s.shared_issues+" משותפות לכמה כללים. רק ב־"+s.opposed_issues+" סוגיות נמצאו תוצאות מנוגדות, ב־"+s.opposed_rules+" טיוטות. כל יתר הסוגיות נותרו ללא הכרעת קדימות.",
    "We mapped "+num(s.effects)+" consequences across "+s.revisions+" source revisions. Of "+num(s.issues)+" issues, "+s.shared_issues+" are shared by multiple drafts. Only "+s.opposed_issues+" issues contain opposing outcomes, involving "+s.opposed_rules+" drafts. All other issues have no priority decision.");
  el("priorities").textContent = tr(
    "קודדנו "+s.priorities.express+" יחסי קדימות לפי הוראות מפורשות. הוספנו שמונה לפי פרשנות החקיקה ושניים לפי הנמקה בפסיקה. כלל חזק יותר גובר רק אם הוא חל ולא נדחה בעצמו. "+s.priorities.candidate+" הצעות נוספות לא הופעלו.",
    "We encoded "+s.priorities.express+" priorities based on explicit provisions. The reviews add eight statutory inferences and two priorities based on judicial reasoning. A stronger rule overrides another only if it applies and survives its own exceptions. We left "+s.priorities.candidate+" proposed priorities inactive.");
  list(expanded());
}
try {
  const response = await fetch("consequences-data.json" + new URL(import.meta.url).search);
  if (!response.ok) throw Error();
  data = await response.json();
  input.oninput = filter.onchange = () => { limit = 30; list(); };
  el("reset").onclick = () => { input.value = ""; filter.value = "reviewed"; filter.onchange(); };
  el("more").onclick = () => { limit += 50; list(expanded()); };
  for (const [id,value] of [["batch-rules","batchRules"],["batch-pairs","batchPairs"],["repairs","repairs"],["expansion","expansion"],["reviewed","reviewed"],["scoped","scoped"],["new-pairs","newPairs"],["new-rules","newRules"]]) {
    el(id).onclick = () => {
      input.value = "";
      filter.value = value;
      filter.onchange();
      filter.focus({preventScroll:true});
      el("explore").scrollIntoView();
    };
  }
  render();
  el("results").hidden = false;
  const params = new URL(location.href).searchParams;
  const view = params.get("view");
  if ([...filter.options].some(o => o.value === view)) {
    filter.value = view;
    filter.onchange();
    el("explore").scrollIntoView();
  } else if (location.hash === "#audit-latest") {
    el("latest").scrollIntoView();
  }
  const target = params.get("pair");
  const selected = data.pairs.find(p => p.keys.join("-") === target);
  if (selected) focusPair(selected);
  document.addEventListener("langchange",render);
} catch {
  el("counts").textContent = tr("טעינת הנתונים נכשלה. אפשר להוריד את קובץ הראיות.","The data could not load. Download the evidence archive to inspect the results.");
}
