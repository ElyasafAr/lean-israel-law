'use strict';
const $=id=>document.getElementById(id);
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const url=new URL(location.href),query=url.searchParams,section=query.get('section')||'R2962156L47',cites=query.has('section')?(query.get('cites')||''):'ע"א 2643/97';
const endpoint='/opinions/overlay?'+new URLSearchParams({section,cites});
const drafts=new Map();
let he=query.get('lang')!=='en',page,index=0,busy=false,poll;
const t=(en,iw)=>he?iw:en;
const label=i=>`${page.items[i].title?esc(page.items[i].title[he?1:0])+' · ':''}<bdi>${esc(page.items[i].case)}</bdi>`;
const phrase=s=>`<bdi dir="auto">${esc(s)}</bdi>`;
const current=i=>page.items[i].current;
const effect=p=>p.repeat!==undefined?t('Repeated test','בדיקה חוזרת'):({
  require:t('Additional requirement','תנאי נוסף'),exclude:t('Exception','סייג'),
  separate:t('Independent inquiry','בירור נפרד'),scope:t('Scope question','שאלת תחולה'),
  keep:t('No change proposed','ללא שינוי מוצע'),unclear:t('Needs interpretation','חסרה פרשנות')
})[p.effect];
function reading(p){
 if(p.repeat!==undefined)return t('Already tested at','כבר נבדק בתיק')+' '+label(p.repeat)+'. '+phrase(p.condition);
 const reason={
  require:t('Keep support for this ground only if','התמיכה בעילה נשמרת רק אם'),
  exclude:t('This ground cannot be established when','אין לבסס את העילה כאשר'),
  separate:t('Examine separately, without changing the original ground','יש לבחון בנפרד, בלי לשנות את העילה המקורית'),
  keep:t('The selected passage does not add a new test to this model. Check if the court drew a distinction that was missed.','לפי ההצעה, הקטע שנבחר אינו מוסיף מבחן חדש למודל. בדקו אם הוחמצה הבחנה של בית המשפט.'),
  scope:t('Leave the prior result in place. Check whether the judgment concerns a different factual or legal setting.','התוצאה הקודמת נשמרת. בדקו אם מדובר במצב עובדתי או משפטי אחר.'),
  unclear:t('Insufficient evidence for a change. The previous result carries forward pending review.','אין די ראיות לשינוי. עד לבירור נשמרת התוצאה הקודמת.')
 };
 return reason[p.effect]+(p.condition?' · '+phrase(p.condition):'')+(p.result?' → '+phrase(p.result):'');
}
function result([ground,branches]){
 const word=v=>v===null?t('Open','פתוח'):v?t('Supported','יש בסיס'):t('Unsupported','אין בסיס');
 return word(ground)+branches.map((v,n)=>`<br><small>${t('Inquiry','בירור')} ${n+1} · ${v===null?t('Open','פתוח'):v?t('Consider','לבחינה'):t('Absent','לא מתקיים')}</small>`).join('');
}
function examples(r,lookup=current){
 const seq=page.items.slice(0,index+1).map((x,i)=>({...lookup(i),i})).filter(p=>['require','exclude','separate'].includes(p.effect));
 let branch=0;
 const history=seq.map(p=>`<li>${label(p.i)} · ${p.effect==='separate'?effect(p)+' '+(++branch):effect(p)} · ${phrase(p.condition)} ${p.result?' → '+phrase(p.result):''}</li>`).join('');
 const assumption=page.gantz?t('The starting scenario assumes ordinary competing paid transactions. The first buyer could record a cautionary note and failed. The second checked, took possession and recorded a note, with no completed registration. Assume causation without buyer fault and bad faith in seeking enforcement. In the second example only possession is missing.','בתרחיש הפתיחה שתי עסקאות נוגדות בתמורה. הראשון יכול היה לרשום הערה ולא עשה זאת. השני בדק, תפס חזקה ורשם הערה אך לא השלים רישום. מניחים קשר סיבתי ללא אשם של השני וחוסר תום לב בדרישת האכיפה. בדוגמה השנייה חסרה רק תפיסת חזקה.'):
 cites?t('The earlier judicial ground is assumed present or absent independently of the statute.','מניחים שהעילה מהפסיקה קיימת או חסרה בנפרד מהחוק.'):t('The first two inputs are a supporting and a non-supporting example from the statutory draft.','שתי נקודות המוצא הן דוגמאות מטיוטת החוק עם ובלי תמיכה בתוצאה.');
 return `<div class="stack tight"><h3>${t('Same facts before and after this decision','אותן עובדות לפני פסק הדין ואחריו')}</h3>
 <p>${t('Hypotheticals. Start with all requirements met, no exceptions, and independent inquiries unresolved. Each row varies one finding.','דוגמאות היפותטיות. תחילה כל הדרישות מתקיימות, אין סייגים והבירורים הנפרדים פתוחים. בכל שורה משנים נתון אחד.')}</p>
 <details class="box"><summary>${t('Assumptions and accumulated tests','הנחות ומבחנים מצטברים')} · ${seq.length}</summary>
 <p>${assumption}</p><ol>${history}</ol>${page.witnesses.length?`<div class="entry" dir="ltr">${esc(JSON.stringify(page.witnesses,null,2))}</div>`:''}</details>
 <table class="effects seriesTable"><thead><tr><th>${t('Scenario','תרחיש')}</th><th>${t('Before','לפני')}</th><th>${t('After','אחרי')}</th></tr></thead>
 <tbody>${r.examples.map(x=>{
   const what=x.axis===null?(x.positive?t('Starting assumptions','הנחות הפתיחה'):page.gantz?t('No possession','ללא תפיסת חזקה'):t('Initial ground absent','עילת המוצא חסרה')):
     `${label(x.axis)} · ${phrase(lookup(x.axis).condition)}<br><b>${x.value===null?t('Unknown','לא ידוע'):x.value?t('Yes','מתקיים'):t('No','לא מתקיים')}</b>`;
   const a=result(x.before),b=result(x.after);
   return `<tr><th scope="row">${what}<br><small>${t('Statute','חוק')} · ${x.statute?t('Supported','יש בסיס'):t('Unsupported','אין בסיס')}</small></th><td>${a}</td><td class="${a!==b?'delta':''}">${b}</td></tr>`;
 }).join('')}</tbody></table>
 <small>${t('The statutory output stays fixed in each comparison. Lean checks the computation. The legal reading still requires review.','תוצאת החוק קבועה בכל השוואה. Lean בודק את החישוב. הפרשנות המשפטית עדיין דורשת בדיקה.')}</small></div>`;
}
function form(r){
 const note=drafts.get(r.id)??(page.pending?.id===r.id?page.pending.note:r.review?.note||'');
 return `<form class="stack rule" id="feedback"><h3>${t('Does this capture the court’s reasoning?','האם ההצעה משקפת את הנמקת בית המשפט?')}</h3>
 ${r.review?`<div class="note">${r.review.stale?t('Earlier steps changed. Review the examples again.','שלבים קודמים השתנו. יש לבדוק שוב את הדוגמאות.'):({agree:t('Confirmed','אושר'),defer:t('Left open','נותר פתוח'),revise:t('Proposed correction · confirm the examples','תיקון מוצע · יש לאשר את הדוגמאות')})[r.review.answer]}</div>`:''}
 ${page.sectionAI?`<label>${t('Your interpretation in Hebrew','חוות הדעת שלך בעברית')}
 <textarea name="note" dir="rtl" maxlength="3000" rows="4" placeholder="לדעתי העילה לא תחול אם…">${esc(note)}</textarea></label>
 <small>${t('Paste one change. AI will propose an interpretation and Lean will check the examples. Omit personal and confidential details. Sharing requires a separate step.','הדביקו שינוי אחד. הבינה המלאכותית תציע פרשנות ו־Lean יבדוק את הדוגמאות. אין לכלול מידע אישי או חסוי. השיתוף דורש אישור נפרד.')}</small>
 <details id="manual"><summary>${t('Or set the condition manually','או הגדירו את התנאי ידנית')}</summary>${hostedFields(r)}</details>`:page.hosted?hostedFields(r):`<label>${t('Propose a replacement in Hebrew · one legal change','הציעו תיקון בעברית · שינוי משפטי אחד')}
 <textarea dir="auto" maxlength="3000" name="note" rows="3" placeholder="לדעתי העילה לא תחול אם …">${esc(note)}</textarea></label>
 <small>${t('Private to this local account. Omit confidential facts. Corrections rerun the later examples and reopen their reviews. No change is published.','פרטי לחשבון המקומי. אין לציין מידע חסוי. תיקון מחשב מחדש את הדוגמאות המאוחרות ופותח את הבדיקות שלהן מחדש. דבר אינו מתפרסם.')}</small>`}
 <div class="row"><button value="revise" class="primary">${t('Regenerate examples','חישוב הדוגמאות מחדש')}</button>
 <button value="agree">${t('Confirm examples','אישור הדוגמאות')}</button><button value="defer">${t('Leave open','להשאיר פתוח')}</button>
 ${r.review||r.corrected?`<button value="withdraw" class="subtle">${t('Withdraw and restore','ביטול וחזרה למקור')}</button>`:''}</div></form>`;
}
function render(){
 const lang=he?'he':'en',r=page.items[index],ctx=page.context;
 document.documentElement.dir=he?'rtl':'ltr';
 document.documentElement.lang=lang;
 draftLock.language();
 document.title=t('Review court proposals','בדיקת הצעות פסיקה')+' · Lean Israel Law';
 query.set('lang',lang);query.set('case',r.case.split(' ').pop());query.set('decision',r.id);
 history.replaceState(autosave.slot?{editSlot:autosave.slot}:null,'',url);
 $('actions').innerHTML=`${page.sectionAI?`<a href="/legal?track=opinion&amp;lang=${lang}">${t('Check any section','בדיקת סעיף אחר')}</a>`:''}<a href="/legal?${esc(new URLSearchParams({track:'link',lang,section,discover:1,cites}))}">${page.hosted?t('Add another ruling','להוספת פסק דין אחר'):t('Discovery','לאיתור פסיקה')}</a><button id="lang">${t('עברית','English')}</button>`;
 $('intro').innerHTML=`<div class="label">${phrase(ctx.law)} · §${esc(ctx.section)} · ${council.summary()}</div>
 <h1>${page.hosted?t('Ten judgments after Gantz','עשרה פסקי דין אחרי גנז'):t('Review the rolling overlay','בדיקת הפסיקה המצטברת')} ${cites?'· '+phrase(cites):''}</h1>
 <div class="row"><b>${t('Ground under review','העילה הנבדקת')}</b> ${phrase(ctx.target)} <a href="${esc(page.sourceUrl)}" target="_blank" rel="noreferrer">${t('Statute','לחוק')} ↗</a></div>${council.heading()}`;
 const status={
   checking:t('Reading the correction and verifying examples in Lean…','התיקון נבדק והדוגמאות מאומתות ב־Lean…'),
   clarify:t('The correction needs clarification. Give one explicit condition in Hebrew. The last checked version is still shown.','התיקון דורש הבהרה. נסחו תנאי מפורש אחד בעברית. מוצגת הגרסה האחרונה שנבדקה.'),
   failed:t('Verification failed. The last checked version is still shown.','האימות נכשל. מוצגת הגרסה האחרונה שנבדקה.')
 };
 $('notice').textContent=status[page.status]||'';
 const link=/^ע"א (\d+)\/(\d+)$/.exec(r.case),ev=r.plan.evidence;
 const mark=x=>council.active()?'':x.review?.stale?' ↻':x.review?.answer==='agree'?' ✓':x.corrected?' ✎':'';
 const options=page.items.map((x,i)=>`<option value="${i}" ${index===i?'selected':''}>${i+1}. ${esc(x.case)} · ${council.name(i)}${mark(x)}</option>`);
 $('content').innerHTML=`<div class="seriesLayout"><aside class="stack tight">
 <b>${t('Judgments','פסקי דין')} · ${options.length}</b>
 <select id="choose" aria-label="${t('Judgment','פסק דין')}">${options.join('')}</select>
 <div class="seriesList">${page.items.map((x,i)=>`<button data-go="${i}" ${i===index?'aria-current="step"':''}><span class="num">${i+1}</span><span>${label(i)}${mark(x)}<br><small>${esc(x.date?.slice(0,4)||'?')} · ${council.name(i)}</small></span></button>`).join('')}</div>
 <small>Lean · ${council.checks()} ${t('checked outputs','תוצאות מאומתות')} · <bdi>${esc(council.program().slice(0,9))}</bdi></small></aside>
 <article class="sheet pad stack">
 ${!council.active()&&page.replay?`<div class="note" id="replayed">${t('Last recalculation from','חישוב אחרון החל מתיק')} ${label(page.replay.start)} · ${page.replay.count} ${t('later decisions rechecked','פסקי דין מאוחרים נבדקו מחדש')}</div>`:''}
 <div class="spread"><div><h2>${label(index)}</h2><small>${phrase(r.court)} · ${esc(r.date||'?')}</small></div>
 ${link?`<a href="https://psikan.com/rulings/עא-${link[1]}-${link[2]}" target="_blank" rel="noreferrer">${t('Find judgment','לעיון בפסק הדין')} ↗</a>`:''}</div>
 ${r.reading?`<div class="stack tight"><b>${phrase(r.pin[he?1:0])}</b><p>${phrase(r.reading[he?1:0])}</p><div class="note warn">${phrase(r.focus[he?1:0])}</div></div>`:`<div class="stack tight"><div class="label">${t('Selected source passage','קטע שנבחר מהמקור')} ${ev?'· '+t('offset','מיקום')+' '+ev.offset:''}</div>
 ${ev?`<blockquote lang="he" dir="rtl">${esc(ev.text)}</blockquote>`:'—'}
 <small>${t('Check attribution, the final order and any separate opinions. AI selects an extract which can include earlier arguments.','בדקו את זהות הדובר, ההכרעה והדעות הנוספות. הקטע שנבחר אוטומטית עשוי לכלול טענות או ציטוטים.')}</small></div>`}
 ${council.active()?council.body():`<div class="note stack tight"><b>${r.corrected?t('Your proposal','ההצעה שלך'):page.hosted?t('Proposed reading','הפרשנות המוצעת'):t('AI proposal','הצעת הבינה המלאכותית')} · ${effect(r.current)}</b>
 <div>${reading(r.current)}</div>
 ${r.corrected?`<details><summary>${t('Original proposal','ההצעה המקורית')}</summary>${reading(r.plan)}</details>`:''}</div>
 ${page.hosted?form(r)+council.offer(r):""}
 ${examples(r)}
 ${page.items.slice(0,index+1).some(x=>x.corrected)?`<div class="note"><b>${t('Replayed with your corrections','חושב מחדש עם התיקונים שלך')}</b>
 <div class="row">${page.items.slice(0,index+1).map((x,n)=>x.corrected?`<button data-go="${n}">${label(n)} · ${effect(x.current)}</button>`:'').join('')}</div></div>`:''}
 ${page.hosted?"":form(r)+council.offer(r)}`}
 <div class="row rule">${index?`<button data-go="${index-1}">${t('Previous','הקודם')}</button>`:''}
 ${index+1<options.length?`<button data-go="${index+1}">${t('Next judgment','לפסק הדין הבא')}</button>`:''}</div></article></div>`;
 if($('feedback'))$('feedback').inert=page.status==='checking';
 if($('manual')&&manualEdits.has(r.id))$('manual').open=true;
 if($('offer')&&(drafts.has(r.id)||proposed.has(r.id)))$('offer').hidden=true;
}
const manualEdits=new Set();
function courtState(){
 return {editor:'overlay',decision:page.items[index].id,label:page.items[index].case,section,cites,notes:[...drafts],proposals:[...proposed],manual:[...manualEdits]};
}
function restoreCourt(saved){
 if(saved.section!==section||saved.cites!==cites)return;
 for(const [id,note] of saved.notes)if(typeof note==='string')drafts.set(id,note);
 for(const [id,change] of saved.proposals)proposed.set(id,change);
 for(const id of saved.manual)manualEdits.add(id);
}
async function request(data){
 if(busy)return;
 busy=true;clearTimeout(poll);$('error').hidden=true;$('content').inert=true;
 try{
  if(data&&page.hosted){
    const session=await draftLock.request('/session',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if(!session.ok)throw Error(session.status);
  }
  const response=await draftLock.request(endpoint,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});
  if(!response.ok)throw Error(response.status);
  page=await response.json();
  await council.load();
  index=page.items.findIndex(x=>x.id===query.get('decision'));
  if(index<0)index=Math.max(0,page.items.findIndex(x=>x.case.split(' ').pop()===query.get('case')));
  if(data){
   drafts.delete(data.id);proposed.delete(data.id);manualEdits.delete(data.id);
   if(drafts.size||proposed.size)autosave.save();else autosave.clear();
  }
  render();
  if(page.status==='checking')poll=setTimeout(()=>request(),page.sectionAI?4000:1500);
 }catch(e){
  $('error').hidden=false;
  $('error').textContent=t('Unable to verify this version. Reload or recheck discovery.','לא ניתן לאמת גרסה זו. יש לרענן או לבדוק שוב את מקורות הפסיקה.')+' ('+e.message+')';
 }finally{
  $('content').inert=false;busy=false;
  if(data)window.scrollTo(0,0);
 }
}
function go(n){index=n;render();if(autosave.editing)autosave.save();window.scrollTo(0,0)}
document.addEventListener('change',e=>{if(e.target.id==='choose')go(Number(e.target.value))});
document.addEventListener('click',e=>{
 const button=e.target.closest('button');
 if(!button||busy)return;
 if(button.id==='lang'){he=!he;render()}
 if(button.dataset.go!==undefined)go(Number(button.dataset.go));
});
document.addEventListener('input',e=>{
 if(e.target.name==='note'){drafts.set(page.items[index].id,e.target.value);e.target.setCustomValidity('')}
});
document.addEventListener('submit',e=>{
 if(e.target.id!=='feedback')return;
 e.preventDefault();
 const answer=e.submitter.value,field=e.target.elements.note;
 if(page.hosted){
   const automatic=page.sectionAI&&!$('manual').open;
   const note=automatic?field.value.trim():'';
   const change=hostedChange(e.target);
   if(answer==='revise'&&automatic&&!/[א-ת]/.test(note)){
     field.setCustomValidity(t('Enter your opinion in Hebrew','נא להזין חוות דעת בעברית'));field.reportValidity();return;
   }
   if(answer==='withdraw'&&!confirm(t('Withdraw your response?','למשוך את התגובה?')))return;
   if(answer==='revise'&&!automatic&&((change.effect!=='keep'&&!change.condition.trim())||(change.effect==='separate'&&!change.result.trim()))){
     $('error').hidden=false;$('error').textContent=t('Complete the proposed condition.','נא להשלים את התנאי המוצע.');window.scrollTo(0,0);return;
   }
   if(answer==='agree'&&(proposed.has(page.items[index].id)||drafts.has(page.items[index].id)||page.pending?.id===page.items[index].id)){
     $('error').hidden=false;$('error').textContent=t('Check the edited examples before confirming.','יש לחשב מחדש את הדוגמאות לאחר עריכה.');window.scrollTo(0,0);return;
   }
   request({id:page.items[index].id,digest:page.digest,answer,note,version:page.version,...(answer==='revise'&&!automatic?{change}:{})});return;
 }
 if(answer==='agree'&&drafts.has(page.items[index].id)&&field.value.trim()){
   $('error').hidden=false;$('error').textContent=t('Regenerate before confirming an edited interpretation.','לאחר עריכת התיקון יש לחשב מחדש לפני האישור.');window.scrollTo(0,0);return
 }
 field.setCustomValidity('');
 if(answer==='revise'&&!field.value.trim()){field.setCustomValidity(t('Enter a correction','נא להזין תיקון'));field.reportValidity();return}
 if(answer==='withdraw'&&!confirm(t('Remove this response and its correction?','להסיר את התגובה ואת התיקון?')))return;
 request({id:page.items[index].id,digest:page.digest,answer,note:answer==='withdraw'?'':field.value,version:page.version});
});
draftLock.request('/mode').then(response=>response.json()).then(async mode=>{
 if(!draftLock.start(mode,he))return;
 await autosave.start(mode,'overlay',courtState,restoreCourt);
 await request();
 autosave.position();
}).catch(()=>{
 $('error').hidden=false;
 $('error').textContent=t('Reload to check draft access.','רעננו את הדף כדי לבדוק גישה לטיוטות.');
});

