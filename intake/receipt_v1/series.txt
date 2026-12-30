'use strict';
const $=id=>document.getElementById(id);
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const url=new URL(location.href),staff=url.searchParams.get('staff')==='1';
let he=url.searchParams.get('lang')!=='en', page,index=0,key='',busy=false;
const t=(en,iw)=>he?iw:en, local=pair=>esc(t(...pair));
const link=(href,label)=>`<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`;
const drafts=new Map();
const cases={
 ordinary:['All starting assumptions hold','כל הנחות הפתיחה מתקיימות'],
 creditor:['Attachment creditor, no competing undertaking','נושה מעקל ללא התחייבות נוגדת'],
 registered:['Second transaction registered in good faith for value','העסקה השנייה נרשמה בתום לב ובתמורה'],
 gift:['Later gift without consideration','מתנה מאוחרת ללא תמורה'],
 knowledge:['Later buyer had disqualifying knowledge','לרוכש המאוחר הייתה ידיעה השוללת הסתמכות'],
 knowledgeOpen:['Knowledge unresolved','שאלת הידיעה לא הוכרעה'],
 inadequate:['Some checks, legally insufficient','נעשו בדיקות אך הן לא הספיקו'],
 inquiryOpen:['Adequacy of inquiry unresolved','לא ברור אם הבירור הספיק'],
 causation:['Omission did not cause the conflict','המחדל לא גרם לתאונה המשפטית'],
 noPossession:['Later buyer did not take possession','הרוכש המאוחר לא תפס חזקה'],
 reliance:['Detrimental change proved','הוכח שינוי מצב לרעה'],
 noChange:['No detrimental change','לא חל שינוי מצב לרעה'],
 relianceOpen:['Detriment unresolved','שינוי מצב לרעה טרם הוכרע']
};
const outcomes={
 barSupported:['Grounds to deny enforcement','יש בסיס לשלול אכיפה'],
 notEstablished:['Grounds not established','לא הוכח בסיס לשלילת אכיפה'],
 outsideSlice:['Outside Gantz model','מחוץ למודל גנז'],
 needsFinding:['Finding needed','נדרשת קביעה'],
 unmodeled:['No estoppel test yet','טרם נבדק השתק'],
 consider:['Examine estoppel','יש לבחון השתק'],
 unsupported:['Estoppel test fails','תנאי ההשתק לא התקיימו'],
 incomplete:['Finding needed for estoppel','חסרה קביעה לעניין השתק']
};
const kinds={scope:['Check scope','בדיקת תחולה'],control:['Test existing rule','בדיקת הכלל הקיים'],
 condition:['Proposed condition','תנאי מוצע'],branch:['Separate ground','עילה נפרדת']};
