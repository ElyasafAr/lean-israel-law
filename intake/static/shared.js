'use strict';
// The local account only provides private feedback. Reviewer credentials stay in memory.
const council=(()=>{
 let shared,reviewer='',preview=null,working=false;
 const active=()=>query.get('view')==='shared';
 const here=()=>shared.items[index];
 const message=(en,iw)=>{ $('error').hidden=false;$('error').textContent=t(en,iw);window.scrollTo(0,0) };
 async function api(payload,key=''){
   const headers=key?{Authorization:'Bearer '+key}:{};
   const options={headers};
   if(payload){headers['Content-Type']='application/json';options.method='POST';options.body=JSON.stringify(payload)}
   const res=await legalFetch(endpoint.replace('?',(key?'/panel':'/shared')+'?'),options);
   if(!res.ok)throw Error(res.status);
   return res.json();
 }
 async function load(){
   shared=await api(null,reviewer);
   if(shared.digest!==page.digest)throw Error('409');
   preview=null;
 }
 const count=()=>shared.items.reduce((a,x)=>a+x.count,0);
 function heading(){
   return `<div class="spread rule">
   <div class="row"><button id="privateMode" class="${active()?'':'primary'}">${t('My working copy','הגרסה שלי')}</button>
   <button id="sharedMode" class="${active()?'primary':''}">${t('Shared overlay','פסיקה משותפת')} · v${shared.revision}</button>
   ${count()?`<span class="badge warn">${count()} ${t('pending','ממתינות להכרעה')}</span>`:''}</div>
   ${active()?`<div class="row"><button class="subtle" id="syncShared">${t('Refresh','רענון')}</button>
   ${window.legalPages?'':reviewer?`<button id="endReview">${t('Sign out of review','יציאה מבדיקת הצעות')}</button>`:`<details><summary>${t('Reviewer access','כניסת צוות הבדיקה')}</summary>
   <form id="reviewLogin" class="row"><label>${t('Reviewer key','מפתח בודק')} <input type="password" name="key" autocomplete="off" required></label>
   <button>${t('Review proposals','לבדיקת ההצעות')}</button></form></details>`}</div>`:''}
   </div>`;
 }
 const status=x=>x.disputed?t('Different readings','מחלוקת'):x.count?t('Under review','בבדיקה'):x.active?t('Adopted','אומץ'):t('No adopted reading','טרם אומצה פרשנות');
 const checks=()=>active()?shared.run?.checks||0:page.checks;
 const name=i=>active()?status(shared.items[i]):effect(page.items[i].current);
 const summary=()=>active()?t('Shared project version','גרסת המיזם המשותפת'):t('Private working copy','גרסת עבודה פרטית');
 function mini(v){
   const rows=v.examples.filter((x,n)=>n===0||x.axis===index);
   return `<div class="stack tight">
   <table class="effects seriesTable"><thead><tr><th>${t('Finding','קביעה')}</th><th>${t('Earlier steps','שלבים קודמים')}</th><th>${t('With proposal','עם ההצעה')}</th></tr></thead>
   <tbody>${rows.map(x=>{
    const val=x.axis===index?x.value:v.effective.effect==='require'?true:v.effective.effect==='exclude'?false:null;
    const desc=['keep','scope'].includes(v.effective.effect)?t('Starting assumptions','הנחות הפתיחה'):val===null?t('Unknown','לא ידוע'):val?t('Yes','מתקיים'):t('No','לא מתקיים');
    return `<tr><th>${desc}</th><td>${result(x.before)}</td><td class="${result(x.before)===result(x.after)?'':'delta'}">${result(x.after)}</td></tr>`;
   }).join('')}</tbody></table>
   <small>${t('Test each stated condition separately. Earlier requirements hold, exceptions are absent and other inquiries remain open.','כל תנאי נבדק בנפרד. דרישות קודמות מתקיימות, אין סייגים ובירורים אחרים נשארים פתוחים.')}</small>
   <small>Lean · ${v.checks} ${t('checked outputs','תוצאות מאומתות')} · <bdi>${esc(v.program.slice(0,9))}</bdi></small></div>`;
 }
 const outcome=k=>({adopted:t('Adopted','אומצה'),alternative:t('Alternative preserved','נשמרה כחלופה'),
  retained:t('Existing version retained','הגרסה הקודמת נשמרה'),withdrawn:t('Withdrawn','נמשכה'),
  outdated:t('The version changed. Preview again to resubmit.','הגרסה השתנתה. להגשה חוזרת יש לצפות שוב בהצעה.')})[k];
 function offer(r){
   const x=here(),mine=x.proposals[0];
   if(x.mine==='open'&&mine)return `<div class="note stack tight"><b>${status(x)}</b>${reading(mine.plan)}
     <span>${phrase(mine.pinpoint)}</span><button id="retract">${t('Withdraw pending proposal','משיכת ההצעה הממתינה')}</button></div>`;
   if(!r.review||r.review.stale||r.review.answer!=='agree'||page.status!=='ready'||!r.date||r.current.effect==='unclear')return '';
   const pre=preview?.id===r.id?preview:null;
   return `<section id="offer" class="box stack">
   <h3>${t('Propose this reading for shared review','הצעת הפרשנות לבדיקה משותפת')}</h3>
   ${x.mine?`<small>${outcome(x.mine)}</small>`:''}
   <p>${t('Your confirmation is private. Preview one reading against the adopted version, without other private edits or unreviewed AI steps.','האישור שלך פרטי. אפשר לבדוק הצעה אחת מול הגרסה שאומצה, ללא תיקונים פרטיים אחרים או הצעות שטרם אושרו.')}</p>
   ${pre?`<div class="note"><b>${t('Reading to share','הפרשנות לשיתוף')}</b><div>${reading(pre.plan)}</div></div>
   ${mini(pre.preview)}
   <form id="offerForm" class="stack">
   <label>${t('Judge and paragraph or page · shared with the reading','שם השופט ופסקה או עמוד · ישותף עם ההצעה')}
   <input type="text" name="pinpoint" maxlength="300" required dir="auto"></label>
   <label class="item"><input type="checkbox" required name="consent">
   ${t('I confirm these examples and consent to sharing the displayed reading and citation with reviewers. If adopted, both enter public project history. My private note stays private.','בדקתי את הדוגמאות ואני מאשר/ת לשתף את הפרשנות המוצגת ואת מראה המקום עם הבודקים. אם יאומצו יישמרו בהיסטוריה הפומבית של המיזם. ההערה הפרטית תישאר פרטית.')}</label>
   <button class="primary">${t('Submit for review','הגשה לבדיקה')}</button></form>`:
   `<button id="preview">${t('Preview on shared version','בדיקה מול הגרסה המשותפת')} · v${shared.revision}</button>`}
   </section>`;
 }
 // Only pair outcomes when the very same finding was varied. Never align
 // two unrelated Hebrew predicates because both happen to have a yes row.
 function differences(x){
   if(!x.disputed)return '';
   const alternatives=x.proposals.map((p,n)=>({...p.preview,title:t('Proposal','הצעה')+' '+(n+1)}));
   if(x.active)alternatives.push({effective:shared.plans[index],examples:shared.run.frames[index],title:t('Current','קיים')});
   const labels=[...new Set(alternatives.map(a=>a.effective.condition).filter(Boolean))];
   if(labels.length!==1||alternatives.some(a=>a.effective.repeat!==undefined))
     return `<div class="note warn">${t('The proposals use different findings. Compare their scope before comparing outcomes.','ההצעות משתמשות בקביעות שונות. השוו תחילה את תחולתן ורק אז את התוצאות.')}</div>`;
   const outcomeAt=(a,v)=>{
     const sample=a.examples.find(e=>e.axis===index&&e.value===v)||a.examples[0];
     return result(sample.after);
   };
   const rows=[true,false,null].map(v=>{
    const answers=alternatives.map(a=>outcomeAt(a,v));
    if(new Set(answers).size===1)return '';
    return `<tr><th>${v===null?t('Unknown','לא ידוע'):v?t('Yes','מתקיים'):t('No','לא מתקיים')}</th>${answers.map(a=>`<td>${a}</td>`).join('')}</tr>`;
   }).join('');
   if(!rows)return '';
   return `<div class="note stack tight"><b>${t('Where identical facts produce different results','אותן עובדות, תוצאות שונות')}</b>
    <div>${phrase(labels[0])}</div>
    <div class="compareScroll"><table class="effects"><thead><tr><th>${t('Finding','קביעה')}</th>${alternatives.map(a=>`<th>${a.title}</th>`).join('')}</tr></thead>
    <tbody>${rows}</tbody></table></div></div>`;
 }
 function adjudicate(x){
   if(!reviewer||!x.count)return '';
   return `<section class="rule stack">
   <h3>${t('Compare submitted readings','השוואת הפרשנויות שהוגשו')}</h3>
   <div class="alternatives">${x.proposals.map((p,i)=>`<div class="box stack tight">
   <b>${t('Proposal','הצעה')} ${i+1} · ${effect(p.plan)}</b><p>${phrase(p.pinpoint)}</p>
   <div>${reading(p.plan)}</div>${mini(p.preview)}</div>`).join('')}</div>
   ${differences(x)}
   ${x.eligible?`<form id="resolve" class="stack">
   <label>${t('Reviewer decision','החלטת הבודק')}<select name="selected" required>
   <option value="">${t('Leave open until resolved','להשאיר פתוח עד להכרעה')}</option>
   ${x.proposals.map((p,i)=>`<option value="${esc(p.id)}">${t('Adopt proposal','לאמץ הצעה')} ${i+1}</option>`).join('')}
   <option value="retain">${t('Close and retain the current version','לסגור ולהשאיר את הגרסה הקיימת')}</option></select></label>
   <label>${t('Shared reasons · cite the controlling passage and address the alternatives','נימוקים משותפים · ציינו את הקטע המכריע והתייחסו לחלופות')}<textarea name="reason" required maxlength="2000" rows="3" dir="auto"></textarea></label>
   <small>${t('Adoption checks the whole series again. Other pending judgments will require resubmission against the new version.','אימוץ ההצעה בודק מחדש את כל הסדרה. הצעות ממתינות בתיקים אחרים ידרשו הגשה מחדש מול הגרסה החדשה.')}</small>
   <button class="primary">${t('Record decision','שמירת ההחלטה')}</button></form>`:t('Another reviewer must decide.','על בודק אחר להכריע.')}
   </section>`;
 }
 function body(){
  const x=here();
  return `<section class="stack">
  <div class="${x.count?'note warn':'note'} stack tight"><b>${status(x)} · v${shared.revision}</b>
  ${x.count?t('The last adopted version stays in force for the project while review is open. No vote or automatic selection.','הגרסה שאומצה נשארת בתוקף במיזם עד להכרעה. אין הצבעה או בחירה אוטומטית.'):''}
  ${x.active?`<div>${reading(x.active.plan)}</div><b>${phrase(x.active.pinpoint)}</b>`:t('This judgment contributes no shared change yet.','פסק דין זה טרם שינה את הגרסה המשותפת.')}
  </div>
  ${shared.run?examples({examples:shared.run.frames[index]},i=>shared.plans[i]):`<p>${t('The starting model is unchanged. Only adopted readings enter the shared overlay.','מודל המוצא נשמר. רק פרשנויות שאומצו ייכללו בשכבה המשותפת.')}</p>`}
  ${adjudicate(x)}
  ${x.history.length?`<div class="rule stack tight"><h3>${t('Decision history','היסטוריית החלטות')}</h3>
  ${x.history.map(h=>`<div class="box stack tight"><b>v${h.revision} · ${outcome(h.adopted?'adopted':'retained')} · ${new Date(h.created*1000).toISOString().slice(0,10)}</b>
  ${h.reading?`<div>${reading(h.reading)} · ${phrase(h.pinpoint)}</div>`:''}<p class="entry">${esc(h.reason)}</p></div>`).join('')}</div>`:''}
  ${x.past.length?`<details><summary>${t('Prior submissions · reviewers only','הצעות קודמות · לצוות הבדיקה')}</summary>
  ${x.past.map(p=>`<div class="box"><b>${outcome(p.state)}</b> · ${phrase(p.pinpoint)}<div>${reading(p.plan)}</div></div>`).join('')}</details>`:''}
  </section>`;
 }

 async function perform(action,values={}){
   if(working||busy)return;
   working=true;
   const key=here().id;
   $('error').hidden=true;
   $('notice').textContent=t('Checking the current version…','הגרסה הנוכחית נבדקת…');
   $('content').inert=true;$('intro').inert=true;
   try{
     if(action==='login'){
       const rows=await api(null,values.key);
       if(rows.digest!==page.digest)throw Error('409');
       shared=rows;reviewer=values.key;
     }else if(action==='sync'){
       await load();
     }else{
       const out=await api({action,id:key,revision:shared.revision,digest:shared.digest,...values},reviewer);
       if(action==='preview')preview={...out,id:key};
       else await load();
     }
     render();
     if(action==='preview')$('offer').scrollIntoView({block:'start'});
     else if(action==='submit'||action==='retract'){
       $('notice').textContent=action==='submit'?t('Submitted for review','הוגש לבדיקה'):t('Proposal withdrawn','ההצעה נמשכה');
       window.scrollTo(0,0);
     }else window.scrollTo(0,0);
   }catch(e){
     $('notice').textContent='';
     if(e.message==='409')message('The version, proposals or checks changed. Refresh and compare again.','הגרסה, ההצעות או הבדיקות השתנו. יש לרענן ולהשוות מחדש.');
     else message('Could not complete review. Check access and required fields.','הפעולה לא הושלמה. בדקו הרשאות ושדות חובה.');
   }finally{
     working=false;$('content').inert=false;$('intro').inert=false;
   }
 }
 document.addEventListener('click',e=>{
   const b=e.target.closest('button');
   if(!b||busy||working)return;
   if(b.id==='sharedMode'||b.id==='privateMode'||b.id==='endReview'){
     if(b.id==='privateMode')query.delete('view');else query.set('view','shared');
     reviewer='';preview=null;
     $('content').replaceChildren();$('intro').replaceChildren();request();return;
   }
   if(b.id==='syncShared')perform('sync');
   if(b.id==='preview')perform('preview',{version:page.version});
   if(b.id==='retract'&&confirm(t('Withdraw this submission?','למשוך את ההצעה?')))perform('retract',{proposal:here().proposals[0].id});
 });
 document.addEventListener('submit',e=>{
   const f=e.target;
   if(f.id==='feedback')return;
   e.preventDefault();
   const fields=f.elements;
   if(f.id==='reviewLogin')perform('login',{key:fields.key.value.trim()});
   if(f.id==='offerForm')perform('submit',{version:page.version,receipt:preview.preview.receipt,
      consent:fields.consent.checked,pinpoint:fields.pinpoint.value});
   if(f.id==='resolve'&&confirm(t('Record this decision in the shared history?','לשמור החלטה זו בהיסטוריה המשותפת?')))
     perform('resolve',{ballot:here().ballot,selected:fields.selected.value==='retain'?null:fields.selected.value,reason:fields.reason.value});
 });
 return {load,active,heading,offer,body,name,summary,checks,program:()=>active()?shared.run?.program||'':page.program};
})();
