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
const countLabel=law=>law.count===1?t('1 section',regulation(law)?'תקנה אחת':'סעיף אחד'):
 law.count+' '+t('sections',regulation(law)?'תקנות':'סעיפים');
const regulation=s=>s.title.startsWith('תקנות ');
const provision=s=>t(regulation(s)?'Regulation':'Section',regulation(s)?'תקנה':'סעיף')+' '+esc(s.label);
function provisionTitle(s){
 const heading=(s.heading||'').replace(/^(\S+)\.\s*/, (all,n)=>n===s.label?'':all);
 return provision(s)+(heading?' · <bdi dir="rtl">'+esc(heading)+'</bdi>':'');
}
function provisionCard(s){
 const excerpt=s.excerpt||[s.quote];
 const special=s.target===data?.chain?.target;
 return `<section class="sheet pad stack sourceCard">
 <div class="spread"><span class="label">${icon('book')} ${t('Source text','מתוך נוסח המקור')}</span>${link(s.sourceUrl,t('Full source','למקור המלא'))}</div>
 <blockquote lang="he" dir="rtl">${esc(excerpt[0])}${excerpt.length>1?`<div class="clauses">${excerpt.slice(1).map(line=>`<p>${esc(line)}</p>`).join('')}</div>`:''}</blockquote>
 <details class="rule"><summary>${t('What the project currently checks','מה נבדק כיום במיזם')}</summary>
 <div class="stack tight"><small>${t('The exact text used in the draft','הנוסח המדויק שעליו מבוססת הטיוטה')}</small><p dir="rtl">${esc(s.quote)}</p>
 ${special&&he?baseline():`<p dir="ltr" lang="en">${esc(s.effect)}</p>`}
 <small dir="ltr" lang="en">${esc(s.limits)}</small></div></details>
 ${special?`<details class="rule"><summary>${t('More reviews of this section','בדיקות נוספות לסעיף זה')}</summary><div class="stack tight">
 ${link('/legal?track=statute&amp;lang='+(he?'he':'en'),t('Review the existing draft','בדיקת הטיוטה הקיימת'))}
 ${link('/legal?track=judgment&amp;lang='+(he?'he':'en'),t('Guided Gantz review','בדיקה מודרכת של הלכת גנז'))}
 ${mode.courtPilot?link('/legal/overlay?lang='+(he?'he':'en'),t('Compare later judgments','השוואת פסקי דין מאוחרים')):''}</div></details>`:''}
 ${mode.discovery&&track==='link'?btn('discover',t('Find related judgments','איתור פסקי דין הקשורים לסעיף')):''}
 ${track==='link'?btn('related:'+s.target,t('My contributions on this provision','ההגשות שלי כאן'),'subtle'):''}</section>`;
}
function interpretation(d){
 return `<label>${t('Your interpretation in Hebrew','חוות הדעת שלך בעברית')}
 <textarea name="opinion" lang="he" dir="rtl" rows="5" ${track==='opinion'?'required':''} maxlength="${track==='opinion'?3000:5000}" placeholder="מה לדעתך צריך להשתנות ובאילו נסיבות?">${esc(d.opinion)}</textarea></label>
 <small>${t('Focus on one change. Leave out personal or confidential details.','התמקדו בשינוי אחד. אין לכלול מידע אישי או חסוי.')}</small>`;
}
function opinionForm(){
 const d=drafts.opinion;
 return `<div class="grid">${provisionCard(selected)}
 <form class="sheet pad stack" id="opinionForm">
 ${interpretation(d)}
 ${d.id?'':`<div class="citationChoice">${btn('attach',t('Cite a judgment (optional)','צירוף פסק דין כמקור (לא חובה)'),'subtle')}
 <small>${t('Only if your interpretation relies on a specific judgment.','רק אם חוות הדעת מבוססת על פסק דין מסוים.')}</small></div>`}
 <button class="primary" type="submit">${t('Generate examples to review','יצירת דוגמאות לבדיקה')} ${icon('arrow')}</button>
 <small class="privacy">${icon('lock')} ${t('Only you see the draft until you confirm and send it to the review team.','רק אתם רואים את הטיוטה עד שתאשרו ותשלחו אותה לצוות הבדיקה.')}</small>
 </form></div>`;
}
let scope=null, previousSearch=null;
function lawSearch(){
 const browse=!matches&&!scope;
 const groups=matches?.laws||[];
 const grouped=!scope&&groups.length>1;
 const articles=matches&&!grouped&&matches.total;
 let last='';
 const list=grouped?groups.map(law=>{
   const category=law.match==='related'?t('Related regulations','תקנות בנושא'):law.match==='heading'?t('Also mentioned in a heading','אזכורים בכותרות סעיפים'):t('Matching titles','התאמה לשם החוק או התקנות');
   const header=last===category?'':`<h3 class="groupLabel">${category}</h3>`;
   last=category;
   return header+btn('law:'+law.key,`<span lang="he" dir="rtl">${esc(law.title)}</span><small>${countLabel(law)}</small>${icon('arrow')}`,'hit lawHit');
 }).join(''):articles?matches.items.map(r=>btn('choose:'+r.key,`<span>${provisionTitle(r)}</span>${icon('arrow')}`,'hit')).join(''):'';
 return `<div class="picker stack">
 ${scope?`<div class="spread">${btn('laws',t('Back to legislation','חזרה לחוקים ולתקנות'),'subtle')}<b dir="rtl">${esc(scope.title)}</b></div>`:''}
 <form id="search" class="sheet pad row find">
 <label>${scope?t('Heading or keywords','כותרת או מילות מפתח'):t('Law, regulation or section heading','שם החוק, התקנות או כותרת הסעיף')}<input type="text" name="q" dir="auto" value="${esc(query)}" maxlength="100" placeholder="${scope?'חיפוש בתוך המסמך':'הקלידו שם או חלק ממנו'}"></label>
 <label>${t('Number (optional)','מספר (לא חובה)')}<input type="text" name="section" dir="auto" value="${esc(number)}" maxlength="30" placeholder="${t('Section','סעיף או תקנה')}"></label>
 <button type="submit" class="primary">${t('Search','חיפוש')}</button>
 </form>
 ${browse?btn('browse',t('Browse all laws and regulations','עיון בכל החוקים והתקנות'),'subtle browse'):''}
 ${matches&&!matches.total?`<p class="note" role="status">${t('No matching sections. Try fewer words or clear the number.','לא נמצאו סעיפים מתאימים. נסו פחות מילים או חפשו בלי מספר.')}</p>`:''}
 ${articles?`<div class="spread"><h2 dir="rtl">${scope?t('Choose a provision','בחירת סעיף או תקנה'):esc(groups[0].title)}</h2><small>${offset+1}–${offset+matches.items.length} ${t('of','מתוך')} ${matches.total}</small></div>`:''}
 ${list?`<div class="resultList">${list}</div>`:''}
 ${articles?`<div class="row">${offset?btn('page:'+(offset-20),t('Previous','הקודם')):''}
 ${offset+20<matches.total?btn('page:'+(offset+20),t('Next','הבא')):''}</div>`:''}</div>`;
}
async function searchLaw(start,law=scope){
 const params=new URLSearchParams({q:query,section:number,offset:start});
 if(law)params.set('law',law.key);
 matches=await api('/legal/sections?'+params);
 scope=law;offset=start;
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
function citationFields(d){
 return `<input type="hidden" name="position" value="infer">
 <label>${t('Judgment excerpt (optional if you provide your interpretation)','קטע מפסק הדין (לא חובה אם כתבתם חוות דעת)')}
 <textarea lang="he" name="passage" rows="4" dir="rtl" maxlength="8000">${esc(d.passage||'')}</textarea></label>
 <label>${t('Public link for reference only (optional)','קישור פומבי למראה מקום בלבד (לא חובה)')}
 <input type="text" name="reference" maxlength="800" dir="ltr" placeholder="https://" value="${esc(d.reference||'')}"></label>`;
}
function linkForm(){
 if(!selected)return lawSearch();
 const d=drafts.link,s=selected;
 if(isExample(d)&&!d.passage)return caseReview(d);
 const infer=mode.rulingAI&&(!d.position||d.position==='infer')&&!d.manual;
 const field=(name,label,hint,max)=>`<label>${label}<input dir="auto" required type="text" name="${name}" maxlength="${max}" value="${esc(d[name]||'')}" placeholder="${hint}"></label>`;
 return `<div class="grid">${provisionCard(s)}
 <form class="sheet" id="opinionForm"><div class="pad stack">
 ${infer&&mode.sectionAI?interpretation(d):''}
 <div class="spread rule"><h3>${t('Judgment supporting this interpretation','פסק הדין שעליו מבוססת הפרשנות')}</h3>
 ${mode.sectionAI&&!d.id?btn('detach',t('Continue without a judgment','המשך ללא פסק דין'),'subtle'):''}</div>
 <small>${t('Submitting a judgment sends the citation and opinion to the review team for checking.','בשליחה עם פסק דין, פרטי ההליך וחוות הדעת יועברו יחד לצוות הבדיקה.')}</small>
 <div class="choices">${field('court',t('Court','בית משפט'),t('Supreme Court','בית המשפט העליון'),150)}
 ${field('case',t('Case number','מספר הליך'),t('Proceeding and number','סוג הליך ומספר'),100)}</div>
 <label>${t('Decision date','תאריך ההחלטה')}<input type="date" dir="ltr" name="date" required value="${esc(d.date||'')}" max="${new Date().toISOString().slice(0,10)}"></label>
 ${field('citation',t('Judge and paragraph or page','שופט ופסקה או עמוד'),t('Name, paragraph or page','שם, מספר פסקה או עמוד'),500)}
 ${mode.rulingAI?`<div class="row">${btn('autoRuling',t('Infer from text','הסקה מהטקסט'),infer?'primary':'')}${btn('manualRuling',t('Describe the effect manually','הגדרה ידנית'),infer?'':'primary')}</div>`:''}

 ${infer?(mode.sectionAI?citationFields(d):rulingFields(d))+sharingChoice(d):`${operationFields(d)}
 <label>${t('Your reasoning (required for a citation only)','הנמקה (חובה בקישור ללא בדיקה)')}<textarea dir="auto" name="opinion" rows="3" maxlength="5000">${esc(d.opinion)}</textarea></label>`}</div>
 <div class="sheetEnd spread"><small>${t('Visible to you and reviewers','גלוי לך ולצוות הבדיקה')}</small><button class="primary" type="submit">${icon('lock')} ${infer?t('Send for review and check examples','שליחה לצוות ובדיקת דוגמאות'):t('Submit privately','שליחה פרטית')}</button></div></form></div>`;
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