const steps={knowledge:['Knowledge','ידיעה'],inquiry:['Adequate inquiry','בירור מספק'],estoppel:['Separate estoppel inquiry','בדיקת השתק נפרדת']};
const actions={agree:['Agree','מסכים/ה'],revise:['Suggest correction','דרוש תיקון'],defer:['Leave open','להשאיר פתוח']};
const responses=r=>page.reviews.filter(s=>s.case===r.case);
const docket=r=>`${local(r.title)} · <bdi>${esc(r.case)}</bdi>`;
function assumptions(){
 const b=page.baseline;
 return `<details class="box"><summary>${t('Starting point · §9, Gantz and assumed facts','נקודת המוצא · סעיף 9, גנז והעובדות שהונחו')}</summary>
 <div class="stack tight">
 <div class="row">${link(b.sourceUrl,t('Land Law §9','חוק המקרקעין, סעיף 9'))} ${link(b.judgmentUrl,t('Gantz · Barak ¶¶26–27','גנז · ברק, פס׳ 26–27'))}</div>
 <blockquote lang="he" dir="rtl">${esc(b.quote)}</blockquote>
 <p>${t('We ask whether the first buyer can be denied enforcement against the second. A missing cautionary note alone is insufficient.','נבחן אם יש לשלול מהרוכש הראשון אכיפה כלפי השני. היעדר הערת אזהרה לבדו אינו מספיק.')}</p>
 <p>${t('Unless varied, assume competing paid transactions within scope. The first buyer could record a note and failed. The later buyer checked, took possession and recorded a note, but did not register the transaction. Initially assume good faith by the second buyer, a causal link without their fault and bad faith in seeking enforcement. New findings test those assumptions while keeping the original statutory inputs fixed.','אלא אם צוין אחרת, מדובר בעסקאות נוגדות בתמורה שבתחולת המודל. הראשון יכול היה לרשום הערה ולא עשה זאת. השני בדק, תפס חזקה ורשם הערה אך לא השלים רישום עסקה. תחילה מניחים תום לב של השני, קשר סיבתי ללא אשם מצדו וחוסר תום לב בדרישת האכיפה. הקביעות החדשות בוחנות הנחות אלו תוך שמירה על נתוני הקלט המקוריים של סעיף 9.')}</p>
 </div></details>`;
}
function comparison(r){
 const branch=r.step==='estoppel';
 return `<section class="stack tight">
 <h3>${t('Same facts, before and after this judgment','אותן עובדות, לפני פסק הדין ואחריו')}</h3>
 <p>${t('Hypotheticals. Each row tests whether to deny the first buyer enforcement against the second. No row awards ownership.','דוגמאות היפותטיות. בכל שורה נבדק אם יש לשלול מהראשון אכיפה כלפי השני. אין כאן הכרעת בעלות.')}</p>
 ${branch?`<div class="note">${t('In the first three rows the buyers knew of the earlier deal and lack statutory good faith. Gantz stays outside scope. Assume a representation of abandonment attributable to the municipality and reasonable reliance. Only detriment varies. The last row tests knowledge alone under Gantz.','בשלוש השורות הראשונות הרוכשים ידעו על העסקה הקודמת והונח שאין תום לב לפי סעיף 9. מודל גנז אינו חל. נניח מצג של ויתור המיוחס לעירייה והסתמכות סבירה. רק שינוי המצב לרעה משתנה. השורה האחרונה בודקת ידיעה בלבד לפי גנז.')}</div>`:''}
 <table class="effects seriesTable"><thead><tr><th>${t('Example','דוגמה')}</th><th>${t('Before','לפני')}</th><th>${t('Proposed','מוצע')}</th></tr></thead><tbody>
 ${r.examples.map(({test,before,after})=>{
   const field=branch && after.branch!=='outside'?'branch':'bar';
   return `<tr><th scope="row">${local(cases[test])}<br><small>${after.priority?t('§9 supports second','סעיף 9 תומך בשני'):t('§9 gives no support to second','אין תמיכה בשני לפי סעיף 9')}</small></th>
   <td>${local(outcomes[before[field]])}</td><td class="${before[field]!==after[field]?'delta':''}">${local(outcomes[after[field]])}</td></tr>`;
 }).join('')}</tbody></table>
 <small>${t('§9 is unchanged in both columns. A negative result leaves priority unresolved here.','תוצאת סעיף 9 זהה בשתי העמודות. בהיעדר תמיכה לא מוכרעת כאן שאלת העדיפות.')}</small>
 ${assumptions()}</section>`;
}
function review(r){
 const saved=responses(r),prior=drafts.get(r.case)||saved[0]||{};
 if(staff)return `<h3>${t('Private responses','תגובות פרטיות')} · ${saved.length}</h3>`+
   saved.map(s=>`<div class="box"><b>${local(actions[s.answer])}</b><p class="entry">${esc(s.note)}</p></div>`).join('');
 return `<form id="review" class="stack rule">
 <h3>${t('Do the proposed reading and examples reflect the holding?','האם הקריאה המוצעת והדוגמאות משקפות את ההכרעה?')}</h3>
 <div class="row">${Object.keys(actions).map(a=>`<label class="item"><input type="radio" required name="answer" value="${a}" ${prior.answer===a?'checked':''}>${local(actions[a])}</label>`).join('')}</div>
 <label>${t('What should change? Include the paragraph and expected outcome for a correction.','מה לשנות? לתיקון, ציינו פסקה ואת התוצאה הצפויה.')}
 <textarea name="note" maxlength="3000" dir="auto" rows="3" ${prior.answer==='revise'?'required':''}>${esc(prior.note||'')}</textarea></label>
 <small>${t('Saved locally for the review team. Omit confidential details. Responses do not change any rule or later example.','נשמר מקומית לצוות הבדיקה. אין לכלול מידע חסוי. התגובה אינה משנה כלל או דוגמה מאוחרת.')}</small>
 <div class="spread"><button class="primary">${t('Save review','שמירת הבדיקה')}</button>
 ${saved.length?`<button type="button" id="withdraw">${t('Withdraw response','מחיקת התגובה')}</button>`:''}</div>
 </form>`;
}
function render(){
 const lang=he?'he':'en', r=page?.items[index];
 document.documentElement.lang=lang;
 document.documentElement.dir=he?'rtl':'ltr';
 document.title=t('After Gantz','אחרי גנז')+' · Lean Israel Law';
 url.searchParams.set('lang',lang);
 if(r)url.searchParams.set('case',r.case);
 history.replaceState(null,'',url);
 $('actions').innerHTML=`<a href="/legal?track=link&amp;lang=${lang}&amp;section=R2962156L47&amp;discover=1&amp;cites=${encodeURIComponent('ע"א 2643/97')}">${t('All Gantz matches','כל אזכורי גנז')}</a>
 ${staff&&key?`<button id="exit">${t('Sign out','יציאה')}</button>`:''}
 <button id="lang">${t('עברית','English')}</button>`;
 $('intro').innerHTML=`<div class="label">${t('Land Law §9 · Local pilot','חוק המקרקעין, סעיף 9 · ניסוי מקומי')}</div>
 <h1>${t('Ten judgments after Gantz','עשרה פסקי דין אחרי גנז')}</h1>
 <p>${t('AI flagged these decisions. Check each proposed reading against the reasons, the order and separate opinions. Later examples assume every earlier proposal.','המודל איתר את פסקי הדין. בדקו כל הצעה מול ההנמקה, התוצאה והדעות הנוספות. הדוגמאות המאוחרות מניחות שכל ההצעות הקודמות התקבלו.')}</p>`;
 if(!page){
   $('content').innerHTML=staff?`<form id="login" class="sheet pad stack"><label>${t('Reviewer key','מפתח בודק')} <input name="key" type="password" required></label><button>${t('View responses','הצגת תגובות')}</button></form>`:'…';
   return;
 }
 const chain=page.items.slice(0,index+1).filter(i=>i.step!=='keep');
 const names=page.items.map((s,i)=>`${i+1}. ${local(s.title)} · ${esc(s.case)} ${responses(s).length?'✓':''}`);
 $('content').innerHTML=`<div class="seriesLayout"><aside class="stack tight">
 <div class="spread"><b>${staff?t('Responses','תגובות'):t('Responses saved','תגובות שנשמרו')}</b><bdi>${page.reviews.length}${staff?'':' / '+names.length}</bdi></div>
 <select id="choose" aria-label="${t('Judgment','פסק דין')}">${names.map((n,i)=>`<option value="${i}" ${index===i?'selected':''}>${n}</option>`).join('')}</select>
 <div class="seriesList">${page.items.map((s,i)=>`<button data-go="${i}" ${i===index?'aria-current="step"':''}>
 <span class="num">${i+1}</span><span>${docket(s)}<br><small>${s.date.slice(0,4)} · ${local(kinds[s.kind])}</small></span>${responses(s).length?'✓':''}</button>`).join('')}</div>
 <small>${t('Lean checked','Lean בדק')} ${page.checks} ${t('example results. Legal review pending.','תוצאות של דוגמאות. ממתין לבדיקה משפטית.')}</small>
 </aside>
 <article class="sheet pad stack">
 <div class="spread"><span class="label">${t('Step','שלב')} ${index+1} / ${names.length} · <bdi>${esc(r.date)}</bdi></span>
 <span class="badge warn">${local(kinds[r.kind])}</span></div>
 <div class="stack tight"><div class="spread"><h2>${docket(r)}</h2>${link(r.url,t('Read judgment','לקריאת פסק הדין'))}</div>
 <b>${local(r.pin)}</b><p>${local(r.reading)}</p></div>
 <div class="note stack tight"><b>${t('For counsel to verify','לבדיקה משפטית')}</b>${local(r.focus)}</div>
 <div class="row"><b>${t('Proposed model so far','המודל המוצע עד כאן')}</b><span class="badge">${t('Gantz','גנז')}</span>${chain.map(s=>`+ <span class="badge">${local(steps[s.step])} · <bdi>${esc(s.case)}</bdi></span>`).join('')}
 ${r.step==='keep'?`<small>${t('No new condition','ללא תנאי חדש')}</small>`:''}</div>
 ${comparison(r)}${review(r)}
 <div class="row rule">${index?`<button data-go="${index-1}">${t('Previous','הקודם')}</button>`:''}
 ${index+1<names.length?`<button data-go="${index+1}">${t('Next judgment','לפסק הדין הבא')}</button>`:''}</div>
 </article></div>`;
}
async function request(data){
 if(busy)return;
 busy=true;
 $('error').hidden=true;
 $('notice').textContent='';
 $('content').inert=true;
 try{
   const headers=staff?{Authorization:'Bearer '+key}:{};
   const options={headers};
   if(data){
     headers['Content-Type']='application/json';
     options.method='POST';
     options.body=JSON.stringify(data);
   }
   const response=await fetch('/opinions/series'+(staff?'/inbox':''),options);
   if(!response.ok)throw Error(response.status);
   page=await response.json();
   index=Math.max(0,page.items.findIndex(i=>i.case===url.searchParams.get('case')));
   if(data){
     drafts.delete(data.case);
     $('notice').textContent=data.answer==='withdraw'?t('Response removed','התגובה נמחקה'):t('Saved locally','נשמר מקומית');
   }
   render();
 }catch(e){
   $('error').hidden=false;
   $('error').textContent=t('Unable to load or save. Check access and reload for the current version.','הטעינה או השמירה נכשלה. בדקו הרשאה וטענו מחדש לגרסה הנוכחית.')+' ('+e.message+')';
 }finally{
   $('content').inert=false;
   busy=false;
   window.scrollTo(0,0);
 }
}
function save(withdraw){
 const r=page.items[index],form=$('review');
 request({digest:page.digest,case:r.case,answer:withdraw?'withdraw':form.elements.answer.value,
   note:withdraw?'':form.elements.note.value,version:responses(r)[0]?.version||0});
}
document.addEventListener('input',e=>{
 if(e.target.form?.id!=='review')return;
 const fields=e.target.form.elements,answer=fields.answer.value,note=fields.note.value;
 drafts.set(page.items[index].case,{answer,note});
 fields.note.required=answer==='revise';
 fields.note.setCustomValidity(answer==='revise'&&!note.trim()?t('Explain the correction','נא לפרט את התיקון'):'');
});
function go(i){
 index=i;
 $('notice').textContent='';
 render();
 window.scrollTo(0,0);
}
document.addEventListener('change',e=>{if(e.target.id==='choose')go(Number(e.target.value))});
document.addEventListener('click',e=>{
 const button=e.target.closest('button');
 if(!button||busy)return;
 if(button.dataset.go!==undefined)go(Number(button.dataset.go));
 if(button.id==='lang'){he=!he;render()}
 if(button.id==='exit')location.reload();
 if(button.id==='withdraw'&&confirm(t('Remove this response?','למחוק תגובה זו?')))save(true);
});
document.addEventListener('submit',e=>{
 e.preventDefault();
 if(e.target.id==='login'){key=e.target.elements.key.value.trim();request()}
 if(e.target.id==='review')save(false);
});
render();
if(!staff)request();
