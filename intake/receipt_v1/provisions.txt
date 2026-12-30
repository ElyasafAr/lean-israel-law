'use strict';

const relationNames=()=>({
 keep:t('No change to the existing rule','אין שינוי בכלל הקיים'),
 require:t('Additional condition','תנאי נוסף'),
 exclude:t('Exception','חריג'),
 separate:t('Separate outcome','תוצאה נפרדת'),
 omit:t('Unrelated · remove this suggestion','לא קשור · הסרת ההצעה')
});
const relationQuestion=effect=>({
 require:t('What else must be true?','איזה תנאי נוסף חייב להתקיים?'),
 exclude:t('When does the exception apply?','באילו נסיבות חל החריג?'),
 separate:t('When does the separate outcome apply?','באילו נסיבות חלה התוצאה הנפרדת?')
})[effect]||'';

function baselineText(s){
 // Highlight an operative phrase only when it occurs in the pinned text.
 const quote=s.encoded||s.quote||'';
 const lines=quote.split(/\n:+ */);
 const phrase=lines.find(x=>/(?:^| )(?:רשאי(?:ם|ות|ת)?|חייב(?:ים|ות|ת)?|זכאי(?:ם|ות|ת)?|אסור|מותר) /.test(x));
 const text=phrase||lines[0];
 return esc(text.slice(0,230))+(text.length>230?'…':'');
}
function dutyEvidence(s){
 if(!s?.duty)return '';
 return `<details class="box"><summary>${t('Evidence from the judgment','הבסיס לחובה בפסק הדין')}</summary>
 ${s.duty.evidence.map(e=>`<div class="stack tight"><b>${t('Sentence in excerpt','משפט בקטע')} ${e.sentence}</b><p class="entry" dir="rtl">${esc(e.text)}</p></div>`).join('')}</details>`;
}
function provisionRow(s,d,first,editable){
 const role=({
   context:t('Background','רקע'),
   direct:t('Possible change to the rule','שינוי אפשרי בכלל'),
   separate:t('Separate outcome','תוצאה נפרדת'),
   possible:t('Check the connection','הקשר טעון בדיקה')
 })[s.role];
 const origin=s.origin==='passage'?t('judgment excerpt','הקטע מפסק הדין'):t('your opinion','חוות הדעת שלך');
 const condition=relationQuestion(d.effect),separate=d.effect==='separate';
 return `<section class="box stack tight" data-target="${esc(s.target)}" data-source="${esc(s.source)}" data-draft="${esc(s.draft)}">
 <small>${esc(s.title)}</small>
 <div class="spread"><h3>${provision(s)}<bdi dir="rtl">${esc(s.clause||'')}</bdi> · ${esc((s.heading||'').replace(/^\S+\.\s*/,''))}</h3>
 ${role?`<span class="badge">${t('AI suggestion','הצעת המערכת')} · ${role}</span>`:''}</div>
 ${s.evidence?`<details><summary>${s.cited?t('Explicit citation','אזכור מפורש'):s.match?t('Matched by wording','התאמה לפי הנוסח'):t('Starting provision','הסעיף שנבחר')} · ${origin}</summary>
 <p class="entry" dir="auto">${esc(s.evidence)}</p>${s.match?`<b>${t('Matching statutory text','הנוסח התואם בחוק')}</b><p dir="rtl">${esc(s.match)}</p>`:''}</details>`:''}
 <b>${t('What the current rule tests','מה בודק הכלל הקיים?')}</b>
 <p dir="rtl">${baselineText(s)}</p>
 <details><summary>${t('Source and precise draft conclusion','לשון החוק והמסקנה המדויקת בטיוטה')}</summary><p dir="rtl">${esc(s.quote||s.encoded)}</p><p dir="ltr">${esc(s.conclusion||s.effect)}</p></details>
 ${dutyEvidence(s)}
 ${editable?`<label>${t('How does the judgment relate to this rule?','מה הקשר בין פסק הדין לכלל הזה?')}
 <select name="effect" required><option value="">${t('Choose a relationship','בחירת הקשר')}</option>
 ${Object.entries(relationNames()).filter(([k])=>!first||k!=='omit').map(([k,v])=>`<option value="${k}" ${d.effect===k?'selected':''}>${v}</option>`).join('')}</select></label>
 <label ${condition?'':'hidden'}><span>${condition}</span><textarea name="condition" dir="auto" rows="2" maxlength="600" ${condition?'required':''}>${esc(d.condition||'')}</textarea></label>
 <label ${separate?'':'hidden'}>${t('What separate outcome follows?','מהי התוצאה הנפרדת?')}<textarea name="result" dir="auto" rows="2" maxlength="600" ${separate?'required':''}>${esc(d.result||'')}</textarea></label>`:''}</section>`;
}

