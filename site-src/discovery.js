const $ = id => document.getElementById("dc-" + id);
const tr = (he,en) => document.documentElement.lang === "he" ? he : en;
const number = n => (n ?? 0).toLocaleString("en-US");
const entries = obj => Object.entries(obj).map(([key,v]) => key + " = " + v).join("   ·   ");
const changes = rule => rule.mutations.filter(m => m.lean === "verified");

function add(parent, tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  parent.append(el);
  return el;
}

function comparison({baseline,after}) {
  const box = $("comparison");
  box.replaceChildren();
  const table = add(box,"table");
  const head = add(add(table,"thead"),"tr");
  for (const label of [tr("בדיקה","Check"),tr("לפני","Before"),tr("אחרי","After")])
    add(head,"th",label).scope = "col";
  const body = add(table,"tbody");
  for (const [label,value] of [
    [tr("טיוטות שנסרקו","Drafts scanned"), s=>s.drafts],
    [tr("דוגמאות בדיקה","Test examples"), s=>s.examples],
    [tr("שינויים שזוהו בדוגמאות","Changes caught by examples"), s=>s.mutations.covered],
    [tr("שינויי תוצאה שלא זוהו","Missed changes in outcome"), s=>s.replay.verified]
  ]) {
    const row = add(body,"tr");
    add(row,"th",label).scope = "row";
    for (const s of [baseline,after]) add(row,"td",number(value(s)));
  }
  const count = number(after.examples - baseline.examples);
  const affected = number(baseline.affected);
  add(box,"p",tr("הוספנו " + count + " דוגמאות ל־" + affected + " טיוטות. נוסח הכללים לא השתנה.",
    "We added " + count + " examples to " + affected + " drafts. The rules stayed the same."));
  $("scope").replaceChildren();
  const total = number(baseline.inequalities);
  const equivalent = number(baseline.mutations.equivalent);
  const rejected = number(baseline.replay.variant_rejected);
  add($("scope"),"p",tr("מתוך " + total + " שינויים שנבדקו, " + equivalent + " לא שינו את התוצאה בשום קלט. ב־" +
    rejected + " מקרים נוספים התנאי ההכרחי חשף את השינוי. הבדיקה מוגבלת לשינוי יחיד של הכללת השוויון בהשוואה.",
    "Of " + total + " edits, " + equivalent + " gave the same result for every input. The necessary condition caught another " +
    rejected + ". This test only switches whether a single comparison includes equality."));
  add($("scope"),"p",tr("הדוגמאות מלאכותיות ובודקות את הקוד בלבד. בכוונה נכללו גם קלטים מחוץ להנחות המודל, כמו תאריך אפס או סימון סותר של חלוף מועד. אין להסיק מכאן זכאות משפטית.",
    "These synthetic tests check the encoded conditions. Some deliberately use out-of-domain inputs, such as a zero date or an inconsistent deadline flag. The results do not establish legal entitlement."));
}

function condition(parent,text,index) {
  const code = add(parent,"pre");
  const parts = text.split(/([<>]=?)/);
  parts.forEach((part,i) => {
    if (i === index) add(code,"mark",part);
    else code.append(part);
  });
}

function outcome(yes) {
  return yes ? tr("יש תמיכה","Supported") : tr("אין תמיכה","Unsupported");
}

function showRule(box,key,r,examples) {
  const summary = add(box,"summary");
  const label = add(summary,"span");
  add(label,"bdi",r.title).lang = "he";
  add(label,"bdi",key + "   ·   § " + r.section,"dc-id").dir = "ltr";
  const edits = changes(r);
  add(summary,"small",examples.length ? tr("דוגמאות חדשות · ","New examples · ") + examples.length :
    r.inactive.length ? tr("ללא השפעה","No influence") : tr("תנאי שקול","Equivalent requirement"));
  add(box,"p",r.effect).dir = "auto";
  add(box,"blockquote",r.quote).dir = "auto";
  if (r.inactive.length) {
    add(box,"p",tr("לפי הטיוטה משתנה זה נכלל במכוון אף ששינוי ערכו אינו משנה את התוצאה.",
      "The draft deliberately includes this input even though its value never changes the result."));
    add(box,"pre",r.inactive.join(", "));
  }
  if (r.requirement_kind === "equivalent")
    add(box,"p",tr("התנאי ההכרחי שקול לתנאי הכלל בכל הקלטים.",
      "The necessary condition is equivalent to the rule across all inputs."));
  add(box,"h3",tr("התנאי המקורי","Original condition"));
  condition(box,r.when);
  add(box,"h3",tr("התנאי ההכרחי","Necessary condition"));
  condition(box,r.requires);
  if (examples.length) {
    add(box,"h3",tr("דוגמאות שנוספו · תשובת הכלל המקורי","Added examples · original result"));
    for (const ex of examples) {
      add(box,"strong",outcome(ex.supports));
      add(box,"pre",entries(ex.input),"dc-case");
    }
  }
  for (const m of edits) {
    const original = r.when.split(/([<>]=?)/);
    const index = m.variant.split(/([<>]=?)/).findIndex((v,i)=>i%2 && v!==original[i]);
    add(box,"h3",tr("שינוי שעבר את הבדיקות המקוריות","Edit that passed the original checks"));
    condition(box,m.variant,index);
    add(box,"pre",entries(m.input));
    add(box,"p",tr("מקור · ","Original · ") + outcome(m.original) +
      tr("   /   אחרי השינוי · ","   /   Edited · ") + outcome(!m.original));
  }
  add(box,"h3",tr("הנחות ומגבלות מהטיוטה","Draft assumptions and limits"));
  add(box,"p",r.limits).dir = "auto";
  const [revision,line] = key.slice(1).split("L");
  add(box,"a",tr("מקור בעברית ↗","Hebrew source ↗")).href =
    "https://github.com/matanpaul/lean-israel-law/blob/f7812433992fced5ce0debca292f898db37707b8/contributions/sources/" + revision + ".txt#L" + line;
}

