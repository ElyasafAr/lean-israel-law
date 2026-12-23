const el = id => document.getElementById("tx-" + id);
const tr = (he,en) => document.documentElement.lang === "he" ? he : en;
const num = n => n.toLocaleString("en-US");
const bool = b => b ? tr("נתמך","Supported") : tr("אין תמיכה","No support");
const values = obj => Object.entries(obj).map(([k,v]) => k+" = "+v).join("\n");
let data, base, limit = 25;
const input = el("query"), filter = el("filter");

function put(parent,tag,content,cls) {
  const n = document.createElement(tag);
  if (content !== undefined) n.textContent = content;
  if (cls) n.className = cls;
  parent.append(n);
  return n;
}
function link(parent,title,url) {
  const a = put(parent,"a",title,"link");
  a.href = url;
  a.dir = "auto";
  return a;
}
const source = (rev,a,b=a) => base+"sources/"+rev+".txt#L"+a+(a===b ? "" : "-L"+b);
const revision = key => key.slice(1).split("L")[0];
function entry(box,id,title,key,tag,cls,fill,expanded) {
  const node = put(box,"details");
  node.id = id;
  const summary = put(node,"summary");
  const span = put(summary,"span",title);
  span.dir = "auto";
  put(span,"small",key).dir = "ltr";
  put(summary,"small",tag,cls);
  const build = () => { if (node.children.length === 1) fill(node); };
  node.ontoggle = () => { if (node.open) build(); };
  if (expanded.has(id)) { build(); node.open = true; }
}
function passage(box,key,r) {
  link(box,r.title+" · §"+r.section,source(revision(key),r.first,r.last));
  put(box,"span"," · ");
  link(box,key,base+"drafts/"+key+".json");
  put(box,"blockquote",r.quote).lang = "he";
}
function compare(box,r) {
  const key = r.key, rule = data.rules[key];
  link(box,tr("קישור לבדיקה","Link to review"),"?case="+key);
  put(box,"h3",tr("הנוסח שצוטט","Quoted passage"));
  passage(box,key,rule);
  put(box,"h3",tr("הוראה שנבדקה בהשוואה","Passage used for comparison"));
  link(box,tr("למקור העברי","Pinned Hebrew text"),source(r.revision,...r.source_lines));
  put(box,"blockquote",r.scopeQuote).lang = "he";
  put(box,"p",tr(r.he,r.analysis));
  if (document.documentElement.lang==="he") {
    const analysis = put(box,"p",r.analysis);
    analysis.lang = "en";
    analysis.dir = "ltr";
  }
  put(box,"h3",tr("קלט משותף לשני המקרים","Facts held constant"));
  put(box,"pre",values(r.inputs));
  const grid = put(box,"div",undefined,"tx-outcomes");
  for (const [title,extra,result] of [[tr("דוגמה מבדילה","Distinguishing case"),r.additional,r.witness],
    [tr("בקרה","Control"),r.controls[0],r.control1]]) {
    const cell = put(grid,"div");
    put(cell,"b",title);
    put(cell,"pre",values(extra));
    put(cell,"p",tr("בטיוטה · ","Draft · ")+bool(result.before));
    put(cell,"p",tr("בקריאה הנבדקת · ","Proposed reading · ")+bool(result.after));
  }
  if (r.atom) put(box,"pre",r.atom);
  put(box,"h3",tr("תנאי מקורי","Original condition"));
  put(box,"pre",rule.when);
  put(box,"h3",tr("תנאי מוצע לבדיקה","Proposed condition"));
  put(box,"pre",r.refined);
  if (r.other) link(box,tr("טיוטת החריג · ","Exclusion draft · ")+r.other,"?rule="+r.other);
  put(box,"h3",tr("הוכחות ומקורות","Proofs and sources"));
  put(box,"pre","Readings.lean\nCheck."+key+"\nwitness · control1 · direction"+(r.other ? " · linked" : ""));
  const links = put(box,"div",undefined,"tx-links");
  for (const s of r.sources) link(links,s.label,s.url);
}
function draft(box,k,r) {
  link(box,tr("קישור לכלל","Link to rule"),"?rule="+k);
  put(box,"h3",tr("מקור ותוצאה","Source and effect"));
  passage(box,k,r);
  if (r.continuation) {
    put(box,"h3",tr("המשך השורה אחרי הציטוט","Continuation after the quotation"));
    put(box,"blockquote",r.continuation);
  }
  put(box,"p",r.effect).dir="auto";
  put(box,"pre",r.when+"\n→ "+r.conclusions.map(c=>c.join("  ")).join("\n→ "));
  put(box,"p",r.limits).dir="auto";
  put(box,"h3",tr("בדיקות התרגום","Translation checks"));
  put(box,"pre",r.file+" · Draft."+k+"\nreference_when · reference_requires · necessary · probe0 · probe1\nrequires   "+r.requires);
  put(box,"p",tr("דוגמאות מקוריות · ","Original examples · ")+r.examples+tr("   שינויים שנבדקו · ","   Edits · ")+r.mutations+
    tr("   שקולים · ","   Equivalent · ")+r.equivalent+tr("   לא זוהו · ","   Missed · ")+r.missed);
  put(box,"h3",r.missed ? tr("שינויים שהדוגמאות פספסו","Edits the examples missed") : tr("שינוי יזום לדוגמה","Sample deliberate edit"));
  for (const [i,g] of (r.missed ? r.gaps : [r.witness]).entries()) {
    put(box,"pre","difference"+i+" · "+g.kind+"\n"+g.when+"\n\n"+values(g.input)+"\n\noriginal = "+g.supports+"    edited = "+g.mutant);
  }
  if (r.references.length) {
    put(box,"h3",tr("שורות לבדיקת חריגים אפשריים","Lines to check for possible exceptions"));
    for (const line of r.references) {
      link(box,"L"+line,source(revision(k),line));
      put(box,"span","  ");
    }
  }
  if (r.numbers.length) put(box,"h3",tr("השוואות מספריות","Numeric comparisons"));
  for (const n of r.numbers) {
    put(box,"blockquote",n.source);
    put(box,"pre",n.condition);
    put(box,"p",n.status+" · "+n.reason).dir="ltr";
  }
}
const openRows = () => new Set([...document.querySelectorAll(".tx details[open]")].map(x=>x.id));
function list(expanded=new Set()) {
  const keys = new Set(data.readings.map(r=>r.key));
  const q = input.value.toLowerCase().trim();
  const hits = Object.entries(data.rules).filter(([k,r])=>{
    const show = {all:true,gaps:r.missed,cases:keys.has(k),numbers:r.numbers.length,
      review:r.numbers.some(n=>n.status==="review"),tail:r.continuation,references:r.references.length,multi:r.conclusions.length>1};
    return show[filter.value] && (!q || [k,r.section,r.title,r.quote,r.when,r.effect].join(" ").toLowerCase().includes(q));
  });
  const box=el("list");
  box.replaceChildren();
  box.hidden=!hits.length;
  el("total").textContent=num(Math.min(limit,hits.length))+tr(" מתוך "," of ")+num(hits.length);
  el("more").hidden=hits.length<=limit;
  for (const [key,r] of hits.slice(0,limit))
    entry(box,"rule-"+key,r.title+" · §"+r.section,key,r.missed ? tr("לא זוהו · ","Missed · ")+r.missed : tr("נבדק ב־Lean","Lean checked"),
      r.missed ? "scope" : "",box=>draft(box,key,r),expanded);
}
function render(expanded=openRows()) {
  const s=data.stats, box=el("metrics");
  box.replaceChildren();
  for (const [label,n] of [[tr("טיוטות מול המקור","Drafts traced to source"),s.rules],
    [tr("ביטויים שהושוו","Expressions compared"),s.expressions],
    [tr("פערים בין המתרגמים","Compiler disagreements"),0],
    [tr("חריגי תחולה חסרים","Missing applicability checks"),s.readings.scope],
    [tr("טיוטות עם פערי בדיקה","Drafts with test gaps"),s.gapRules]]) {
    const row=put(box,"div");
    put(row,"span",label);
    put(row,"strong",num(n));
  }
  const labels={scope:tr("תחולת החוק","Missing exclusion"),payment:tr("פרשנות של תשלום","Payment interpretation"),
    boundary:tr("גבול שהושאר פתוח","Deliberate boundary"),citation:tr("הפניה שגויה","Citation error"),
    hypothetical:tr("מקרה היפותטי","Hypothetical")};
  const cases=el("cases");
  cases.replaceChildren();
  for (const r of data.readings)
    entry(cases,"case-"+r.key,tr(r.titleHe,r.title),r.key,labels[r.kind],r.kind,box=>compare(box,r),expanded);
  el("summary").textContent=tr(
    "כל "+num(s.examples)+" הדוגמאות עברו. מתוך "+num(s.mutations)+" שינויים יזומים, "+s.equivalent+" היו שקולים. "+s.missed+" שינויים שהשפיעו על התוצאה לא זוהו. "+s.regressionInputs+" דוגמאות נוספות בקובץ הראיות מזהות את כולם.",
    "All "+num(s.examples)+" examples passed. Of "+num(s.mutations)+" deliberate edits, "+s.equivalent+" were equivalent. The examples missed "+s.missed+" edits that change outcomes. The "+s.regressionInputs+" supplemental examples in the archive catch them all.");
  el("numbers").textContent=tr(
    "זיהינו ביטויים מספריים להשוואה ב־"+s.numericRules+" ציטוטים. "+s.numbers.aligned+" התאמות מילוליות, "+s.numbers.indirect+" השוואות עקיפות ו־"+s.numbers.review+" סימונים לעיון.",
    "The numeric screen recognized comparable phrases in "+s.numericRules+" quotations. It found "+s.numbers.aligned+" literal matches, "+s.numbers.indirect+" indirect comparisons and "+s.numbers.review+" fragments for review.");
  list(expanded);
}
try {
  const response=await fetch("translation-data.json"+new URL(import.meta.url).search);
  if (!response.ok) throw Error();
  data=await response.json();
  base="https://github.com/matanpaul/lean-israel-law/blob/"+data.revision+"/contributions/";
  const params=new URL(location.href).searchParams;
  const key=params.get("rule"), review=params.get("case");
  let target;
  if (Object.hasOwn(data.rules,key)) {
    filter.value="all"; input.value=key; target="rule-"+key;
  } else if (data.readings.some(r=>r.key===review)) target="case-"+review;
  render(new Set([target]));
  if (target) document.getElementById(target).scrollIntoView({block:"start"});
  filter.onchange=input.oninput=()=>{limit=25;list();};
  el("more").onclick=()=>{limit+=50;list(openRows());};
  document.addEventListener("langchange",()=>render());
} catch {
  el("metrics").textContent=tr("טעינת הדוח נכשלה. אפשר להוריד את הראיות.","Report unavailable. Download the evidence to inspect it.");
}