function scopePanel(r){
 if(r.state==='checking'||r.stale)return '';
 if(!r.scope){
   if(staff||!mode.sectionAI||r.track!=='link'||r.position!=='infer'||r.parent||r.confirmation)return '';
   return btn('rescope:'+r.id,t('Check affected provisions with the original text','איתור סעיפים לפי הטקסט המקורי'));
 }
 const plan=r.comparison?.plan||r.blockedReading;
 const sections=new Map(r.scope.items.map(s=>[s.target,s]));
 for(const s of r.relationDetails||[])sections.set(s.target,{...sections.get(s.target),...s});
 const editable=!staff;
 const rows=[...sections.values()].map((s,i)=>{
   let d=r.relations?.find(x=>x.target===s.target);
   if(!d&&r.relations)d={effect:'omit'};
   if(!d){
     const applies=plan&&!r.parent&&!r.courtTarget&&(r.blockedReading?i>0&&plan.sentence===s.sentence:i===0);
     const effect=applies&&!r.blockedReading?plan.effect:s.role==='context'?'keep':s.role==='separate'?'separate':'';
     d=effect==='separate'&&s.duty?{effect,...s.duty}:{effect,condition:applies&&plan.effect===effect?plan.conditions.join(plan.logic==='any'?' או ':' וגם '):'',result:applies?plan.result:''};
   }
   return provisionRow(s,d,!i,editable);
 }).join('');
 const warn=r.blockedReading?`<div class="note warn">${t('The proposed change could concern a different decision. It has not been applied. Choose the relationship for each provision.','ייתכן שהשינוי מתייחס להחלטה אחרת. הוא לא הוחל על הכלל שנבחר. בדקו את הקשר לכל סעיף.')} <b>${t('Proposed wording','הנוסח שזוהה')} · ${esc(plan.conditions.join(' · '))}</b></div>`:'';
 const source=r.relations||r.clarification||r.linksOnly||r.courtTarget?`<details><summary>${t('Original material','המקורות שצורפו')}</summary><p class="entry" dir="auto">${esc(r.passage)}</p><div class="entry" dir="ltr">${esc(r.reference)}</div></details>`:'';
 const intro=`<p>${t('Suggestions use the supplied text. A citation alone does not change a rule.','ההצעות מבוססות על הטקסט שצורף. אזכור סעיף כשלעצמו אינו משנה את הכלל.')}</p>
 ${r.scope.partial?`<div class="note warn">${t('Partial matches. Check for missing sections.','הזיהוי חלקי. בדקו אם חסרים סעיפים.')}</div>`:''}`;
 if(!editable)return source+`<details><summary>${t('Provision matches','התאמת סעיפים')}</summary>${intro}${rows}</details>`;
 return `<section class="rule stack tight"><h2>${t('Which provisions are affected?','על אילו סעיפים פסק הדין משפיע?')}</h2>
 ${source}${warn}
 ${r.generatedRelations?`<div class="note">${t('The AI found a separate obligation in the excerpt. Check the circumstances, duty and any time limit below. You can confirm the examples or edit the proposal.','המערכת זיהתה חובה נפרדת בקטע מפסק הדין. בדקו את הנסיבות, את החובה ואת מועד הביצוע. אפשר לאשר את הדוגמאות או לתקן את ההצעה.')}</div>`:''}
 ${!r.relations&&r.comparison?`<div class="note stack tight">${[...sections.values()].map((s,i)=>`<div><b>${provision(s)}${esc(s.clause)} · ${i===0&&plan&&!r.courtTarget&&!r.parent?relationNames()[plan.effect]||t('Interpret a condition','פרשנות לתנאי קיים'):t('Check this connection','בדקו את הקשר לסעיף')}</b>
 <p>${t('Current rule','הכלל הקיים')} · <bdi dir="rtl">${baselineText(s)}</bdi></p></div>`).join('')}</div>`:''}
 ${r.courtTarget||r.parent||r.precedents?.links.length?`<small>${t('Corrections here test a provision directly. Prior judgments remain references and are not applied in these examples.','התיקון כאן בודק כל סעיף ישירות. הפסיקה הקודמת נשמרת כמקור ואינה מוחלת בדוגמאות המתוקנות.')}</small>`:''}
 <details class="relationships" ${r.comparison?'':'open'}><summary>${t('Correct the relationship to each section','תיקון הקשר לסעיפים')}</summary>
 <form class="stack" data-relations="${r.id}">${intro}<div class="choices" data-provisions>${rows}</div>
 <details><summary>${t('Add a missing provision','הוספת סעיף חסר')}</summary><div class="row">
 <label>${t('Law or heading','חוק או כותרת')}<input type="text" maxlength="100" name="law" value="${esc(r.title)}"></label>
 <label>${t('Section number','מספר סעיף')}<input type="text" maxlength="30" name="number"></label>
 <button type="button" data-find>${t('Find','חיפוש')}</button></div><div data-hits class="stack tight" aria-live="polite"></div></details>
 <small>${t('The original opinion and excerpt stay attached. Rechecking creates a private draft and cancels any previous confirmation.','חוות הדעת והקטע המקורי נשמרים. הבדיקה מחדש יוצרת טיוטה פרטית ומבטלת אישור קודם.')}</small>
 <div class="row"><button type="submit" class="primary">${t('Check updated examples','בדיקת הדוגמאות מחדש')}</button></div>
 </form></details></section>`;
}

