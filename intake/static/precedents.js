'use strict';

function lookupNotice(){
 return `<div class="note stack tight">
 <b>${t('Automatic comparison with earlier rulings','השוואה אוטומטית לפסיקה קודמת')}</b>
 <p>${t('Paste the holding in Hebrew. Include citations if available. The AI checks earlier decisions in this workspace and your own submissions. It cannot read a URL or search the entire court archive.','הדביקו את הקביעה בעברית, כולל הפניות אם ישנן. המערכת משווה להחלטות קודמות במאגר המיזם ובהגשות שלכם. היא אינה קוראת את הקישור או סורקת את כל מאגרי הפסיקה.')}</p>
 <small>${t('The statutory text and its encoded rule stay unchanged.','נוסח החוק והכלל המקודד נשמרים ללא שינוי.')}</small></div>`;
}

function sharingChoice(d){
 return `<label class="item"><input type="checkbox" name="sharePassage" ${d.sharePassage?'checked':''}>
 <span>${t('After reviewer approval, make the public judgment excerpt, citation and URL available for other contributors’ comparisons. My opinion stays private. Optional.','לאחר אישור צוות הבדיקה אפשר להשתמש בקטע הפומבי מפסק הדין, באסמכתה ובקישור בהשוואות של תורמים אחרים. חוות הדעת שלי תישאר פרטית. לא חובה.')}</span></label>`;
}

function treatmentPanel(r){
 const p=r.precedents;
 if(!p)return '';
 const kinds={
   builds_on:t('Builds on','ממשיך או מרחיב'),
   limits:t('Limits or distinguishes','מצמצם או מאבחן'),
   overturns:t('Possible overruling · verify authority','ביטול אפשרי של הלכה · יש לבדוק סמכות'),
   uncertain:t('Treatment unclear','היחס להלכה אינו ברור')
 };
 const badge=p.reviewed?t('Reviewed','נבדק'):t('AI proposal','הצעת בינה מלאכותית');
 const source=x=>x.origin==='own'?t('Private submission','הגשה פרטית'):x.origin==='shared'?t('Reviewed public excerpt','קטע פומבי שנבדק'):t('Project summary','תקציר המיזם');
 return `<section class="stack rule">
 <div class="spread"><h2>${t('How the ruling treats earlier cases','היחס לפסיקה קודמת')}</h2><span class="badge">${badge}</span></div>
 <small>${t('Earlier decisions found in the available collection','החלטות קודמות שנמצאו במאגר הזמין')} · ${p.count}</small>
 ${p.missing.length?`<div class="note warn">${t('Possible case citations missing from the earlier decisions. Link the public source and recheck.','הפניות אפשריות שלא נמצאו בפסיקה הקודמת. קשרו את המקור הפומבי ובדקו שוב.')} <bdi>${esc(p.missing.join(', '))}</bdi></div>`:''}
 ${p.partial?`<div class="note warn">${t('Partial comparison. Some sources could not be assessed. Check the citations.','ההשוואה חלקית. חלק מהמקורות לא נבדקו. יש לבדוק את ההפניות.')}</div>`:''}
 ${!p.links.length?`<p>${p.count?t('No supported relationship found in these texts.','לא נמצא קשר מבוסס בטקסטים שנבדקו.'):t('No earlier decision is available here yet. Add one by linking it to this section.','עדיין אין כאן החלטה קודמת להשוואה. אפשר לקשר פסק דין מוקדם יותר לסעיף הזה.')}</p>`:
 `<ol class="lawSteps">${p.links.map(x=>`<li class="stack tight">
 <div class="row"><b>${kinds[x.relation]}</b><bdi>${esc(x.case)}</bdi><small>${esc(x.date)} · ${esc(x.court)}</small></div>
 <div dir="auto">${esc(x.citation)} · ${source(x)}</div>
 <p dir="rtl" lang="he">${esc(x.summary)}</p>
 ${x.reference?`<small class="entry" dir="ltr">${esc(x.reference)}</small>`:''}
 <small>${x.evidenceSource==='passage'?t('Evidence from the submitted passage','הבסיס בקטע שהוגש'):t('Based on the contributor’s opinion','מבוסס על חוות הדעת של התורם')}</small>
 <blockquote lang="he" dir="rtl">${esc(x.evidence)}</blockquote>
 </li>`).join('')}</ol>`}
 ${p.links.length?`<small>${t('Check the cited language, court authority and scope. Confirmation covers the proposed links. No precedent is automatically retired.','בדקו את לשון ההחלטה, הסמכות והיקף התחולה. האישור כולל את הקשרים המוצעים. המערכת אינה מבטלת תקדימים אוטומטית.')}</small>`:''}
 ${p.shared?`<div class="note">${t('The approved public excerpt is available for comparisons.','הקטע הפומבי המאושר זמין להשוואות.')}</div>`:''}
 ${staff&&r.confirmation&&!p.reviewed&&!p.partial&&!p.missing.length&&!p.links.some(x=>x.relation==='uncertain')?
 btn('verify:'+r.id,r.sharePassage?t('Approve review and share public excerpt','אישור הבדיקה ושיתוף הקטע הפומבי'):t('Approve private review','אישור הבדיקה הפרטית'),'primary'):''}
 </section>`;
}