const proposed=new Map();
function hostedChange(f){
 const x=f.elements;
 return {effect:x.operation.value,condition:x.condition.value.trim(),result:x.consequence.value.trim()};
}
function hostedFields(r){
 const p=proposed.get(r.id)||(page.pending?.id===r.id&&page.pending.change)||r.current;
 const options={exclude:t('The ground fails if…','העילה לא תחול אם…'),require:t('The ground requires…','העילה תחול רק אם…'),
   separate:t('Examine a separate ground','יש לבחון עילה נפרדת'),keep:t('Leave the prior rule unchanged','להשאיר את הכלל הקודם ללא שינוי')};
 return `<div class="stack tight">
 <label>${t('How would you change it?','מה הייתם משנים?')}<select name="operation">${Object.entries(options).map(([k,v])=>`<option value="${k}" ${k===p.effect?'selected':''}>${v}</option>`).join('')}</select></label>
 <label id="trigger" ${p.effect==='keep'?'hidden':''}>${t('Complete the condition','השלימו את התנאי')}<textarea rows="2" dir="auto" maxlength="600" name="condition" placeholder="הרוכש השני ידע על העסקה הראשונה">${esc(p.condition)}</textarea></label>
 <label id="otherGround" ${p.effect!=='separate'?'hidden':''}>${t('Separate consequence','תוצאה נפרדת')}<input type="text" dir="auto" name="consequence" maxlength="600" value="${esc(p.result||'')}"></label>
 <small>${t('Check the examples below. Your edits stay private until you separately submit for review. Omit personal and confidential facts.','בדקו את הדוגמאות למטה. העריכה פרטית עד להגשה נפרדת לבדיקה. אין לכלול מידע אישי או חסוי.')}</small></div>`;
}
document.addEventListener('input',e=>{
 if(!page?.hosted||e.target.form?.id!=='feedback')return;
 if($('offer'))$('offer').hidden=true;
 if(e.target.name==='note'){manualEdits.delete(page.items[index].id);if($('manual'))$('manual').open=false;return}
 manualEdits.add(page.items[index].id);
 const p=hostedChange(e.target.form);
 proposed.set(page.items[index].id,{...p,condition:e.target.form.elements.condition.value,result:e.target.form.elements.consequence.value});
 $('trigger').hidden=p.effect==='keep';$('otherGround').hidden=p.effect!=='separate';
});