// Closing the editor must never make a previous set of examples sendable
// while a different, unchecked interpretation remains in the form.
document.addEventListener('input',e=>{
 const form=e.target.closest('[data-relations]');
 if(form&&['effect','condition','result'].includes(e.target.name))form.dataset.changed='true';
});
document.addEventListener('click',e=>{
 const editor=e.target.closest('.relationships>summary')?.parentElement;
 if(!editor?.open||!editor.querySelector('[data-changed]'))return;
 if(!confirm(t('Discard these unchecked edits?','למחוק את התיקונים שטרם נבדקו?'))){e.preventDefault();return}
 const form=editor.querySelector('form');
 form.reset();
 form.querySelectorAll('[data-added]').forEach(el=>el.remove());
 form.querySelectorAll('[name=effect]').forEach(el=>el.dispatchEvent(new Event('change',{bubbles:true})));
 delete form.dataset.changed;
 autosave.save();
});
document.addEventListener('change',e=>{
 if(!e.target.matches('[data-relations] [name=effect]'))return;
 const row=e.target.closest('[data-target]'),q=relationQuestion(e.target.value);
 row.querySelector('label span').textContent=q;
 for(const el of row.querySelectorAll('textarea')){
   el.required=el.name==='condition'?!!q:e.target.value==='separate';
   el.closest('label').hidden=!el.required;
 }
});
document.addEventListener('click',async e=>{
 const b=e.target.closest('[data-find],[data-add-section]');
 if(!b)return;
 const f=b.form,hits=f.querySelector('[data-hits]');
 b.disabled=true;
 try{
   if(b.hasAttribute('data-find')){
     const params=new URLSearchParams({q:f.elements.law.value,section:f.elements.number.value,offset:0});
     const result=await api('/legal/sections?'+params);
     hits.innerHTML=result.items.map(s=>`<button type="button" data-add-section="${esc(s.key)}">${esc(s.title)} · ${provisionTitle(s)}</button>`).join('')||t('No matches','אין התאמות');
   }else{
     const s=await fetchSection(b.dataset.addSection);
     let row=[...f.querySelectorAll('[data-target]')].find(el=>el.dataset.target===s.target);
     if(!row){
       f.querySelector('[data-provisions]').insertAdjacentHTML('beforeend',provisionRow(s,{},false,true));
       row=f.querySelector('[data-provisions]').lastElementChild;
       row.dataset.added='true';f.dataset.changed='true';autosave.save();
     }
     hits.textContent='';
     row.querySelector('select').focus();
   }
 }catch(err){hits.textContent=err.message}
 finally{b.disabled=false}
});