function earlierResults(r){
 const m=r.comparison;
 const actions=r.confirmation?`<b>${t('Contributor confirmed','אושר על ידי התורם')}</b>`:staff?'':`<form class="row" data-effects="${r.id}">
 <button type="submit" class="primary" value="match">${t('This matches my view','הניתוח תואם את עמדתי')}</button>
 ${btn('edit:'+r.id,t('Correct and check again','תיקון ובדיקה חוזרת'))}</form>`;
 if(m.linksOnly)return `<div class="note">${t('Review the citation and proposed links only. A single executable change could not be established. No Lean example was generated.','בדיקת אסמכתה וקשרים בלבד. הטקסט אינו מבסס שינוי יחיד שניתן להריץ. לא נוצרה דוגמה ב־Lean.')}</div>${actions}`;
 const v=b=>b===null?t('Unknown','לא ידוע'):b?t('Yes','כן'):t('No','לא');
 return `<section class="stack rule">
 <h2>${t('Test the earlier ruling’s conclusion','בחינת המסקנה של הפסיקה הקודמת')}</h2>
 <p>${t('Assume the earlier ground is available or unavailable. Lean checks how your new condition changes that result. The statutory inputs stay fixed. The earlier ruling itself is an assumption.','נבחן מה קורה כאשר העילה הקודמת מתקיימת וכאשר אינה מתקיימת. Lean בודק כיצד התנאי החדש משנה את התוצאה. נתוני החוק נשארים קבועים. תחולת הפסיקה הקודמת היא הנחה בדוגמאות.')}</p>
 <div class="note stack tight"><b>${m.plan.effect==='exclude'?t('Exception','חריג'):t('Requirement','תנאי הכרחי')} · ${m.plan.logic==='all'?t('All findings','כל התנאים'):t('Any finding','לפחות תנאי אחד')}</b>
 ${m.plan.conditions.map((s,i)=>`<div dir="rtl">${i+1}. ${esc(s)}</div>`).join('')}</div>
 <table class="effects"><thead><tr><th>${t('Earlier ground applies','העילה הקודמת חלה')}</th><th>${t('New findings','תנאים חדשים')}</th><th>${t('Still applies','עדיין חלה')}</th></tr></thead>
 <tbody>${m.cases.map(c=>`<tr><th scope="row">${v(c.original)}</th><td>${c.values.map((x,i)=>`${i+1} · ${v(x)}`).join('<br>')}</td><td>${v(c.result)}</td></tr>`).join('')}</tbody></table>
 <details><summary>${t('Statutory source and Lean check','מקור החוק ובדיקת Lean')}</summary><p dir="rtl">${esc(m.quote)}</p><pre class="entry" dir="ltr">${esc(m.code)}</pre></details>
 ${actions}</section>`;
}
