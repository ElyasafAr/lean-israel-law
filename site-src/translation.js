const el = id => document.getElementById("tx-" + id);
const tr = (he,en) => document.documentElement.lang === "he" ? he : en;
const num = n => n.toLocaleString("en-US");
const bool = b => b ? tr("נתמך","Supported") : tr("אין תמיכה","No support");
const values = obj => Object.entries(obj).map(([k,v]) => k+" = "+v).join("\n");
let data, base, limit = 25, selected = "all";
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
  const summary = put(node,"summary",undefined,"tx-row");
  put(summary,"span",title).dir = "auto";
  put(summary,"small",key,"tx-id").dir = "ltr";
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
  put(box,"span"," · ");
  link(box,tr("לכלל הנוכחי","Current rule"),"?rule="+key);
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
    put(cell,"p",tr("לפני · ","Before · ")+bool(result.before));
    put(cell,"p",(r.applied ? tr("אחרי · ","After · ") : tr("הצעה · ","Proposal · "))+bool(result.after));
  }
  if (r.atom) put(box,"pre",r.atom);
  put(box,"h3",tr("תנאי מקורי","Original condition"));
  put(box,"pre",r.priorWhen);
  put(box,"h3",r.applied ? tr("התנאי המתוקן","Revised condition") : tr("תנאי מוצע לבדיקה","Proposed condition"));
  put(box,"pre",r.refined);
  if (key==="R3099043L44" || key.startsWith("R3081331L")) {
    const related = key==="R3099043L44" ? "R3099043L1397" : "R3081331L346";
    link(box,tr("טיוטת חריג קשורה · ","Related exclusion · ")+related,"?rule="+related);
  }
  put(box,"h3",tr("הוכחות ומקורות","Proofs and sources"));
  put(box,"pre","Readings.lean\nCheck."+key+"\nwitness · control1 · direction"+(r.applied ? " · applied" : ""));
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
  if (r.correction==="predicate") link(box,tr("לפני ואחרי","Before and after"),"?case="+k);
  if (r.correction==="notes") {
    put(box,"h3",tr("הערה קודמת","Previous note"));
    put(box,"p",r.priorLimits).dir="auto";
  }
  const titles={scope:tr("תחולה והפניות","Scope and references"),logic:tr("מבנה ותוצאה","Logic and effect"),
                values:tr("כמויות ומועדים","Quantities and dates")};
  const status={review:tr("לבדיקה","Review"),covered:tr("נבדק","Checked"),limited:tr("סייג","Limitation"),info:tr("הקשר","Context")};
  for (const [group,notes] of Object.entries(r.semantic)) {
    put(box,"h3",titles[group]);
    for (const note of notes) {
      put(box,"b",status[note.status]);
      for (const n of note.lines) {
        put(box,"span"," · ");
        link(box,"L"+n,source(revision(k),n));
      }
      const p=put(box,"p",note.note);
      p.lang="en";
      p.dir="ltr";
      for (const other of note.siblings||[]) {
        link(box,other,"?rule="+other);
        put(box,"span","  ");
      }
    }
  }
  put(box,"h3",tr("שינוי עובדה אחת","Change one fact"));
  put(box,"p",tr("שאר הערכים נשארים קבועים. הקלטים מלאכותיים.","All other values stay fixed. Inputs are synthetic."));
  for (const [i,[fact,tests]] of Object.entries(r.changes).entries()) {
    const details=put(box,"details",undefined,"tx-fact");
    const direction = !tests.length ? tr("ללא השפעה","Invariant") :
      tests.length>1 ? tr("תלוי בהקשר","Both directions") :
      tests[0].before ? tr("מסיר תמיכה","Removes support") : tr("מוסיף תמיכה","Adds support");
    put(details,"summary",fact+" · "+direction).dir="ltr";
    if (!tests.length) put(details,"pre","invariant"+i);
    for (const [j,c] of tests.entries()) {
      put(details,"pre","change"+i+"_"+j+"\n"+values(c.input)+"\n\n"+fact+"   "+c.input[fact]+" → "+c.replacement+
          "\nsupports   "+c.before+" → "+(!c.before));
    }
  }
  if (r.adopted) {
    put(box,"h3",tr("דוגמאות שנוספו מהדוח הקודם","Tests adopted from the previous report"));
    for (const example of r.adopted) put(box,"pre",values(example.input)+"\nsupports = "+example.supports);
  }
  put(box,"h3",tr("בדיקות התרגום","Translation checks"));
  put(box,"pre",r.file+" · Draft."+k+"\nreference_when · reference_requires · necessary · probe0 · probe1\nrequires   "+r.requires);
  put(box,"p",tr("דוגמאות · ","Examples · ")+r.examples+tr("   שינויים שנבדקו · ","   Edits · ")+r.mutations+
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
const openRows = () => new Set([...document.querySelectorAll(".tx details[id][open]")].map(x=>x.id));
function list(expanded=new Set()) {
  const keys = new Set(data.readings.map(r=>r.key));
  const q = input.value.toLowerCase().trim();
  const hits = Object.entries(data.rules).filter(([k,r])=>{
    const show = {all:true,fixed:r.correction==="predicate",notes:r.correction==="notes",
      adopted:r.adopted,open:r.review,inert:Object.values(r.changes).some(c=>!c.length),cases:keys.has(k),numbers:r.numbers.length,
      review:r.numbers.some(n=>n.status==="review"),tail:r.continuation,references:r.references.length,multi:r.conclusions.length>1};
    return show[filter.value] && (!q || [k,r.section,r.title,r.quote,r.when,r.effect,r.limits].join(" ").toLowerCase().includes(q));
  });
  const box=el("list");
  box.replaceChildren();
  box.hidden=!hits.length;
  el("total").textContent=num(Math.min(limit,hits.length))+tr(" מתוך "," of ")+num(hits.length);
  el("more").hidden=hits.length<=limit;
  for (const [key,r] of hits.slice(0,limit))
    entry(box,"rule-"+key,r.title+" · §"+r.section,key,r.review ? tr("לבדיקה","Review") : tr("נבדק ב־Lean","Lean checked"),
      r.review ? "scope" : "",box=>draft(box,key,r),expanded);
}
function render(expanded=openRows()) {
  const s=data.stats, box=el("metrics");
  box.replaceChildren();
  for (const [label,n] of [[tr("טיוטות מול המקור","Drafts traced to source"),s.rules],
    [tr("תנאים שתוקנו","Conditions revised"),s.applied],
    [tr("השוואות בשינוי עובדה אחת","One-fact comparisons"),s.contrasts],
    [tr("שינויים שלא זוהו","Missed test edits"),s.missed],
    [tr("כללים לבירור נוסף","Rules flagged for review"),s.semantic.open]]) {
    const row=put(box,"div");
    if (label===tr("כללים לבירור נוסף","Rules flagged for review")) link(row,label,"?filter=open#tx-explore");
    else put(row,"span",label);
    put(row,"strong",num(n));
  }
  const labels={scope:tr("תוקן · תחולת החוק","Applied · Exclusion"),payment:tr("פרשנות של תשלום","Payment interpretation"),
    boundary:tr("גבול שהושאר פתוח","Deliberate boundary"),citation:tr("תוקן · מועד","Applied · Deadline"),
    hypothetical:tr("תוקן · פטור מותנה","Applied · Conditional exemption")};
  const cases=el("cases");
  cases.replaceChildren();
  for (const r of data.readings.filter(x=>selected==="all" || x.applied===(selected==="fixed")))
    entry(cases,"case-"+r.key,tr(r.titleHe,r.title),r.key,labels[r.kind],r.kind,box=>compare(box,r),expanded);
  const extra=s.examples-s.priorExamples-s.regressionInputs;
  el("summary").textContent=tr(
    "כל "+num(s.examples)+" הדוגמאות עברו, כולל "+s.regressionInputs+" מהדוח הקודם ו־"+extra+" לבדיקת התיקונים. מתוך "+num(s.mutations)+" שינויים יזומים, "+s.equivalent+" היו שקולים. כל שינוי שהשפיע על התוצאה זוהה.",
    "All "+num(s.examples)+" examples passed, including "+s.regressionInputs+" from the previous audit and "+extra+" for the revisions. Of "+num(s.mutations)+" deliberate edits, "+s.equivalent+" were equivalent. The examples caught all "+num(s.detected)+" outcome-changing edits.");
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
  const requested=params.get("filter");
  if ([...filter.options].some(opt=>opt.value===requested)) filter.value=requested;
  if (Object.hasOwn(data.rules,key)) {
    filter.value="all"; input.value=key; target="rule-"+key;
  } else if (data.readings.some(r=>r.key===review)) target="case-"+review;
  render(new Set([target]));
  if (target) document.getElementById(target).scrollIntoView({block:"start"});
  else if (location.hash==="#tx-explore") el("explore").scrollIntoView({block:"start"});
  el("tabs").onclick=event=>{
    const button=event.target.closest("button");
    if (!button) return;
    selected=button.dataset.kind;
    for (const option of el("tabs").children) option.setAttribute("aria-pressed",String(option===button));
    render();
  };
  filter.onchange=input.oninput=()=>{limit=25;list();};
  el("more").onclick=()=>{limit+=50;list(openRows());};
  document.addEventListener("langchange",()=>render());
} catch {
  el("metrics").textContent=tr("טעינת הדוח נכשלה. אפשר להוריד את הראיות.","Report unavailable. Download the evidence to inspect it.");
}