function readRelations(f){
 const changes=[];
 for(const row of f.querySelectorAll('[data-target]')){
   const effect=row.querySelector('select').value;
   if(effect==='omit')continue;
   const value=name=>row.querySelector('[name='+name+']').value.trim();
   const {target,source,draft}=row.dataset;
   changes.push({target,source,draft,effect,condition:effect==='keep'?'':value('condition'),result:effect==='separate'?value('result'):''});
 }
 if(changes.length>6)throw Error(t('Choose up to six provisions.','אפשר לבחור עד שישה סעיפים.'));
 return changes;
}

function correctedResults(r){
 const m=r.comparison;
 if(!m)return r.clarification?'':rulingResults(r);
 const answer=x=>x===null?t('Unknown','לא ידוע'):x?t('Yes','כן'):t('No','לא');
 const outcome=x=>x===null?t('Needs a finding','נדרשת הכרעה'):x?t('Supported','יש תמיכה'):t('Not established','לא הוכח');
 return `<section class="stack"><div class="spread"><h2>${r.generatedRelations?t('Proposed reading and examples','הפרשנות המוצעת והדוגמאות'):t('Examples after correction','דוגמאות לאחר התיקון')}</h2><span class="badge">${t('Checked in Lean','נבדק ב־Lean')}</span></div>
 ${m.sections.map((s,i)=>{
   const match=r.scope?.items.find(x=>x.target===s.target);
   const d=r.relations[i],keep=d.effect==='keep',separate=d.effect==='separate';
   return `<section class="box stack tight"><small>${esc(s.title)}</small><h3>${provision(s)}${esc(match?.clause||'')} · ${relationNames()[d.effect]}</h3>
   <p><b>${t('Existing encoded rule','הכלל המקודד כיום')}</b> · <bdi dir="rtl">${baselineText(s)}</bdi></p>
   ${keep?`<p>${t('Both examples keep the original outcome.','בשתי הדוגמאות המסקנה המקורית נשמרת.')}</p>`:`<b>${relationQuestion(d.effect)}</b><div dir="auto">${esc(d.condition)}</div>`}
   ${separate?`<b>${t('Separate outcome','תוצאה נפרדת')}</b><div dir="auto">${esc(d.result)}</div><p>${t('This is tested independently of the statutory outcome.','תוצאה זו נבדקת בנפרד ממסקנת הכלל הקיים.')}</p>`:''}
   ${separate?dutyEvidence(match):''}
   <table class="effects"><thead><tr><th>${t('Existing rule','כלל קיים')}</th>${keep?'':`<th>${t('Circumstances hold?','הנסיבות מתקיימות?')}</th>`}<th>${separate?t('Separate outcome','תוצאה נפרדת'):t('With ruling','עם הפסיקה')}</th></tr></thead>
   <tbody>${s.cases.map(c=>`<tr><th scope="row">${c.original?'1':'2'} · ${outcome(c.original)}</th>${keep?'':`<td>${answer(c.finding)}</td>`}<td>${outcome(c.result)}</td></tr>`).join('')}</tbody></table>
   <details><summary>${t('Draft conclusion and example inputs','מסקנת הטיוטה ונתוני הדוגמאות')}</summary><p dir="rtl">${esc(s.quote)}</p><p dir="ltr">${esc(s.effect)}</p><pre dir="ltr" class="entry">${esc(JSON.stringify(s.examples,null,2))}</pre></details></section>`;
 }).join('')}
 <small>${t('Lean checks the examples. Please verify the legal interpretation before sending.','Lean בודק את הדוגמאות. לפני השליחה יש לוודא שהפרשנות המשפטית נכונה.')}</small>
 <details><summary>${t('Generated Lean overlay','שכבת הפסיקה שנוצרה ב־Lean')}</summary><pre class="entry" dir="ltr">${esc(m.code)}</pre></details></section>`;
}