function list(data) {
  const open = new Set([...$("rules").querySelectorAll("details[open]")].map(el=>el.id));
  const query = $("query").value.toLowerCase().trim();
  const filter = $("filter").value;
  const rules = $("rules");
  rules.replaceChildren();
  for (const [key,r] of Object.entries(data.rules)) {
    const examples = data.examples[key] || [];
    if (filter === "affected" && !examples.length ||
        filter === "multiple" && changes(r).length < 2 ||
        filter === "inactive" && !r.inactive.length ||
        filter === "equivalent" && r.requirement_kind !== "equivalent") continue;
    if (query && ![key,r.title,r.section,r.quote,r.effect,r.when].join(" ").toLowerCase().includes(query)) continue;
    const box = add(rules,"details");
    box.id = key;
    box.open = open.has(key);
    showRule(box,key,r,examples);
  }
  $("count").textContent = rules.childElementCount ?
    tr("טיוטות בתצוגה · ","Drafts shown · ") + rules.childElementCount :
    tr("לא נמצאו תוצאות. נסו לאפס את הסינון.","No results. Try resetting the filters.");
  rules.hidden = !rules.childElementCount;
}

const scenarios = {
  "sick-neither":"דמי מחלה מהיום הרביעי ללא החרגות",
  "sick-work":"דמי מחלה עם החרגה בגלל עבודה בתמורה",
  "sick-offer":"דמי מחלה עם החרגה בגלל הצעת עבודה חלופית",
  "sick-both":"דמי מחלה כששתי ההחרגות מתקיימות יחד",
  "hiring-control":"איסור סירוב להעסיק ללא חריג המלונאות",
  "hiring-exempt":"חריג המלונאות ללא פטור אחר או הודעה בטלה",
  "hiring-overlap":"האם חריג המלונאות והאיסור על סירוב להעסיק מתקיימים יחד?",
  "leave-unpaid":"פדיון חופשה שמגיע וטרם שולם",
  "leave-paid":"פדיון חופשה שמגיע ושולם"
};

function render(data) {
  comparison(data);
  list(data);
  const panel = $("interactions");
  panel.replaceChildren();
  for (const row of data.interactions) {
    const box = add(panel,"details");
    const summary = add(box,"summary");
    add(summary,"span",tr(scenarios[row.name],row.description));
    add(summary,"small",row.status === "sat" ? tr("אפשרי","Possible") :
      row.status === "unsat" ? tr("בלתי אפשרי","Impossible") : tr("לא הוכרע","Unknown"));
    add(box,"pre",row.keys.join(" · "));
    if (row.input) {
      add(box,"h3",tr("קלט","Inputs"));
      add(box,"pre",entries(row.input));
      add(box,"h3",tr("תוצאות","Results"));
      add(box,"pre",entries(row.outputs),"dc-case");
    }
    if (row.core) {
      add(box,"h3",tr("הנחות שלא יכולות להתקיים יחד","Jointly impossible assumptions"));
      add(box,"pre",row.core.join(" · "));
    }
  }
  $("report").hidden = false;
}

async function load() {
  const file = "discovery-data.json" + new URL(import.meta.url).search;
  const response = await fetch(file);
  if (!response.ok) throw new Error("Report unavailable");
  const data = await response.json();
  render(data);
  document.addEventListener("langchange",()=>render(data));
  $("query").oninput = $("filter").onchange = ()=>list(data);
  $("clear").onclick = ()=>{
    $("query").value = "";
    $("filter").value = "affected";
    list(data);
    $("query").focus();
  };
}
load().catch(() => {
  $("comparison").textContent = "טעינת הדוח נכשלה. נסו לרענן את הדף. · Could not load the report. Please refresh.";
});
