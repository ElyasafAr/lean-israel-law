'use strict';
const $=id=>document.getElementById(id), esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const t=(a,b)=>he?b:a;
const icon=k=>`<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${({link:'M15 4h5v5m0-5L10 14M9 5H4v15h15v-5',down:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',pen:'M4 16 17 3l4 4L8 20l-5 1zM14 6l4 4',lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 15v2',folder:'M2 6V4h8l2 3h10v13H2z',arrow:he?'M20 12H4m7-7-7 7 7 7':'M4 12h16m-7-7 7 7-7 7'})[k]}"/></svg>`;
const btn=(act,text,cls='',more='')=>`<button type="button" data-act="${act}" class="${cls}" ${more}>${text}</button>`;
const link=(href,text)=>`<a href="${href}" target="_blank" rel="noopener noreferrer">${text} ${icon('link')}</a>`;
const refs=()=>[
 ['history',t('Barak · ¶1','ברק · פסקה 1'),t('The first sale was in 1976. Seventeen years later, the second buyer checked the register and recorded a cautionary note.','המכירה הראשונה נערכה ב־1976. כעבור 17 שנים הרוכש השני בדק את המרשם ורשם הערת אזהרה.')],
 ['limit',t('Barak · ¶26','ברק · פסקה 26'),t('Failure to record a note does not always defeat the first buyer’s priority. The circumstances matter.','אי־רישום הערה אינו שולל תמיד את עדיפות הרוכש הראשון. יש לבחון את הנסיבות.')],
 ['application',t('Barak · ¶27','ברק · פסקה 27'),t('Barak connects the omission to the second buyer’s predicament. He denies enforcement against that buyer and preserves a damages claim against the seller.','ברק קושר את המחדל לפגיעה ברוכש השני. הוא שולל אכיפה כלפיו ושומר על האפשרות לתבוע פיצויים מהמוכר.')],
 ['separate',t('Strasberg-Cohen · ¶8','שטרסברג־כהן · פסקה 8'),t('She stresses exceptional circumstances and distinguishes mere omission from bad faith.','השופטת מדגישה את חריגות הנסיבות ומבחינה בין עצם המחדל לבין חוסר תום לב.')],
 ['order',t('Final order · 5 Feb 2003','הכרעה · 5.2.2003'),t('The panel unanimously dismissed the appeal. Check agreement on the reasons separately.','הערעור נדחה פה אחד. יש לבדוק בנפרד את מידת ההסכמה על ההנמקה.')]

];
const pinIds=['Barak 1','Barak 26','Barak 27','Strasberg-Cohen 8','Order'];
const url=new URL(location.href), staff=url.pathname==='/legal/review';
let he=url.searchParams.get('lang')!=='en', track=['judgment','link','opinion'].includes(url.searchParams.get('track'))?url.searchParams.get('track'):'statute';
let focused='',data,mode,view=staff?'login':'form',items=[],cursor='',token='',busy=false,notice='';
const empty=()=>({opinion:'',position:'',citation:'',pins:[]});
const drafts={opinion:empty(),statute:empty(),judgment:empty(),link:empty()};
const options=()=>({
 statute:{accurate:t('Accurate in scope','מדויק בגבולותיו'),omission:t('Missing a condition','חסר תנאי'),overreach:t('Goes too far','מסקנה רחבה מדי'),uncertain:t('Needs clarification','נדרשת הבהרה')},
 judgment:{separate:t('Separate remedy test','לבחון אכיפה בנפרד'),qualify:t('Qualify the rule','לסייג את הכלל'),unchanged:t('No change','ללא שינוי'),uncertain:t('Other or uncertain','אחר או לא ברור')}
});
const states=()=>({pending:t('Awaiting review','ממתין לבדיקה'),clarify:t('Clarification requested','התבקשה הבהרה'),retain:t('Keep the existing rule','השארת הכלל הקיים'),model_review:t('Referred for model review','הועבר לבדיקת המודל')});
const names=pins=>pins.map(p=>refs()[pinIds.indexOf(p)][1]).join(' · ');
function problem(text){$('error').hidden=!text;$('error').textContent=text;if(text)$('error').scrollIntoView({block:'nearest'});}
async function api(path,body){
 const headers={};
 if(token)headers.Authorization='Bearer '+token;
 if(body)headers['Content-Type']='application/json';
 const r=await draftLock.request(path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined});
 if(!r.ok)throw Object.assign(Error(({409:t('This version has changed. Reload before editing.','הגרסה השתנתה. יש לרענן את הדף לפני עריכה.'),401:t('Check your access or enable cookies.','בדקו את הגישה או אפשרו עוגיות.'),403:t('Reviewer access required.','נדרשת הרשאת בדיקה.'),429:t('Please try again later.','נא לנסות שוב מאוחר יותר.')})[r.status]||t('Request failed. Your text is still here.','הפעולה נכשלה. הטקסט נשמר בדף.')),{status:r.status});
 return r.json();
}
function baseline(){
 return `<div class="stack tight"><span class="label">${icon('book')} ${t('What the current model checks','מה בודק המודל הקיים')}</span>
 <p class="big">${t('The second buyer has priority if they gave consideration, acted in good faith and completed registration while still in good faith.','לרוכש השני יש עדיפות אם פעל בתום לב ובתמורה והשלים את הרישום בעודו בתום לב.')}</p>
 <p>${t('The draft tests this route only. When a condition fails, it leaves the first buyer’s right to enforcement open.','הטיוטה בודקת רק את המסלול הזה. אם תנאי אינו מתקיים, שאלת זכותו של הרוכש הראשון לאכיפה נשארת פתוחה.')}</p>
 <details><summary>${t('Assumptions and exclusions','הנחות וחריגים')}</summary>
 <p>${t('Assume valid competing commitments by one seller, the second before registration of the first. Good faith and consideration are inputs. The draft excludes pre-1970 undertakings, §80 cases and certain unapproved designated-land transactions. It does not assess the first buyer’s conduct.','מניחים שתי התחייבויות נוגדות תקפות של אותו מוכר, השנייה לפני רישום הראשונה. תום הלב והתמורה נתונים מראש. הטיוטה מחריגה התחייבויות מלפני 1970, מקרים לפי סעיף 80 ועסקאות מסוימות במקרקעי ייעוד ללא אישור. התנהגות הרוכש הראשון אינה נבחנת.')}</p>
 ${link('https://github.com/matanpaul/lean-israel-law/blob/c3bf3cb2d7ed765884fb4f5cfdf91d04f767c19f/contributions/drafts/R2962156L47.json',t('Original draft','הטיוטה המקורית'))}</details></div>`;
}
function sources(){
 const court=track==='judgment';
 const law=`<div class="stack tight"><div class="spread"><h3>${t('Land Law §9 · Conflicting transactions','סעיף 9 לחוק המקרקעין · עסקאות נוגדות')}</h3>${link(data.sourceUrl,t('Hebrew source','מקור הסעיף'))}</div>
 <blockquote lang="he" dir="rtl">${esc(data.quote)}.</blockquote>
 ${he?'':`<p>Working summary. The first buyer has priority, subject to an exception for a second buyer who gives consideration, acts in good faith and registers while still in good faith.</p>`}
 <small>${t('Unofficial project edition. Check applicability to the transaction dates.','נוסח לא רשמי של המיזם. יש לבדוק תחולה במועדי העסקאות.')}</small></div>`;
 const judgment=`<div class="rule stack tight"><div class="spread"><h3>${t('Gantz · CA 2643/97','גנז · ע״א 2643/97')}</h3>${link(data.judgmentUrl,t('Read judgment · HE','לקריאת פסק הדין'))}</div>
 <p>${t('Supreme Court · 5 February 2003','בית המשפט העליון · 5 בפברואר 2003')}</p>
 <p class="big">${t('The first buyer filed no cautionary note for 17 years. The second checked the register and filed a note. The appeal was dismissed unanimously.','הרוכש הראשון לא רשם הערת אזהרה במשך 17 שנה. הרוכש השני בדק את המרשם ורשם הערה. הערעור נדחה פה אחד.')}</p>
 <small>${t('AI summaries. Check each judge’s reasons in the linked copy.','תקצירי בינה מלאכותית. יש לאמת את נימוקי השופטים בנוסח המקושר.')}</small>
 ${refs().slice(1,4).map(([,title,text])=>`<details><summary>${title}</summary><p>${text}</p></details>`).join('')}</div>`;
 return `<section class="sheet pad stack">${court?baseline()+judgment+`<details class="rule"><summary>${t('Read §9','לקריאת סעיף 9')}</summary>${law}</details>`:law+'<div class="rule">'+baseline()+'</div>'}</section>`;
}
let judgmentURL='';
document.addEventListener('input',e=>{
 if(e.target.matches('#judgmentURL input'))problem('');
});
function importForm(){
 return `<form id="judgmentURL" class="picker sheet pad stack"><div class="stack tight">
 <h2>${t('Start with a judgment link','התחילו מקישור לפסק דין')}</h2>
 <p>${t('We’ll find relevant passages and suggest which provisions and duties to review.','נאתר קטעים רלוונטיים ונציע אילו סעיפים וחובות כדאי לבדוק.')}</p>
 <p id="judgmentSource">${t('Only direct public judgment links from <b>bagats.org.il</b> are supported for now. For other sources, choose a provision below and paste the passage.','כרגע אפשר להדביק קישורים ישירים לפסקי דין פומביים מאתר <b dir="ltr">bagats.org.il</b> בלבד. למקור אחר, בחרו סעיף למטה והדביקו את הקטע הרלוונטי.')}</p></div>
 <div class="row"><label>${t('Judgment URL','קישור לפסק הדין')}<input type="url" name="url" required dir="ltr" aria-describedby="judgmentSource" maxlength="800" placeholder="https://bagats.org.il/judgments/…" value="${esc(judgmentURL)}" autocomplete="off"></label>
 <button type="submit" class="primary">${t('Analyze judgment','ניתוח פסק הדין')} ${icon('arrow')}</button></div>
 <div class="spread"><small class="privacy">${icon('lock')}${t('Only you see the draft until you confirm.','הטיוטה נשארת פרטית עד לאישור שלכם.')}</small>
 <small>${link('https://github.com/matanpaul/lean-israel-law/issues/new?title=Judgment%20source%20request',t('Suggest another source on GitHub (public)','הציעו מקור נוסף ב־GitHub (פומבי)'))}</small></div>
 <span role="status" hidden>${t('Reading the judgment and locating references…','קוראים את פסק הדין ומאתרים הפניות…')}</span></form>`;
}

