'use strict';
let selected, matches, filterSection='', offset=0, query='', number='';
const operations=()=>({
 require:t('Add a necessary condition','הוספת תנאי הכרחי'),
 exclude:t('Exclude a situation','החרגת מקרה'),
 separate:t('Test a separate consequence','בחינת תוצאה נפרדת'),
 note:t('Link for interpretation only','קישור לצורך פרשנות בלבד')
});
function courtMenu(){
 if(track==='link')return '';
 return `<div class="row courtMenu">${mode.gantzAI?btn('ai',t('Gantz · paste an opinion','גנז · הדבקת חוות דעת'),track==='judgment'&&aiInput?'primary':''):''}
 ${btn('manual',t('Gantz · guided review','גנז · בדיקה מודרכת'),track==='judgment'&&(!mode.gantzAI||!aiInput)?'primary':'')}
 ${btn('link',t('Find a section and add a ruling','איתור סעיף והוספת פסיקה'),track==='link'?'primary':'')}</div>`;
}
function opinionForm(){
 const d=drafts.opinion,s=selected;
 return `<div class="grid"><section class="sheet pad stack">
 <div class="spread"><span class="label">${icon('book')} ${t('Selected section','הסעיף שנבחר')}</span>${d.id?'':btn('change',t('Change section','החלפת סעיף'),'subtle')}</div>
 <h2 dir="rtl">${esc(s.title)} · סעיף ${esc(s.label)}</h2>
 <blockquote lang="he" dir="rtl">${esc(s.quote)}</blockquote>
 ${link(s.sourceUrl,t('Read the source','לקריאת המקור'))}
 <details><summary>${t('Current model and limits','המודל הקיים ומגבלותיו באנגלית')}</summary><p dir="ltr">${esc(s.effect)}</p><p dir="ltr">${esc(s.limits)}</p></details></section>
 <form class="sheet pad stack" id="opinionForm">
 <label>${t('Your opinion in Hebrew','חוות הדעת שלך בעברית')}
 <textarea name="opinion" lang="he" dir="rtl" rows="6" required maxlength="3000" placeholder="לדעתי יש להחיל את הסעיף רק אם…">${esc(d.opinion)}</textarea></label>
 <small>${t('Describe one change and when it applies. No case number needed. Omit personal and confidential information.','תארו שינוי אחד ומתי הוא חל. אין צורך במספר תיק. אל תכללו מידע אישי או חסוי.')}</small>
 <div class="note">${t('The AI proposes an interpretation. Lean checks examples against the draft. Reviewers see your opinion only if you confirm and send it.','הבינה המלאכותית תציע פרשנות ו־Lean יבדוק את הדוגמאות מול הטיוטה. צוות הבדיקה יראה את חוות הדעת רק לאחר אישור ושליחה.')}</div>
 <button class="primary" type="submit">${icon('lock')} ${t('Generate examples','יצירת דוגמאות לבדיקה')}</button>
 </form></div>`;
}
function lawSearch(){
 return `<div class="sheet pad stack">
 <h2>${track==='opinion'?t('Which section would you like to check?','איזה סעיף תרצו לבדוק?'):t('Which section does the ruling affect?','על איזה סעיף משפיעה הפסיקה?')}</h2>
 <form id="search" class="row find"><label>${t('Law or heading in Hebrew','שם החוק או כותרת הסעיף')}<input type="text" name="q" dir="auto" value="${esc(query)}" maxlength="100" placeholder="חוק החוזים"></label>
 <label>${t('Section','סעיף')}<input type="text" name="section" dir="auto" value="${esc(number)}" maxlength="30" placeholder="9"></label>
 <button type="submit" class="primary">${t('Search drafts','חיפוש בטיוטות')}</button></form>
 ${matches?`<p>${matches.total.toLocaleString()} ${t('encoded sections','סעיפים מקודדים')}</p>
 ${matches.items.map(r=>btn('choose:'+r.key,`<span dir="rtl"><b>${esc(r.title)}</b> · ${esc(r.heading)}</span> ${icon('arrow')}`,'hit')).join('')}
 <div class="row">${offset?btn('page:'+(offset-20),t('Previous','הקודם')):''}
 ${offset+20<matches.total?btn('page:'+(offset+20),t('Next','הבא')):''}</div>`:
 `<div class="note">${track==='opinion'?t('Search the encoded sections or start with an example below.','חפשו בסעיפים המקודדים או בחרו אחת מהדוגמאות למטה.'):t('Start with a section already modeled by the community. You can attach a public ruling and check its effect privately.','מתחילים בסעיף שהקהילה כבר מידלה. אפשר לקשר פסק דין פומבי ולבדוק את השפעתו באופן פרטי.')}</div>
 <div class="row">${btn('choose:R2974734L50',t('Contracts §12','חוק החוזים · סעיף 12'))}
 ${btn('choose:R2971156L66',t('Freedom of Information §7','חוק חופש המידע · סעיף 7'))}
 ${btn('choose:R2962156L47',t('Land Law §9','חוק המקרקעין · סעיף 9'))}</div>`}</div>`;
}
async function searchLaw(start){
 const params=new URLSearchParams({q:query,section:number,offset:start});
 matches=await api('/legal/sections?'+params);
 offset=start;
}
const fetchSection=key=>api('/legal/sections?key='+encodeURIComponent(key));
function operationFields(d,statute=false){
 const op=(statute?d.operation:d.position)||'';
 const choices=Object.entries(operations()).slice(0,statute?2:4);
 return `<div class="stack tight" id="operations" ${statute&&!['omission','overreach'].includes(d.position)?'hidden':''}>
 <label>${statute?t('Test a correction (optional)','בדיקת תיקון (לא חובה)'):t('What does the ruling change?','מה משתנה בעקבות הפסיקה?')}
 <select name="${statute?'operation':'position'}" ${statute?'':'required'}><option value="">${statute?t('Comment only','הערה בלבד'):t('Select an effect','בחירת השפעה')}</option>
 ${choices.map(([k,v])=>`<option value="${k}" ${op===k?'selected':''}>${v}</option>`).join('')}</select></label>
 <label id="finding"><span></span><textarea name="condition" dir="auto" rows="2" maxlength="600">${esc(d.condition||'')}</textarea></label>
 <label id="conclusion">${t('What separate conclusion does that support?','באיזו מסקנה נפרדת יש בכך כדי לתמוך?')}<textarea name="consequence" dir="auto" rows="2" maxlength="600">${esc(d.consequence||'')}</textarea></label>
 <small id="explainCheck">${t('We will vary this finding in six examples. The wording is yours. We do not infer facts from your explanation.','נבדוק את הקביעה בשש דוגמאות. הניסוח נשאר שלך. לא נסיק עובדות מתוך ההסבר.')}</small></div>`;
}
function toggleInputs(){
 if(!$('operations'))return;
 const f=$('opinionForm').elements, statute=track==='statute';
 $('operations').hidden=statute&&!['omission','overreach'].includes(f.position.value);
 const op=$('operations').hidden?'':(statute?f.operation:f.position).value;
 $('finding').hidden=$('explainCheck').hidden=!op||op==='note';
 $('conclusion').hidden=op!=='separate';
 $('finding').querySelector('span').textContent=({
   require:t('What must also be true?','איזה תנאי נוסף חייב להתקיים?'),
   exclude:t('When should the existing rule be set aside?','באילו נסיבות אין להחיל את הכלל הקיים?'),
   separate:t('Which circumstances support a separate conclusion?','אילו נסיבות תומכות במסקנה נפרדת?')
 })[op]||'';
 f.condition.required=!$('finding').hidden;
 f.consequence.required=!$('conclusion').hidden;
 if(!statute)f.opinion.required=op==='note';
}
document.addEventListener('change',toggleInputs);
function linkForm(){
 if(!selected)return lawSearch();
 const d=drafts.link,s=selected;
 if(isExample(d)&&!d.passage)return caseReview(d);
 const infer=mode.rulingAI&&(!d.position||d.position==='infer')&&!d.manual;
 const field=(name,label,hint,max)=>`<label>${label}<input dir="auto" required type="text" name="${name}" maxlength="${max}" value="${esc(d[name]||'')}" placeholder="${hint}"></label>`;
 return `<div class="grid"><section class="sheet pad stack">
 <div class="spread"><span class="label">${icon('book')} ${t('Statute · encoded draft','חקיקה · טיוטת הכלל המקודד')}</span>${d.id?'':btn('change',t('Change section','החלפת סעיף'),'subtle')}</div>
 <h2 dir="rtl">${esc(s.title)} · סעיף ${esc(s.label)}</h2>
 <blockquote lang="he" dir="rtl">${esc(s.quote)}</blockquote>
 <div class="spread">${link(s.sourceUrl,t('Hebrew source','מקור הסעיף'))}<small><bdi>${s.target}</bdi></small></div>
 ${mode.discovery?btn('discover',t('Find judgments citing this section','איתור פסקי דין המזכירים את הסעיף'),'primary'):''}
 <div class="row">${btn('related:'+s.target,t('My rulings on this section','הפסיקה שלי על סעיף זה'))}</div>
 <h3>${t('What this route establishes','מה ניתן להסיק מהמודל')}</h3>${s.target==='R2962156L47'&&he?baseline():`<p lang="en" dir="ltr">${esc(s.effect)}</p>`}
 <details><summary>${t('Limits of the draft','גבולות המודל (באנגלית)')}</summary><p dir="ltr" lang="en">${esc(s.limits)}</p></details>
 ${s.target==='R2962156L47'&&mode.gantzAI?btn('ai',t('Gantz · test a Hebrew opinion','גנז · בדיקת חוות דעת בעברית'),'primary'):''}
 ${s.target==='R2962156L47'?btn('manual',t('Review Gantz with worked examples','לבדיקה המודרכת של גנז עם דוגמאות')):''}</section>
 <form class="sheet" id="opinionForm"><div class="pad stack">
 <h2>${t('Case law · link a decision','פסיקה · קישור פסק דין')}</h2>
 <small>${t('Use the public citation. Omit client details, private links and unpublished material.','יש לציין אסמכתה פומבית בלבד, ללא פרטי לקוחות, קישורים פרטיים או חומר שלא פורסם.')}</small>
 <div class="choices">${field('court',t('Court','בית משפט'),t('Supreme Court','בית המשפט העליון'),150)}
 ${field('case',t('Case number','מספר הליך'),t('Proceeding and number','סוג הליך ומספר'),100)}</div>
 <label>${t('Decision date','תאריך ההחלטה')}<input type="date" dir="ltr" name="date" required value="${esc(d.date||'')}" max="${new Date().toISOString().slice(0,10)}"></label>
 ${field('citation',t('Judge and paragraph or page','שופט ופסקה או עמוד'),t('Name, paragraph or page','שם, מספר פסקה או עמוד'),500)}
 ${mode.rulingAI?`<div class="row">${btn('autoRuling',t('Infer from text','הסקה מהטקסט'),infer?'primary':'')}${btn('manualRuling',t('Describe the effect manually','הגדרה ידנית'),infer?'':'primary')}</div>`:''}
 ${infer?lookupNotice():''}
 ${infer?rulingFields(d)+sharingChoice(d):`${operationFields(d)}
 <label>${t('Your reasoning (required for a citation only)','הנמקה (חובה בקישור ללא בדיקה)')}<textarea dir="auto" name="opinion" rows="3" maxlength="5000">${esc(d.opinion)}</textarea></label>`}</div>
 <div class="sheetEnd spread"><small>${t('Visible to you and reviewers','גלוי לך ולצוות הבדיקה')}</small><button class="primary" type="submit">${icon('lock')} ${infer?t('Propose and test an overlay','הצעה ובדיקת דוגמאות'):t('Submit privately','שליחה פרטית')}</button></div></form></div>`;
}
function linkedBody(d){
 const {target,source,draft}=selected;
 const {position,opinion,court,date,citation}=d;
 if(position==='infer')return {...(d.sharePassage?{sharePassage:true}:{}),track:'link',target,source,draft,position,court,date,case:d.case,citation,opinion,language:he?'he':'en',passage:d.passage,reference:d.reference};
 return {track:'link',target,source,draft,position,court,date,case:d.case,citation,opinion,language:he?'he':'en',
   condition:position==='note'?'':d.condition,consequence:position==='separate'?d.consequence:''};
}
function layerResults(r){
 const m=r.comparison;
 if(!m)return '';
 const yes=t('Yes','כן'),no=t('No','לא'),unknown=t('Unresolved','טרם הוכרע');
 const answer=x=>x===null?t('Needs a finding','נדרשת הכרעה'):x?t('Supported','יש תמיכה'):t('Not established','לא הוכח');
 const title=m.operation==='separate'?t('Separate conclusion','מסקנה נפרדת'):t('With the proposal','לפי ההצעה');
 return `<section class="stack rule"><div class="spread"><h2>${t('Does this match your meaning?','האם זו כוונתך?')}</h2>
 <span class="badge">${t('Lean checked · proposal only','נבדק ב־Lean · הצעה בלבד')}</span></div>
 ${r.source.startsWith('R2962156L47:')&&he?'<p>המודל בוחן את עדיפות הרוכש השני בעסקאות נוגדות לפי סעיף 9.</p>':`<p dir="ltr" lang="en">${esc(m.effect)}</p>`}
 <div class="note"><b>${operations()[m.operation]}</b><div dir="auto">${esc(r.condition)}</div>
 ${r.consequence?`<div dir="auto">${esc(r.consequence)}</div>`:''}</div>
 <p>${t('Compare the two examples. Only the following inputs differ.','בין שתי הדוגמאות יש הבדל רק בנתונים הבאים.')}</p>
 <ul class="differences">${Object.keys(m.examples[0]).filter(k=>m.examples[0][k]!==m.examples[1][k]).map(k=>{
   const name=({secondGaveConsideration:t('Second buyer gave consideration','הרוכש השני נתן תמורה'),goodFaithLostTime:t('Time good faith ended','מועד אובדן תום הלב'),secondLostGoodFaith:t('Good faith was lost','תום הלב אבד'),secondRegistered:t('Second transaction registered','העסקה השנייה נרשמה')})[k]||k.replace(/([A-Z])/g,' $1');
   const value=x=>x===true?yes:x===false?no:x;
   return `<li><bdi>${esc(name)}</bdi> · ${t('first example','דוגמה ראשונה')} ${value(m.examples[0][k])} · ${t('second example','דוגמה שנייה')} ${value(m.examples[1][k])}</li>`;
 }).join('')}</ul>
 <table class="effects"><thead><tr><th>${t('Existing rule','הכלל הקיים')}</th><th>${t('Your finding','הקביעה שלך')}</th><th>${title}</th></tr></thead>
 <tbody>${m.cases.map(c=>`<tr><th scope="row">${c.original?1:2} · ${answer(c.original)}</th><td>${c.finding===null?unknown:c.finding?yes:no}</td><td>${answer(c.result)}</td></tr>`).join('')}</tbody></table>
 <small>${t('Two existing examples, each with three variations. Assume the proposed interpretation applies. A missing basis here leaves other legal grounds open.','שתי דוגמאות קיימות, כל אחת בשלוש גרסאות. ההנחה היא שהפרשנות המוצעת חלה. היעדר תמיכה במסלול זה משאיר עילות אחרות פתוחות.')}</small>
 <details><summary>${t('Facts in the two draft examples','נתוני שתי הדוגמאות בטיוטה')}</summary>
 ${m.examples.map((ex,i)=>`<p><b>${answer(!i)}</b></p><dl dir="ltr">${Object.entries(ex).map(([k,v])=>`<dt>${esc(k.replace(/([A-Z])/g,' $1'))}</dt><dd>${v===true?yes:v===false?no:v}</dd>`).join('')}</dl>`).join('')}</details>
 ${r.confirmation?`<div class="note">${r.confirmation.answer==='match'?t('Confirmed by contributor','התורם אישר התאמה'):t('Correction requested','התבקש תיקון')}<div dir="auto">${esc(r.confirmation.why)}</div></div>`:
 staff?`<p>${t('Awaiting contributor response','ממתינים לתשובת התורם')}</p>`:
 `<form class="stack" data-effects="${r.id}"><label>${t('What should change? Required for a correction.','מה צריך לשנות? חובה בבקשת תיקון.')}<textarea dir="auto" name="why" rows="2" maxlength="2000"></textarea></label>
 <div class="row"><button type="submit" class="primary" value="match">${t('This matches my opinion','זה תואם את עמדתי')}</button>
 <button type="submit" value="revise">${t('Request correction','בקשת תיקון')}</button></div></form>`}</section>`;
}
