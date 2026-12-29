'use strict';

function rulingFields(d){
 return `<input type="hidden" name="position" value="infer">
 <label>${t('Public decision URL (optional)','קישור פומבי להחלטה (לא חובה)')}
 <input type="text" name="reference" maxlength="800" dir="ltr" placeholder="https://" value="${esc(d.reference||'')}"></label>
 <small>${t('The link is a reference only. Paste the relevant text below.','הקישור נשמר כמראה מקום בלבד. יש להדביק את הטקסט הרלוונטי למטה.')}</small>
 <div class="rule stack tight">
 <h3>${t('How does the ruling affect this section?','כיצד הפסיקה משפיעה על הסעיף?')}</h3>
 <p>${t('Paste a short passage, your interpretation, or both in Hebrew. Focus on one change. The AI will propose how to test it.','הדביקו פסקה קצרה מפסק הדין, את פרשנותכם או את שתיהן בעברית. התמקדו בשינוי אחד. המערכת תציע כיצד לבדוק אותו.')}</p>
 <label>${t('Judgment passage','קטע מפסק הדין')}<textarea lang="he" name="passage" rows="5" dir="rtl" maxlength="8000" placeholder="נוסח הקביעה בפסק הדין">${esc(d.passage||'')}</textarea></label>
 <label>${t('Your interpretation','הפרשנות שלך')}<textarea lang="he" name="opinion" dir="rtl" rows="3" maxlength="5000" placeholder="מה משתנה ומתי?">${esc(d.opinion)}</textarea></label>
 <small>${t('The AI reads the supplied text. You and the review team can see the proposal. The existing rule stays unchanged.','המערכת מנתחת את הטקסט שהזנתם. ההצעה גלויה לך ולצוות הבדיקה. הכלל המקורי נשאר ללא שינוי.')}</small></div>`;
}
function rulingResults(r){
 const opinion=r.track==='opinion';
 const source=`${r.reference?`<div dir="ltr" class="entry">${esc(r.reference)}</div>`:''}
 ${r.passage?`<details><summary>${t('Submitted judgment passage','הקטע שהוגש מפסק הדין')}</summary><div dir="rtl" class="entry">${esc(r.passage)}</div></details>`:''}`;
 if(r.stale)return source+effects(r);
 if(r.state==='checking')return source+`<div class="note" role="status">${t('Comparing the text with the draft and checking examples in Lean. Results will appear here.','הטקסט מושווה לטיוטה והדוגמאות נבדקות ב־Lean. התוצאות יופיעו כאן.')}</div>`;
 if(r.clarification){
   const why=({
    topic:t('I could not connect this passage to the selected section. Check the section and explain the connection.','לא זוהה קשר ברור לסעיף שנבחר. בדקו את הסעיף והסבירו את הקשר אליו.'),
    polarity:t('Is the circumstance necessary for the rule or an exception to it? Please make the distinction explicit.','האם הנסיבה הכרחית לתחולת הכלל או מחריגה מקרה ממנו? אנא הבהירו את ההבחנה.'),
    witness:t('The draft lacks a comparison for this finding. Describe the practical change as a condition or exception.','בטיוטה חסרה דוגמה להשוואה עבור הקביעה הזאת. נסחו את השינוי כתנאי או כחריג.'),
    fact:t('Which existing condition does the ruling interpret? Please specify what satisfies it.','איזה תנאי קיים פסק הדין מפרש? ציינו מה מקיים אותו.')
   })[r.clarification]||t('Describe one change and when it applies. For example, try “only if” or “except when”.','תארו שינוי אחד ומתי הוא חל. אפשר לנסות ניסוח כמו ״רק אם״ או ״לא יחול אם״.');
   return source+`<div class="note"><b>${t('No overlay proposed','לא הוצע שינוי')}</b><p>${why}</p></div>`;
 }
 const m=r.comparison;if(!m)return source;
 const plan=m.plan, separate=plan.effect==='separate';
 const test=({require:t('An additional condition is required','נדרש תנאי נוסף'),
   exclude:t('An exception blocks this route','חריג מונע את תחולת הכלל'),
   separate:t('A separate consequence is supported','יש תמיכה בתוצאה נפרדת'),
   setTrue:t('Treat the following fact as satisfied','התנאי הבא נחשב כמתקיים'),
   setFalse:t('Treat the following fact as unsatisfied','התנאי הבא נחשב כלא מתקיים')})[plan.effect];
 const tf=v=>v===null?t('Unknown','לא ידוע'):v?t('Yes','כן'):t('No','לא');
 const outcome=v=>v===null?t('Needs a finding','נדרשת הכרעה'):v?t('Supported','יש תמיכה'):t('Not established','לא הוכח');
 const findingHeader=plan.conditions.length===1?esc(plan.conditions[0]):t('New findings','תנאים חדשים');
 const label=plan.origin==='passage'?t('From the submitted passage','מתוך הקטע שהוגש'):t('From your interpretation','מתוך הפרשנות שלך');
 return source+`<section class="rule stack">
 <div class="spread"><h2>${opinion?t('How your interpretation changes the draft','מה משתנה לפי הפרשנות שלך'):t('Proposed effect of this ruling','ההשפעה המוצעת של הפסיקה')}</h2><span class="badge">${t('Examples checked by Lean','הדוגמאות נבדקו ב־Lean')}</span></div>
 ${opinion&&r.opinion.trim().replace(/[.,;]+$/,'')===plan.quote?'':`<div class="stack tight"><b>${label}</b><blockquote lang="he" dir="rtl">${esc(plan.quote)}</blockquote></div>`}
 <div class="note stack tight"><h3>${test} ${plan.fact?`<bdi>${esc(plan.fact.replace(/([A-Z])/g,' $1'))}</bdi>`:''}</h3>
 ${plan.conditions.length>1?`<b>${plan.logic==='all'?t('All of these findings','כל התנאים הבאים'):t('Any one of these findings','לפחות אחד מהתנאים הבאים')}</b>`:''}
 ${plan.conditions.map((x,i)=>`<div lang="he" dir="rtl"><b>${i+1}.</b> ${esc(x)}</div>`).join('')}
 ${separate?`<div lang="he" dir="rtl"><b>תוצאה נפרדת</b> · ${esc(plan.result)}</div>`:''}</div>
 <div class="stack tight"><b>${t('Statutory text modeled by the draft','לשון הסעיף שעליה מבוססת הטיוטה')}</b><p dir="rtl">${esc(m.quote)}</p></div>
 <details><summary>${t('Draft conclusion and example inputs','מסקנת הטיוטה ונתוני הדוגמאות')}</summary>
 <p dir="ltr">${esc(m.effect)}</p>
 ${m.examples.map((ex,i)=>`<b>${t('Example','דוגמה')} ${i+1}</b><dl dir="ltr">${Object.entries(ex).map(([k,v])=>`<dt>${esc(k.replace(/([A-Z])/g,' $1'))}</dt><dd>${typeof v==='boolean'?tf(v):v}</dd>`).join('')}</dl>`).join('')}</details>
 <h3>${t('What changes in the examples?','מה משתנה בדוגמאות?')}</h3>
 <p>${opinion&&['require','exclude'].includes(plan.effect)?(plan.effect==='require'?t('A positive example now needs the additional condition. If it is unknown, the result stays open.','בדוגמה הראשונה נדרש כעת גם התנאי הנוסף. אם לא ידוע אם הוא מתקיים, התוצאה נשארת פתוחה.'):t('The exception blocks a previously supported example. If its facts are unknown, the result stays open.','בדוגמה הראשונה החריג יכול לשנות את התוצאה. אם לא ידוע אם הוא מתקיים, התוצאה נשארת פתוחה.')):t('Assume this interpretation applies. One existing example supports the draft conclusion, the other leaves it open. We vary each new finding.','נניח שהפרשנות חלה. בדוגמה הראשונה הטיוטה תומכת במסקנה ובשנייה היא משאירה אותה פתוחה. בכל פעם משתנה נתון נוסף אחד.')}</p>
 <table class="effects"><thead><tr><th>${t('Existing draft','טיוטה קיימת')}</th><th>${findingHeader}</th><th>${separate?t('Separate result','תוצאה נפרדת'):opinion?t('With your interpretation','לפי הפרשנות שלך'):t('With the ruling','עם הפסיקה')}</th></tr></thead>
 <tbody>${m.cases.map(c=>`<tr><th scope="row">${c.original?'1':'2'} · ${outcome(c.original)}</th><td>${c.values.length===1?tf(c.values[0]):c.values.map((v,i)=>`${i+1} · ${tf(v)}`).join('<br>')}</td><td><b>${outcome(c.result)}</b></td></tr>`).join('')}</tbody></table>
 <small>${opinion?t('The AI can misread your opinion. Confirming sends the opinion and examples to the review team without changing the law.','המערכת עלולה לטעות בפרשנות. האישור שולח את חוות הדעת והדוגמאות לצוות הבדיקה. החוק המקודד נשאר ללא שינוי.'):t('Confirm only if the examples and assumptions match your view. The AI can misread legal text. Lean checks the logic. The citation and legal authority still need review.','אשרו רק אם הדוגמאות וההנחות משקפות את דעתכם. המערכת עלולה לטעות בפרשנות. Lean בודק את הלוגיקה. יש לאמת את האסמכתה ואת מעמדה המשפטי.')}</small>
 <details><summary>${opinion?t('Full Lean code and examples','הקוד המלא והדוגמאות ב־Lean'):t('Generated Lean overlay','שכבת הפסיקה שנוצרה ב־Lean')}</summary><pre class="entry" dir="ltr">${esc(m.code)}</pre></details>
 ${r.confirmation?`<div class="note">${t('Confirmed by contributor','התורם אישר התאמה')}</div>`:
 staff?`<p>${t('Awaiting confirmation','ממתינים לאישור')}</p>`:
 `<form data-effects="${r.id}"><div class="row"><button type="submit" class="primary" value="match">${opinion?t('Confirm and send for review','אישור ושליחה לבדיקה'):t('This matches my view','הדוגמאות תואמות את עמדתי')}</button>${btn('edit:'+r.id,t('Correct and check again','תיקון ובדיקה חוזרת'))}</div></form>`}</section>`;
}