function importedSource(r){
 if(!r.imported)return '';
 const parts=r.passage.split('\n');
 return `<section class="note stack tight">
 <div class="spread"><b>${t('Passages selected from the judgment','קטעים שאותרו בפסק הדין')}</b>
 ${link(esc(r.reference)+'#raw-judgment-text',t('Open full judgment','לקריאת פסק הדין המלא'))}</div>
 <details><summary>${t('Review the selected passages','בדיקת הקטעים שנבחרו')} · ${esc(r.citation)}</summary>
 ${parts.map((x,i)=>`<div dir="rtl" class="entry">${r.imported.paragraphs[i]?`<b>¶${esc(r.imported.paragraphs[i])}</b> `:''}${esc(x)}</div>`).join('')}</details>
 <small>${t('Check the source and any missing context before confirming. You can edit the excerpt or the proposed relationship.','לפני האישור בדקו את המקור ואת ההקשר. אפשר לערוך את הקטעים או לתקן את הקשר לסעיפים.')}</small></section>`;
}

async function startImport(f,fd){
 const status=f.querySelector('[role=status]');
 status.hidden=false;
 try{
   if(mode.public)await api('/session',{});
   const saved=await api('/opinions/from-link',{reference:fd.get('url').trim(),language:he?'he':'en'});
   autosave.clear();
   items=[saved];view='list';focused=saved.id;notice='';cursor='';filterSection='';judgmentURL='';
 }catch(err){
   const messages={
     400:t('Use a direct public Bagats judgment URL without query parameters. For other sources, paste the text after choosing a section.','נדרש קישור ישיר לפסק דין פומבי באתר בג״ץ AI ללא פרמטרים. למקורות אחרים בחרו סעיף והדביקו את הטקסט.'),
     422:t('The judgment or an encoded provision could not be identified reliably. Choose a section and paste the passage below.','לא ניתן לזהות בביטחון את פסק הדין או סעיף מקודד. בחרו סעיף והדביקו את הקטע הרלוונטי.'),
     502:t('The source did not respond. Retry or choose a section and paste the passage.','המקור לא זמין כרגע. נסו שוב או בחרו סעיף והדביקו את הקטע.')
   };
   throw messages[err.status]?Error(messages[err.status]):err;
 }finally{status.hidden=true}
}

