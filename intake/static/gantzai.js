'use strict';
let aiInput=urlInput();
function urlInput(){return new URL(location.href).searchParams.get('input')!=='manual'}
function aiForm(d){
 return `<div class="grid"><form id="opinionForm" class="sheet"><div class="pad stack">
 <div class="stack tight"><span class="label">${icon('pen')} ${t('Gantz · Hebrew opinion','גנז · חוות דעת בעברית')}</span>
 <h2>${t('When can enforcement be denied?','מתי ניתן לשלול אכיפה?')}</h2>
 <p>${t('Paste your opinion in Hebrew. We will test what happens if the second buyer did not take possession, check the register or record a cautionary note.','הדביקו חוות דעת בעברית. נבדוק מה קורה כשהרוכש השני לא תפס חזקה, לא בדק את המרשם או לא רשם הערת אזהרה.')}</p></div>
 <input type="hidden" name="position" value="translate">
 <label>${t('Your opinion','חוות הדעת שלך')}<textarea name="opinion" dir="rtl" lang="he" required maxlength="5000" rows="8" placeholder="כתבו במילים שלכם אילו פעולות הן תנאי לשלילת אכיפה ואילו משמשות ראיה בלבד.">${esc(d.opinion)}</textarea></label>
 <details><summary>${t('Example wording','דוגמה לניסוח')}</summary>
 <p dir="rtl" lang="he">לדעתי יש לבחון את שאלת האכיפה בנפרד מהעדיפות לפי סעיף 9. תפיסת חזקה על ידי הרוכש השני היא ראיה להסתמכות בלבד ואינה תנאי הכרחי לשלילת האכיפה.</p></details>
 <details ${d.citation||d.pins.length?'open':''}><summary>${t('Supporting passages (optional)','אסמכתאות (לא חובה)')}</summary>
 <div class="row">${refs().map(([,title],i)=>`<label class="item"><input type="checkbox" name="pins" value="${pinIds[i]}" ${d.pins.includes(pinIds[i])?'checked':''}>${title}</label>`).join('')}</div>
 <label>${t('Citation','מראה מקום')}<input type="text" name="citation" dir="auto" maxlength="500" value="${esc(d.citation)}"></label></details>
 <div class="note">${t('Local AI proposes an interpretation. Lean checks the examples. You can correct the wording and run the check again.','בינה מלאכותית מקומית תציע פרשנות. Lean יבדוק את הדוגמאות. תוכלו לתקן את הניסוח ולקבל דוגמאות חדשות.')}</div>
 <small>${t('Saved on this computer for you and the review team. Omit personal or confidential information.','נשמר במחשב זה לעיונך ולעיון צוות הבדיקה. אין לכלול פרטים אישיים או מידע חסוי.')}</small>
 </div><div class="sheetEnd spread"><small>${icon('lock')} ${t('Private','פרטי')}</small>
 <button class="primary" type="submit">${d.id?t('Check revised opinion','בדיקה חוזרת'):t('Generate examples','יצירת דוגמאות לבדיקה')} ${icon('arrow')}</button></div></form>
 ${sources()}</div>`;
}
function aiResults(r){
 if(r.stale)return effects(r);
 if(r.state==='checking')return `<div class="note" role="status">${t('Reading the Hebrew opinion and checking the proposed interpretation in Lean. Examples will appear here automatically.','חוות הדעת נקראת והפרשנות המוצעת נבדקת ב־Lean. הדוגמאות יופיעו כאן אוטומטית.')}</div>`;
 if(r.state==='clarify'&&!r.feedback)return `<div class="note warn"><h3>${t('One clarification','נדרשת הבהרה')}</h3><p>${t('I could not identify a clear condition for denying enforcement. Is possession, a register check or recording a note by the second buyer required, or merely evidence? Revise your opinion in Hebrew to specify which. No rule was generated.','לא זוהה תנאי ברור לשלילת אכיפה. האם תפיסת חזקה, בדיקת המרשם או רישום הערה בידי הרוכש השני הם תנאי הכרחי או ראיה בלבד? אפשר לדייק את חוות הדעת ולבדוק שוב. לא נוצר כלל.')}</p></div>`;
 const m=r.comparison;
 if(!m)return '';
 const labels={possession:t('Taking possession','תפיסת חזקה'),search:t('Checking the register','בדיקת המרשם'),note:t('Recording a cautionary note','רישום הערת אזהרה')};
 const facts={
  all:t('All the assumed facts hold','כל ההנחות מתקיימות'),
  possession:t('The second buyer did not take possession','הרוכש השני לא תפס חזקה'),
  search:t('The second buyer did not check the register','הרוכש השני לא בדק את המרשם'),
  note:t('The second buyer did not record a note','הרוכש השני לא רשם הערת אזהרה'),
  unable:t('The first buyer could not record a note','הרוכש הראשון לא יכול היה לרשום הערה'),
  uncertain:t('Causation or absence of fault remains unclear','טרם הוכרע הקשר הסיבתי או היעדר האשם'),
  registered:t('The second buyer registered the transaction itself','הרוכש השני רשם את העסקה עצמה'),
  goodFaith:t('Seeking enforcement was in good faith','דרישת האכיפה נעשתה בתום לב'),
  scope:t('Applicability is unresolved','טרם נקבע אם הפרשנות חלה')
 };
 const outcomes={barSupported:t('Ground to deny enforcement','יש עילה לשלילת אכיפה'),
  notEstablished:t('This ground is not established','עילה זו לא הוכחה'),
  needsFinding:t('Needs a finding','נדרשת הכרעה'),outsideSlice:t('Outside this test','מחוץ לתחום הבדיקה')};
 for(const [k,name] of Object.entries(labels))facts[k+'Unknown']=name+' · '+t('unknown','לא ידוע אם התקיימה');
 const assumptions=Object.keys(labels).filter(k=>!m.evidence[k]).map(k=>labels[k]);
 return `<section class="stack rule">
 <div class="spread"><h2>${t('How the AI read your opinion','כך הבינה המערכת את חוות הדעת')}</h2>
 <span class="badge">${t('Examples checked by Lean','הדוגמאות נבדקו ב־Lean')}</span></div>
 ${Object.entries(m.evidence).map(([k,e])=>`<div class="note stack tight">
 <h3>${labels[k]} · ${e.required?t('Required','תנאי הכרחי'):t('Not required','אינה תנאי הכרחי')}</h3>
 <div lang="he" dir="rtl" class="entry">״${esc(e.quote)}״</div></div>`).join('')}
 ${assumptions.length?`<p>${t('Held fixed for this test only','לצורך הבדיקה בלבד הנחנו שהפעולות הבאות בוצעו')} · ${assumptions.join(' · ')}</p>`:''}
 <h3>${t('Test cases','מקרים לבדיקה')}</h3>
 <p>${t('Assume competing sales within the model. The second buyer paid, acted in good faith, checked the register, took possession and recorded only a note. The first could have recorded a note and failed to do so. Assume this caused the conflict without fault by the second buyer, and enforcement was sought in bad faith. Each row changes just one fact.','נניח עסקאות נוגדות בגבולות המודל. הרוכש השני שילם, פעל בתום לב, בדק את המרשם, תפס חזקה ורשם הערת אזהרה בלבד. הראשון היה יכול לרשום הערה ונמנע מכך. נניח שהמחדל גרם להתנגשות ללא אשם של השני ושדרישת האכיפה נעשתה בחוסר תום לב. בכל שורה משנים נתון אחד בלבד.')}</p>
 <table class="effects"><thead><tr><th>${t('What changes','מה משתנה')}</th><th>${t('§9 · second buyer’s priority','סעיף 9 · עדיפות השני')}</th><th>${t('Enforcement against the second buyer','אכיפה כלפי הרוכש השני')}</th></tr></thead>
 <tbody>${m.cases.map(c=>`<tr data-example="${c.id}"><th scope="row">${facts[c.id]}</th><td>${c.priority?t('Supported','יש תמיכה'):t('Not established','לא הוכחה')}</td><td>${outcomes[c.result]}</td></tr>`).join('')}</tbody></table>
 <small>${t('The original priority result is preserved. These examples test one possible ground for denying enforcement. They do not decide a case or establish the law.','העדיפות לפי המודל המקורי נשמרת. הדוגמאות בודקות עילה אפשרית אחת לשלילת אכיפה. אין בהן הכרעה בתיק או קביעה של הדין.')}</small>
 <details><summary>${t('View generated Lean overlay','הצגת הקוד שנוצר ב־Lean')}</summary><pre dir="ltr" class="entry">${esc(m.code)}</pre></details>
 ${r.confirmation?`<div class="note">${r.confirmation.answer==='match'?t('Confirmed as matching the opinion','אושרה התאמה לחוות הדעת'):t('Correction requested','התבקש תיקון')}<div class="entry" dir="auto">${esc(r.confirmation.why)}</div></div>`:
 staff?`<small>${t('Awaiting confirmation','ממתינים לאישור')}</small>`:
 `<form class="stack" data-effects="${r.id}"><h3>${t('Do these examples reflect your opinion?','האם הדוגמאות משקפות את עמדתך?')}</h3>
 <div class="row"><button class="primary" type="submit" value="match">${t('Yes, this matches','כן, הדוגמאות תואמות')}</button>
 ${btn('edit:'+r.id,t('Correct and check again','תיקון ובדיקה חוזרת'))}</div></form>`}</section>`;
}