function form(){
 if(mode.sectionAI&&['link','opinion'].includes(track)&&!selected&&!matches&&!scope){
   return importForm()+`<h2 class="picker manualHeading">${t('Or choose a provision','או בחרו סעיף')}</h2>`+lawSearch();
 }
 if(track==='opinion')return selected?opinionForm():lawSearch();
 if(track==='link')return discoveryPage?discoveryView():courtMenu()+linkForm();
 const court=track==='judgment', d=drafts[track];
 if(court&&mode.gantzAI&&aiInput)return courtMenu()+aiForm(d);
 const q=court?t('How should Gantz affect the model?','כיצד פסק דין גנז צריך להשפיע על המודל?'):t('Does the model capture §9 correctly?','האם המודל משקף נכון את סעיף 9?');
 const help=court?t('If the second buyer recorded only a cautionary note, what can we conclude about enforcement by the first buyer?','אם הרוכש השני רשם רק הערת אזהרה, מה ניתן להסיק על זכות הרוכש הראשון לאכיפה?'):t('Focus on the statutory conditions for the second buyer’s priority. You can address case law separately.','התמקדו בתנאים הקבועים בחוק לעדיפות הרוכש השני. אפשר להתייחס לפסיקה בנפרד.');
 return (court?courtMenu():"")+`<div class="grid">${sources()}<form id="opinionForm" class="sheet"><div class="pad stack">
 <div class="stack tight"><span class="label">${icon('pen')} ${d.id?t('Revise opinion','עדכון חוות דעת'):t('Your legal opinion','חוות הדעת שלך')}</span><h2>${q}</h2><p>${help}</p></div>
 <fieldset><legend>${t('Your view','עמדתך')}</legend><div class="choices">${Object.entries(options()[track]).map(([k,v])=>`<label class="item"><input type="radio" name="position" value="${k}" required ${k===d.position?'checked':''}>${v}</label>`).join('')}</div></fieldset>
 ${court?`<small>${t('Choose Separate remedy test for seven checked examples immediately. Other views go to review.','בבחירה בבדיקת אכיפה נפרדת יוצגו מיד שבע דוגמאות שנבדקו. עמדות אחרות יועברו לבדיקה.')}</small>`:operationFields(d,true)}
 <label>${t('Explain in your own words','הסבר במילים שלך')}<textarea dir="auto" name="opinion" required rows="5" maxlength="5000" placeholder="${court?t('Which facts or reasons matter? Where would you draw the line?','אילו עובדות או נימוקים חשובים? היכן עובר הגבול?'):t('What is correct, missing or too broad? An example helps.','מה מדויק, חסר או רחב מדי? אפשר לתת דוגמה.')}">${esc(d.opinion)}</textarea></label>
 ${court?`<fieldset><legend>${t('Supporting passages (optional)','פסקאות תומכות (לא חובה)')}</legend><div class="row">${refs().map(([,title],i)=>`<label class="item"><input type="checkbox" name="pins" value="${pinIds[i]}" ${d.pins.includes(pinIds[i])?'checked':''}>${title}</label>`).join('')}</div></fieldset>`:''}
 <label>${t('Additional authority or pinpoint (optional)','אסמכתה נוספת או מראה מקום (לא חובה)')}<input type="text" name="citation" maxlength="500" dir="auto" value="${esc(d.citation)}"></label>
 <small>${t('The project review team can read your opinion. Omit client details and confidential information. Nothing is posted publicly.','צוות הבדיקה של המיזם יוכל לקרוא את חוות הדעת. אין לכלול פרטי לקוחות או מידע חסוי. התוכן אינו מתפרסם בציבור.')}</small>
 </div><div class="sheetEnd spread"><small>${court?t('Attached · §9 + Gantz','מצורפים · סעיף 9 וגנז'):t('Attached · §9 + current draft','מצורפים · סעיף 9 והטיוטה')}</small><button class="primary" type="submit">${d.id?t('Update opinion','עדכון חוות הדעת'):t('Submit privately','שליחה פרטית')} ${icon('lock')}</button></div></form></div>`;
}
function draftReview(r){
 if(r.confirmation)return `<div class="note">${t('Confirmed by contributor','התורם אישר התאמה')}</div>`;
 if(staff||r.feedback||r.stale)return '';
 const m=r.comparison;
 const privacy=`<small class="privacy">${icon('lock')} ${t('Private draft · Only you can see it.','טיוטה פרטית · רק אתם רואים אותה.')}</small>`;
 if(!m)return privacy;
 const send=m.noteOnly||m.linksOnly?t('Send for review without examples','שליחה לבדיקה ללא דוגמאות'):t('Confirm and send for review','אישור ושליחה לבדיקה');
 const edit=r.scope?t('Edit original text','עריכת הטקסט המקורי'):m.noteOnly?t('Edit draft','עריכת הטיוטה'):t('Correct and check again','תיקון ובדיקה חוזרת');
 return `<form class="stack" data-effects="${r.id}">${privacy}
 <div class="row"><button type="submit" class="primary" value="match">${send}</button>${btn('edit:'+r.id,edit)}</div></form>`;
}
function card(r){
 const section=r.track==='opinion',linked=r.track==='link', generic=linked||section||r.operation;
 const heading=linked||section?esc(r.title)+' · '+provision(r):r.track==='judgment'?t('Gantz · §9','גנז · סעיף 9'):t('Land Law §9','חוק המקרקעין · סעיף 9');
 const inferred=r.position==='infer', ai=r.position==='translate';
 const status=r.scope&&r.clarification&&!r.stale?t('Check connections','נדרשת בדיקת הקשר'):r.stale?t('Check again','נדרשת בדיקה חוזרת'):(ai||inferred)&&r.state==='checking'?t('Preparing examples…','הדוגמאות בהכנה…'):r.state==='checking'?t('Checking examples in Lean…','בדיקת דוגמאות ב־Lean…'):
 r.state==='unchecked'?t('Check unavailable · revise to retry','הבדיקה לא הושלמה · אפשר לעדכן ולנסות שוב'):
 (linked||section)&&r.confirmation?t('Sent for review','נשלח לבדיקה'):
 r.comparison?.noteOnly?t('Preview','תצוגה מקדימה'):r.linksOnly&&!r.confirmation?t('Review proposed links','בדיקת קשרים מוצעים'):r.confirmation?t('Response received','התקבלה תשובה'):r.comparison?t('Examples ready','הדוגמאות מוכנות'):states()[r.state];
 return `<article class="sheet pad stack"><div class="spread"><h3>${heading}${staff?` · <bdi>${esc(r.id.slice(0,8))}</bdi>`:''}</h3><span class="badge">${status}</span></div>
 <div><b>${section||(inferred&&r.opinion)?t('Your interpretation','הפרשנות שלך'):inferred?t('AI interpretation of the ruling','ניתוח הפסיקה בעזרת בינה מלאכותית'):ai?t('Hebrew opinion · Gantz','חוות דעת בעברית · גנז'):linked?operations()[r.position]:options()[r.track][r.position]}</b><div class="entry" dir="auto">${esc(r.opinion)}</div></div>
 <small>${linked?`${esc(r.court)} · <bdi>${esc(r.case)}</bdi> · ${esc(r.date)} · `:''}${new Date(r.updated*1000).toLocaleDateString(he?'he-IL':'en-GB')} · v${r.version}</small>
 ${linked?`<div class="row">${link('/legal?track=link&amp;lang='+(he?'he':'en')+'&amp;section='+r.target,t('Open section','לפתיחת הסעיף'))}${btn('related:'+r.target,staff?t('Rulings on this section','פסיקה על הסעיף'):t('My rulings on this section','הפסיקה שלי על סעיף זה'),'subtle')}</div>`:''}
 ${importedSource(r)}
 ${r.pins.length?`<p>${names(r.pins)}</p>`:''}${r.citation&&!r.imported?`<div dir="auto" class="entry">${esc(r.citation)}</div>`:''}
 ${r.feedback?`<div class="note"><b>${t('Reviewer feedback','תגובת צוות הבדיקה')}</b><div class="entry" dir="auto">${esc(r.feedback)}</div></div>`:''}
 ${generic&&!r.comparison&&r.condition?`<div dir="auto">${esc(r.condition)} ${esc(r.consequence||'')}</div>`:''}
 ${scopePanel(r)}
 ${treatmentPanel(r)}
 ${(r.relations||r.scope&&r.clarification)&&!r.stale?correctedResults(r):r.comparison&&(r.linksOnly||r.courtTarget)?earlierResults(r):r.parent&&r.comparison&&!r.stale?rollingResults(r):inferred?rulingResults(r):ai?aiResults(r):generic&&!r.stale?layerResults(r):effects(r)}
 ${(section||linked)?draftReview(r):''}
 ${staff?`<details><summary>${t('Review this opinion','בדיקת חוות הדעת')}</summary>
 <form class="stack" data-review="${r.id}"><small><bdi>${esc(r.source.split(":")[0])} · ${esc(r.draft.slice(0,10))}</bdi> · ${linked||section||!data?'':link(data.sourceUrl,t('Source','מקור'))} ${!linked&&data&&r.case?link(data.judgmentUrl,t('Judgment','פסק דין')):''}</small>
 <label>${t('Next step','הצעד הבא')}<select name="action" required><option value="">—</option>${Object.entries(states()).slice(1).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
 <label>${t('Feedback visible to the contributor','משוב שיוצג לתורם')}<textarea name="feedback" required maxlength="3000" dir="auto" rows="3" placeholder="${t('Explain the decision. For model review, identify a fact to vary and an expected result.','נמקו את ההחלטה. לבדיקת המודל ציינו עובדה לשינוי ותוצאה צפויה.')}"></textarea></label>
 <button type="submit" class="primary">${t('Record feedback','שמירת המשוב')}</button></form></details>`:
 `<div class="row">${(ai||inferred||linked)&&r.comparison&&!r.confirmation?'':btn('edit:'+r.id,r.scope?t('Edit original text','עריכת הטקסט המקורי'):(ai||inferred)?t('Revise and check again','עדכון ובדיקה חוזרת'):t('Revise','עדכון'))}${btn('withdraw:'+r.id,t('Withdraw','משיכה'),'subtle')}</div>`}</article>`;
}
function inbox(){
 return `<div class="stack">${notice?`<div class="note">${notice}</div>`:''}
 ${staff&&mode.series?link('/legal/series?staff=1&amp;lang='+(he?'he':'en'),t('Gantz series responses','תגובות לסדרת גנז')):''}
 <div class="spread"><h2>${staff?t('Private review queue','תור בדיקה פרטי'):t('My opinions','חוות הדעת שלי')}</h2>${btn('list',t('Refresh','רענון'))}</div>
 <p>${staff?t('Check citations and later treatment before referring a question. Referrals do not change a rule.','בדקו אסמכתאות ופסיקה מאוחרת לפני הפניה. הפניה אינה משנה את הכלל.'):t('Return here in the same browser for feedback. Editing replaces the previous version. Send the revised draft when ready.','חזרו לכאן באותו דפדפן לצפייה במשוב. עדכון מחליף את הגרסה הקודמת. שלחו את הטיוטה המתוקנת כשתהיה מוכנה.')}</p>
 ${filterSection?`<div class="note spread"><bdi>${t('Case law','פסיקה')} · ${esc(filterSection)}</bdi>${btn('all',t('All opinions','כל חוות הדעת'))}</div>`:''}
 ${items.length?items.map(card).join(''):`<p>${t('No opinions yet.','אין עדיין חוות דעת.')}</p>`}
 ${cursor?btn('more',t('Load more','לטעון עוד')):''}${staff?'':btn('form',t('Return to review','חזרה לבדיקה'))}</div>`;
}
let poll;
function workspaceHeading(){
 const legacy=track==='statute'||track==='judgment';
 if(view!=='form'){
   if(focused){
     const r=items.find(x=>x.id===focused);
     const title=r?.confirmation?t('Your submission','ההגשה שלך'):r?.scope&&!r.comparison?t('Check the affected provisions','בדיקת הקשר לסעיפים'):r?.linksOnly||r?.position==='note'?t('Review the citation','בדיקת האסמכתה'):t('Check your examples','בדיקת הדוגמאות');
     return `<div class="spread"><h1>${title}</h1>${btn('change',t('Choose another section','בחירת סעיף אחר'),'subtle')}</div>`;
   }
   return `<h1>${staff?t('Review workspace','מרחב הבדיקה'):t('Your contributions','ההגשות שלך')}</h1>`;
 }
 if(legacy)return `<h1>${t('Competing land transactions','עסקאות נוגדות במקרקעין')}</h1><p>${t('Land Law, 1969 · Section 9','חוק המקרקעין, תשכ״ט–1969 · סעיף 9')}</p>`;
 if(selected){
   return `<div class="spread"><div class="provisionTitle"><div lang="he" dir="rtl">${esc(selected.title)}</div>
   <h1>${provisionTitle(selected)}</h1></div>
   ${mode.sectionAI&&!drafts[track].id?btn('byLink',t('Find provisions from a judgment URL','איתור סעיפים מקישור לפסק דין'),'subtle'):''}
   ${drafts[track].id?'':btn('change',t('Change section',regulation(selected)?'החלפת תקנה':'החלפת סעיף'))}</div>`;
 }
 if(mode.sectionAI&&!matches&&!scope)return `<div class="picker"><h1>${t('Review a judgment or a law','בדיקת פסק דין או סעיף חוק')}</h1></div>`;
 return `<div class="picker"><h1>${track==='link'?t('Which section does the judgment address?','לאיזה סעיף מתייחס פסק הדין?'):t('Which section would you like to interpret?','על איזה סעיף תרצו לחוות דעה?')}</h1>
 <p>${track==='link'?t('Select a provision to attach a judgment and explain its effect.','בחרו סעיף כדי לצרף אליו פסק דין ולהסביר את השפעתו.'):t('Find a law or regulation, choose a provision and test your interpretation with examples.','חפשו חוק או תקנות, בחרו סעיף ובדקו את הפרשנות שלכם בעזרת דוגמאות.')}</p></div>`;
}
// Only editable values. Never persist a review credential, AI output, or permission to share.
const editKeys=['opinion','position','citation','condition','consequence','passage','reference','case','court','date','operation'];
function editorState(){
 sync();
 const writing={};
 for(const [kind,d] of Object.entries(drafts)){
  const values=Object.fromEntries(editKeys.filter(k=>typeof d[k]==='string').map(k=>[k,d[k]]));
  writing[kind]={...values,pins:d.pins||[],manual:!!d.manual,id:d.id,version:d.version};
 }
 const changes=[];
 for(const f of document.querySelectorAll('form[data-relations],form[data-effects]')){
  const id=f.dataset.relations||f.dataset.effects;
  const item=items.find(r=>r.id===id);
  if(!item)continue;
  if(f.dataset.changed){
   const rows=[...f.querySelectorAll('[data-target]')].map(row=>({
    target:row.dataset.target,source:row.dataset.source,draft:row.dataset.draft,
    effect:row.querySelector('select').value,condition:row.querySelector('[name=condition]').value,
    result:row.querySelector('[name=result]').value
   }));
   changes.push({id,version:item.version,rows});
  }
  if(f.elements.why?.value)changes.push({id,version:item.version,why:f.elements.why.value});
 }
 return {editor:'legal',label:selected?.title||items.find(r=>r.id===focused)?.title||'',ai:aiInput,view,track,section:selected?.target||'',writing,judgmentURL,focused,filterSection,changes};
}
let resumeChanges;
async function restoreEditor(saved){
 if(saved.track!==track||saved.section!==(selected?.target||''))throw Error(t('Reopen the original section to resume.','פתחו מחדש את הסעיף המקורי כדי להמשיך.'));
 for(const kind of Object.keys(drafts)){
  const d=saved.writing[kind];
  if(!d)continue;
  const next=empty();
  for(const key of editKeys)if(typeof d[key]==='string')next[key]=d[key];
  next.pins=pinIds.filter(pin=>d.pins?.includes(pin));
  next.manual=d.manual===true;
  if(/^[a-f0-9]{32}$/.test(d.id)&&Number.isSafeInteger(d.version)){
   next.id=d.id;next.version=d.version;
  }
  drafts[kind]=next;
 }
 judgmentURL=saved.judgmentURL||'';
 if(saved.view==='list'){
  filterSection=saved.filterSection||'';
  await list();
  const ids=[saved.focused,...saved.changes.map(change=>change.id)].filter(Boolean);
  while(cursor&&ids.some(id=>!items.some(r=>r.id===id)))await list(true);
  focused=saved.focused||'';
  for(const change of saved.changes){
   for(const row of change.rows||[]){
    // Fetch the provision again, never rebuild markup from stored HTML.
    if(!items.find(r=>r.id===change.id)?.scope?.items.some(x=>x.target===row.target)){
     row.section=await fetchSection(row.target);
    }
   }
  }
  resumeChanges=saved.changes;
 }
}
function restoreCorrections(changes){
 for(const change of changes){
  const item=items.find(r=>r.id===change.id);
  const form=[...document.forms].find(f=>(change.rows?f.dataset.relations:f.dataset.effects)===change.id&&
   (change.rows||f.elements.why));
  if(!form||item?.version!==change.version){
   problem(t('This review changed. Your earlier edits are shown separately.','הבדיקה השתנתה. השינויים הקודמים מוצגים בנפרד.'));
   const copy=document.createElement('textarea');
   copy.readOnly=true;
   copy.value=change.why||change.rows.map(r=>[r.target,r.effect,r.condition,r.result].join(' ')).join('\n');
   $('panel').prepend(copy);
   continue;
  }
  if(!change.rows){form.elements.why.value=change.why;continue}
  form.closest('details').open=true;
  form.dataset.changed='true';
  for(const data of change.rows){
   let row=[...form.querySelectorAll('[data-target]')].find(r=>r.dataset.target===data.target);
   if(!row&&data.section){
    const parent=form.querySelector('[data-provisions]');
    parent.insertAdjacentHTML('beforeend',provisionRow(data.section,{},false,true));
    row=parent.lastElementChild;
    row.dataset.added='true';
   }
   if(!row)continue;
   if(row.dataset.source!==data.source||row.dataset.draft!==data.draft){
    form.querySelector('[type=submit]').disabled=true;
    problem(t('Provision changed. Copy your edits and recheck the current provision.','הסעיף השתנה. העתיקו את השינויים ובדקו את הנוסח העדכני.'));
   }
   for(const k of ['effect','condition','result'])row.querySelector('[name='+k+']').value=data[k];
   row.querySelector('select').dispatchEvent(new Event('change',{bubbles:true}));
  }
 }
}

function render(){
 clearTimeout(poll);
 document.documentElement.lang=he?'he':'en';document.documentElement.dir=he?'rtl':'ltr';
 draftLock.language();
 const editing=view==='form',legacy=editing&&(track==='statute'||track==='judgment');
 const mine=editing||focused;
 $('actions').innerHTML=(staff?(token?btn('logout',t('Sign out','יציאה')):''):btn(mine?'list':'form',mine?t('My opinions','חוות הדעת שלי'):t('Write an opinion','כתיבת חוות דעת')))+btn('lang',he?'English':'עברית','subtle');
 $('intro').innerHTML=workspaceHeading();
 $('steps').hidden=!legacy;
 $('steps').innerHTML=legacy?btn('statute',t('Review the draft','בדיקת הטיוטה'),'',track==='statute'?'aria-current="page"':'')+btn('manual',t('Gantz','הלכת גנז'),'',track==='judgment'?'aria-current="page"':''):'';
 const result=focused&&items.find(r=>r.id===focused);
 $('panel').innerHTML=editing?(legacy?invitation():'')+form():view==='login'?`<form id="login" class="sheet pad stack"><label>${t('Reviewer key','מפתח בודק')}<input type="password" name="key" required autocomplete="off"></label><button type="submit" class="primary">${t('Open queue','פתיחת התור')}</button></form>`:result?`<div class="stack">${notice?`<div class="note">${notice}</div>`:''}${card(result)}</div>`:inbox();
 if(editing&&mode.sectionAI&&track==='link'&&document.querySelector('#opinionForm [name=passage]')){
   const switcher=document.querySelector('[data-act=manualRuling]')?.closest('.row');
   if(switcher){
     switcher.className='note';
     switcher.textContent=t('We’ll suggest affected provisions from your text. You can correct each relationship before sending.','נציע סעיפים לפי הטקסט שצירפתם. תוכלו לתקן את הקשר לכל סעיף לפני השליחה.');
   }
 }
 $('foot').classList.toggle('picker',editing&&!selected&&!legacy);
 toggleInputs();
 if(view==='list'&&!staff&&items.some(r=>r.state==='checking'))poll=setTimeout(refreshChecks,2200);
 $('foot').innerHTML=`<span>${mode.preview?t('Saved on this computer only.','נשמר במחשב זה בלבד.'):t('Private project workspace','מרחב פרטי של המיזם')}</span>${staff?'':t('Opinions go to human review before any change.','כל חוות דעת עוברת בדיקה אנושית לפני שינוי.') }`;
 if(track==='judgment'&&mode.gantzAI)url.searchParams.set('input',aiInput?'ai':'manual');else url.searchParams.delete('input');
 url.searchParams.set('lang',he?'he':'en');url.searchParams.set('track',track);if(['link','opinion'].includes(track)&&selected)url.searchParams.set('section',selected.target);else url.searchParams.delete('section');
 if(view==='form'&&track==='link'&&isExample(drafts.link))url.searchParams.set('follow','1405');else url.searchParams.delete('follow');
 url.searchParams.delete('discover');url.searchParams.delete('cites');
 if(discoveryPage&&track==='link'&&view==='form'){
   url.searchParams.set('discover','1');
   if(discoveryPage.cited)url.searchParams.set('cites',discoveryPage.cited);
 }
 // Only public picker state belongs in browser history. Never persist draft text here.
 const state=editing&&!legacy&&!discoveryPage?{picker:true,track,scope,query,number,matches,offset,previousSearch,selected}:null;
 history.replaceState(autosave.slot?{...state,editSlot:autosave.slot}:state,'',url);
 if(resumeChanges){restoreCorrections(resumeChanges);resumeChanges=null}
}


window.addEventListener('popstate',event=>{
 if(staff||!mode||mode.draftLock==='locked')return;
 sync();
 if(busy||dirty()&&!confirm(t('Discard the unsent draft?','למחוק את הטיוטה שטרם נשלחה?'))){
   history.pushState(null,'',url);return;
 }
 const state=event.state;
 if(!state?.picker){location.reload();return}
 ({track,scope,query,number,matches,offset,previousSearch,selected}=state);
 drafts.link=empty();drafts.opinion=empty();
 focused='';view='form';discoveryPage=null;notice='';problem('');render();
});
async function refreshChecks(){
 if(view!=='list'||staff)return;
 if(busy||document.querySelector('textarea:focus,[data-relations][data-changed]')||[...document.querySelectorAll('[name=why]')].some(x=>x.value)){
   poll=setTimeout(refreshChecks,2500);return;
 }
 try{
   const result=await api('/opinions'+(filterSection?'?section='+filterSection:''));
   if(view!=='list'||busy||document.querySelector('textarea:focus,[data-relations][data-changed]')||[...document.querySelectorAll('[name=why]')].some(x=>x.value)){poll=setTimeout(refreshChecks,2500);return}
   const fresh=new Map(result.items.map(r=>[r.id,r]));
   let changed=false;
   items=items.map(r=>{
     const next=fresh.get(r.id);
     if(r.state==='checking'&&next&&next.version!==r.version){changed=true;return next}
     return r;
   });
   if(changed){notice='';render()}
   else if(items.some(r=>r.state==='checking'&&fresh.has(r.id)))poll=setTimeout(refreshChecks,2500);
 }catch{problem(t('Refresh to see the check result.','יש לרענן לצפייה בתוצאות הבדיקה.'))}
}
function sync(){
 if($('judgmentURL'))judgmentURL=$('judgmentURL').elements.url.value;
 const search=$('search');
 if(search){query=search.elements.q.value;number=search.elements.section.value}
 const f=$('opinionForm');if(!f)return;
 const fd=new FormData(f);
 if(f.elements.sharePassage)drafts[track].sharePassage=fd.has('sharePassage');
 for(const key of ['condition','consequence','passage','reference','case','court','date','operation'])if(fd.has(key))drafts[track][key]=fd.get(key);
 Object.assign(drafts[track],{opinion:fd.get('opinion'),position:fd.get('position')||'',citation:fd.get('citation'),pins:fd.getAll('pins')});
}
function dirty(){return [...document.querySelectorAll('[name=why],[name=feedback]')].some(e=>e.value.trim())||Object.values(drafts).some(d=>isExample(d)&&!d.id?d.opinion!==data.chain.example.opinion:d.passage||d.reference||d.opinion||(d.position&&!['translate','infer'].includes(d.position))||d.citation||d.pins.length||d.condition||d.consequence||d.court||d.case||d.date)}
window.addEventListener('beforeunload',e=>{if(draftLock.leaving||autosave.saved)return;sync();if(dirty()){e.preventDefault();e.returnValue='';}});
async function list(more=false){
 focused='';
 const path=staff?'/opinions/inbox':'/opinions';
 const params=new URLSearchParams();
 if(filterSection)params.set('section',filterSection);
 if(more)params.set('before',cursor);
 const r=!staff&&mode.public&&!(await api('/mode')).session?{items:[],next:''}:await api(path+'?'+params);
 items=more?items.concat(r.items):r.items;cursor=r.next;view='list';
}
async function run(fn){
 if(busy)return;busy=true;problem('');sync();
 const controls=[...document.querySelectorAll('button,textarea,select,input')];
 controls.forEach(e=>e.disabled=true);
 try{await fn();if(!staff&&mode.draftLock==='locked')return;
  render();window.scrollTo(0,0);
  if(resuming){resuming=false;autosave.position()}
  else if(autosave.editing)autosave.save();}
 catch(e){if(view==='login')token='';problem(e instanceof TypeError?t('Connection interrupted. Check My opinions before retrying.','החיבור נקטע. בדקו את חוות הדעת שלי לפני ניסיון נוסף.'):e.message)}
 finally{busy=false;controls.forEach(e=>e.disabled=false)}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]');if(!b)return;
 const [a,id]=b.dataset.act.split(':'),r=items.find(x=>x.id===id);
 if(document.querySelector('[data-relations][data-changed]')&&
    !confirm(t('Discard unchecked changes to the relationships?','למחוק את תיקוני הקשר שטרם נבדקו?')))return;
 if([...document.querySelectorAll('[name=why],[name=feedback]')].some(el=>el.value.trim())&&
    !confirm(t('Discard unsent feedback on this page?','למחוק משוב שטרם נשלח בעמוד הזה?')))return;
 if((a==='change'||a==='byLink')&&view==='form'){
   sync();
   if(dirty()&&!confirm(t('Discard this draft?','למחוק את הטיוטה לסעיף זה?')))return;
 }
 if(a==='withdraw'&&!confirm(t('Delete this opinion and feedback from the active queue?','למחוק את חוות הדעת והמשוב מתור הבדיקה?')))return;
 run(async()=>{
   if(a==='lang'){he=!he;notice='';return}
   notice='';
   if(a==='statute'||a==='link'){
     if(!data&&a==='statute')throw Error(t('The §9 question needs updating.','השאלה על סעיף 9 טעונה עדכון.'));
     track=a;
   }
   if(a==='attach'||a==='detach'){
     const old=drafts[track],next=a==='attach'?'link':'opinion';
     if(!selected||old.id||drafts[next].id)return;
     if(next==='opinion'&&old.opinion.length>3000)throw Error(t('Shorten your opinion to 3,000 characters first.','קצרו תחילה את חוות הדעת ל־3,000 תווים.'));
     if(next==='opinion'&&(old.court||old.case||old.date||old.citation||old.passage||old.reference||old.condition||old.consequence)&&
       !confirm(t('Remove the citation details and keep the opinion?','להסיר את פרטי פסק הדין ולשמור את חוות הדעת?')))return;
     drafts[next]={...empty(),opinion:old.opinion};
     drafts[track]=empty();track=next;
   }
   if(a==='ai'||a==='manual'){
     if(!data)throw Error(t('The §9 question needs updating.','השאלה על סעיף 9 טעונה עדכון.'));
     track='judgment';aiInput=a==='ai'
   }
   if(a==='autoRuling'||a==='manualRuling'){
     const d=drafts.link;
     if(a==='manualRuling'&&(d.passage||d.reference)&&!confirm(t('Manual submission omits the passage and URL. Switch modes?','שליחה ידנית אינה כוללת את הקטע והקישור. לעבור למצב ידני?')))return;
     d.manual=a==='manualRuling';
     d.position=d.manual?'':'infer';
   }
   if(a==='discover')await loadDiscovery('',0);
   if(a==='citation')await loadDiscovery(id===''?'':discoveryPage.filters[Number(id)].case,0);
   if(a==='results')await loadDiscovery(discoveryPage.cited,Number(id));
   if(a==='closeDiscovery')discoveryPage=null;
   if(a==='change'||a==='byLink')autosave.clear();
   if(a==='byLink'){
     judgmentURL=drafts.link.reference||'';
     selected=null;matches=null;scope=null;previousSearch=null;offset=0;query='';number='';
     track='opinion';discoveryPage=null;drafts.opinion=empty();drafts.link=empty();
   }
   if(a==='change'){
     if(selected&&!matches){
       previousSearch={query:'',number:'',matches:null,offset:0};
       query='';number='';
       await searchLaw(0,{title:selected.title,key:selected.target});
     }
     if(focused&&mode.sectionAI)track='opinion';
     focused='';view='form';discoveryPage=null;selected=null;
     drafts.opinion=empty();drafts.link=empty();
   }
   if(a==='browse'){query='';number='';await searchLaw(0,null)}
   if(a==='law'){
     const law=matches.laws.find(x=>x.key===id);
     previousSearch={query,number,matches,offset};
     query=law.match==='heading'?query:'';
     try{await searchLaw(0,law)}catch(error){query=previousSearch.query;throw error}
   }
   if(a==='laws'){
     ({query,number,matches,offset}=previousSearch);scope=null;previousSearch=null;
   }
   if(a==='choose'){
     selected=await fetchSection(id);
     drafts[track]=empty();
   }
   if(a==='page')await searchLaw(Number(id));
   if(a==='form'){focused='';view='form';filterSection=''}
   if(['choose','law','browse','page','byLink'].includes(a))history.pushState(null,'',url);
   if(a==='related'||a==='all'){filterSection=id||'';await list()}
   if(a==='list'||a==='more')await list(a==='more');
   if(a==='logout'){filterSection='';token='';items=[];view='login'}
   if(a==='rescope'){
     const fields=['track','target','source','draft','position','court','date','case','citation','opinion','language','passage','reference','sharePassage','version'];
     const payload=Object.fromEntries(fields.filter(k=>k in r).map(k=>[k,r[k]]));
     items[items.indexOf(r)]=await api('/opinions/'+id,payload);
     focused=id;filterSection='';return;
   }
   if(a==='verify'){
     items[items.indexOf(r)]=await api('/opinions/'+id+'/verify',{version:r.version,digest:r.comparison.digest});
     notice=t('Review saved. The encoded law remains unchanged.','הבדיקה נשמרה. החוק המקודד נשאר ללא שינוי.');
   }
   if(a==='propose'){
     items[items.indexOf(r)] = await api('/opinions/'+id+'/propose',{version:r.version,digest:r.preview.digest});
     notice=t('Examples added to the contributor’s private review.','הדוגמאות נוספו לחוות הדעת הפרטית.');
   }
   if(a==='edit'){
     if(['opinion','link'].includes(r.track)){
       const other=r.track==='opinion'?'link':'opinion';
       if((drafts[other].opinion||drafts[other].passage||drafts[other].id)&&!confirm(t('Discard the other draft?','למחוק את הטיוטה השנייה?')))return;
       drafts[other]=empty();
     }
     const d=drafts[r.track];
     if((d.passage||d.reference||d.opinion||(d.position&&!['translate','infer'].includes(d.position))||d.citation||d.pins.length||d.condition||d.consequence||d.court||d.case||d.date)&&!confirm(t('Replace the unsent draft for this question?','להחליף את הטיוטה שטרם נשלחה לשאלה זו?')))return;
     if(!data&&!['link','opinion'].includes(r.track))throw Error(t('The §9 question needs updating.','השאלה על סעיף 9 טעונה עדכון.'));
     if(['link','opinion'].includes(r.track)){discoveryPage=null;selected=await fetchSection(r.target)}

     if(r.track==='judgment')aiInput=r.position==='translate';
     focused='';track=r.track;drafts[track]={...r};view='form';
   }
   if(a==='withdraw'){
     await api('/opinions/'+id+'/withdraw',{version:r.version});
     autosave.clear();
     items=items.filter(x=>x.id!==id);if(drafts[r.track].id===id)drafts[r.track]=empty();
     if(r.track!=='statute')await list();
     notice=t('Opinion withdrawn.','חוות הדעת נמשכה.');
   }
 });
});
document.addEventListener('submit',e=>{
 e.preventDefault();const f=e.target,fd=new FormData(f);
 run(async()=>{
   if(f.id==='judgmentURL')return startImport(f,fd);
   if(f.id==='search'){await searchLaw(0);history.pushState(null,'',url);return}
   if(f.id==='login'){token=fd.get('key').trim();await list();return}
   if(f.dataset.relations){
     const id=f.dataset.relations,i=items.findIndex(r=>r.id===id);
     items[i]=await api('/opinions/'+id+'/relations',{version:items[i].version,relations:readRelations(f)});
     autosave.clear();
     focused=id;filterSection='';notice='';view='list';return;
   }
   if(f.dataset.effects){
     if(f.closest('article').querySelector('.relationships[open]'))return;
     const id=f.dataset.effects, i=items.findIndex(r=>r.id===id), r=items[i];
     const answer=e.submitter.value, why=(fd.get('why')||'').trim();
     if(answer==='revise'&&!why)throw Error(t('Please explain the correction.','נא להסביר את התיקון.'));
     items[i]=await api('/opinions/'+id+'/respond',{version:r.version,digest:r.comparison.digest,answer,why});
     autosave.clear();
     notice=['link','opinion'].includes(r.track)?'':t('Response recorded for the reviewer.','התשובה נרשמה לצוות הבדיקה.');
     return;
   }
   if(f.id==='opinionForm'){
     const d=drafts[track];
     if((track!=='link'||d.position==='note')&&!d.opinion.trim())throw Error(t('Please add your explanation.','נא להוסיף הסבר.'));
     if(track==='opinion'&&!/[א-ת]/.test(d.opinion))throw Error(t('Paste your opinion in Hebrew.','יש להדביק חוות דעת בעברית.'));
     if(track!=='opinion'&&d.position==='infer'){
       if(d.sharePassage&&!d.passage.trim())throw Error(t('Paste a public passage or clear the sharing option.','הדביקו קטע פומבי או בטלו את אפשרות השיתוף.'));
       if(!/[א-ת]/.test(d.passage+d.opinion))throw Error(t('Paste the ruling or your interpretation in Hebrew.','הדביקו קטע מפסק הדין או פרשנות בעברית.'));
       if(d.reference.trim()&&!/^https:\/\/[a-z0-9.-]+(?:\/[^\s]*)?$/i.test(d.reference.trim()))throw Error(t('Please use a public HTTPS address.','יש להזין כתובת HTTPS פומבית.'));
     }
     if(d.position==='translate'&&!/[א-ת]/.test(d.opinion))throw Error(t('Please paste your opinion in Hebrew.','נא להדביק חוות דעת בעברית.'));
     if(mode.public)await api('/session',{});
     const body=track==='opinion'?{track,target:selected.target,source:selected.source,draft:selected.draft,opinion:d.opinion,language:he?'he':'en'}:track==='link'?linkedBody(d):{track,target:data.id,position:d.position,opinion:d.opinion,citation:d.citation,pins:d.pins,language:he?'he':'en'};
     if(track==='statute'&&['omission','overreach'].includes(d.position)&&d.operation)Object.assign(body,{operation:d.operation,condition:d.condition});
     if(d.id)body.version=d.version;
     const saved=await api('/opinions'+(d.id?'/'+d.id:''),body);
     autosave.clear();
     filterSection='';drafts[track]=empty();items=[saved];view='list';cursor='';
     notice=['opinion','link'].includes(track)?'':['translate','infer'].includes(d.position)?t('Saved privately. The check runs automatically.','נשמר באופן פרטי. הבדיקה מתבצעת אוטומטית.'):mode.preview?t('Saved to the local review queue on this computer.','חוות הדעת נשמרה בתור הבדיקה המקומי במחשב זה.'):t('Opinion received privately. The review team can now read it.','חוות הדעת התקבלה באופן פרטי וזמינה לצוות הבדיקה.');
     if(['opinion','link'].includes(track)){focused=saved.id;return}
     try{await list();items=[items.find(x=>x.id===saved.id)||saved,...items.filter(x=>x.id!==saved.id)]}catch{ /* The write succeeded. Keep its receipt visible. */ }
   }else{
     const id=f.dataset.review,i=items.findIndex(r=>r.id===id);
     items[i]=await api('/opinions/'+id+'/triage',{version:items[i].version,action:fd.get('action'),feedback:fd.get('feedback')});
     notice=t('Feedback saved.','המשוב נשמר.');
   }
 });
});
let resuming=true;
run(async()=>{
 mode=await api('/mode');
 if(!staff&&!draftLock.start(mode,he))return;
 if(!staff&&mode.sectionAI&&!url.searchParams.has('track'))track='opinion';
 if(track==='opinion'&&!mode.sectionAI)track='link';
 try{data=await api('/legal/context')}catch(e){
   if(e.status!==409)throw e;
   data=null;if(track!=='opinion')track='link';
 }
 if(track==='link'&&mode.rulingAI&&data?.chain&&url.searchParams.get('follow')==='1405'){
   selected=await fetchSection(data.chain.target);
   drafts.link={...empty(),...data.chain.example,position:'infer'};
 }else if(['opinion','link'].includes(track)&&url.searchParams.get('section')){
   try{selected=await fetchSection(url.searchParams.get('section'))}
   catch{problem(t('Section unavailable. Search for a current draft.','הסעיף אינו זמין. נא לחפש טיוטה עדכנית.'));return}
   try{if(track==='link'&&mode.discovery&&url.searchParams.has('discover'))await loadDiscovery(url.searchParams.get('cites')||'',0)}
   catch{problem(t('Section unavailable. Search for a current draft.','הסעיף אינו זמין. נא לחפש טיוטה עדכנית.'))}
 }
 if(!staff)await autosave.start(mode,'legal',editorState,restoreEditor);
});
