'use strict';

function invitation(){
 if(track==='opinion'||track==='link'&&selected&&mode.courtPilot)return '';
 if(mode.courtPilot)return `<aside class="inviteLaw spread"><div><div class="label">${t('For lawyers and legal scholars','לעורכי דין ולחוקרי משפט')}</div><h2>${t('The second buyer knew. Does that change the result?','הרוכש השני ידע. האם התוצאה משתנה?')}</h2><p>${t('Check one interpretation, try a correction and see the examples.','בחרו פסק דין, הציעו תיקון בעברית ובדקו את הדוגמאות.')}</p></div><a class="primary" href="/legal/overlay?case=3180%2F05&amp;lang=${he?'he':'en'}">${t('Review Zarik','לבדיקת פרשת זריק')} ${icon('arrow')}</a></aside>`;
 if(!data?.chain||track==='link'&&selected&&(selected.target!==data.chain.target||isExample(drafts.link)))return '';
 return `<aside class="inviteLaw spread">
 <div><div class="label">${t('For lawyers and legal scholars','לעורכי דין ולחוקרי משפט')}</div>
 <h2>${t('Where does Gantz stop protecting a later buyer?','מתי הלכת גנז מפסיקה להגן על הרוכש השני?')}</h2>
 <p>${t('Read the later decisions and challenge our interpretation in Hebrew. No coding required.','קראו את הפסיקה המאוחרת ובחנו את הפרשנות שלנו. אפשר להשיב בעברית, ללא ידע בתכנות.')}</p></div>
 <a class="primary" href="/legal?track=link&amp;follow=1405&amp;lang=${he?'he':'en'}" target="_blank" rel="noopener">${t('Review the Na’amneh case','לבדיקת פרשת נעאמנה')} ${icon('arrow')}</a></aside>`;
}

function timeline(full){
 const row=(url,label,content)=>`<li>${link(url,label)}<p>${content}</p></li>`;
 const ruling=data.chain.example.reference;
 return `<ol class="lawSteps">
 ${row(data.sourceUrl,t('Land Law · §9','חוק המקרקעין · סעיף 9'),t('The draft tests a route to priority for the second buyer through consideration, good faith and completed registration in good faith. Failure of this test leaves the outcome open.','הטיוטה בוחנת עדיפות לרוכש השני לפי תמורה, תום לב ורישום העסקה בעודו בתום לב. אם התנאים לא התקיימו, הבדיקה אינה מכריעה מי גובר.'))}
 ${row(data.judgmentUrl,t('2003 · Gantz · Barak ¶¶26–27','2003 · גנז · ברק 26–27'),t('A separate question arises. Did the first buyer’s failure to record a warning note cause the conflict in circumstances that justify denying enforcement against the second buyer?','שאלה נפרדת היא האם אי־רישום הערת אזהרה בידי הרוכש הראשון גרם לתאונה המשפטית בנסיבות המצדיקות שלילת אכיפה כלפי הרוכש השני.'))}
 ${row('https://psikan.com/rulings/עא-7113-11',t('2014 · CA 7113/11 · Amit ¶13','2014 · ע״א 7113/11 · עמית 13'),t('Examine the second buyer’s own conduct. Our proposal requires objective good faith alongside the earlier findings, including causation.','יש לבחון גם את התנהגות הרוכש השני. במודל המוצע נדרש תום לב אובייקטיבי לצד הקביעות הקודמות, לרבות הקשר הסיבתי.'))}
 ${full?row(ruling,t('16 Nov 2020 · Na’amneh · Amit ¶¶9, 12–16','16.11.2020 · נעאמנה · עמית 9, 12–16'),t('The buyer relied on an earlier extract without checking close to signing and overlooked a conflicting warning note. The earlier estate division agreement prevailed. The judgment sets no fixed expiry period for an extract.','הרוכש הסתמך על נסח קודם בלי לבדוק את המרשם בסמוך לחתימה והתעלם מהערת אזהרה סותרת. הסכם חלוקת העיזבון המוקדם גבר. אין בפסק הדין תקופת תוקף קבועה לנסח.'))+row(ruling+'/19014050-e11',t('10 Feb 2021 · Same appeal · Procedure','10.2.2021 · אותו הליך · החלטה דיונית'),t('The court learned that registration had already been completed on 7 July 2019. It declined to cancel it by correcting a clerical error. Reopen the remedy question. This falls outside our unregistered example.','התברר שהעסקה נרשמה כבר ב־7.7.2019. בית המשפט סירב לבטל את הרישום בדרך של תיקון טעות סופר. יש לבדוק מחדש את הסעד, שכן הדוגמה מניחה שהעסקה טרם נרשמה.')):''}
 </ol>`;
}

function isExample(d){
 return data?.chain&&['case','date','court','reference'].every(k=>d[k]===data.chain.example[k]);
}

function caseReview(d){
 return `<div class="grid">
 <section class="sheet pad stack"><h2>${t('From §9 to Na’amneh','מסעיף 9 לפרשת נעאמנה')}</h2>
 ${timeline(true)}</section>
 <form class="sheet" id="opinionForm"><div class="pad stack">
 <div class="label">${t('Supreme Court · CA 1405/19 · 16 Nov 2020','בית המשפט העליון · ע״א 1405/19 · 16.11.2020')}</div>
 <h2>${t('What limits the Gantz argument?','מה מגביל את ההסתמכות על הלכת גנז?')}</h2>
 <p>${t('Check Amit’s reasoning in paragraphs 12–16. Edit the suggested interpretation below. It is our paraphrase. The AI will test your reading against the earlier decisions.','בדקו את הנמקת השופט עמית בפסקאות 12–16. לפניכם פרשנות מוצעת בניסוח שלנו. ערכו אותה והמערכת תבדוק את הקריאה שלכם מול הפסיקה הקודמת.')}</p>
 ${link(d.reference,t('Read the decision','לקריאת פסק הדין'))}
 ${['court','case','date','reference','position','citation','passage'].map(k=>`<input type="hidden" name="${k}" value="${esc(d[k])}">`).join('')}
 <label>${t('Proposed interpretation · editable in Hebrew','פרשנות מוצעת · אפשר לערוך בעברית')}<textarea required name="opinion" dir="rtl" lang="he" rows="5" maxlength="5000">${esc(d.opinion)}</textarea></label>
 <div class="note">${t('Consider a buyer who checked close to signing but ignored the warning note. Would the answer change? Review this example before confirming.','חשבו על רוכש שבדק בסמוך לחתימה אך התעלם מההערה. האם התוצאה משתנה? בדקו גם את הדוגמה הזו לפני האישור.')}</div>
 <small>${t('Use public information only. Your opinion and examples stay in the private review queue.','השתמשו במידע פומבי בלבד. חוות הדעת והדוגמאות יישמרו בתור הבדיקה הפרטי.')}</small></div>
 <div class="sheetEnd spread">${btn('change',t('Choose another ruling','בחירת פסק דין אחר'),'subtle')}
 <button class="primary" type="submit" ${mode.rulingAI?'':'disabled'}>${mode.rulingAI?t('Generate examples for my review','יצירת דוגמאות לבדיקה'):t('Local AI unavailable','המודל המקומי אינו זמין')}</button></div></form></div>`;
}

function rollingResults(r){
 const {cases,plan,code}=r.comparison;
 const sample=isExample(r)&&r.opinion===data.chain.example.opinion&&plan.conditions.length===2&&plan.effect==='exclude'&&plan.logic==='all';
 const finding=(v,i)=>sample?[
  v===null?t('Timing unknown','מועד הבדיקה לא ידוע'):v?t('No check close to signing','לא בדק סמוך לחתימה'):t('Checked close to signing','בדק סמוך לחתימה'),
  v===null?t('Response to note unknown','לא ידוע כיצד התייחס להערה'):v?t('Ignored conflicting note','התעלם מהערה סותרת'):t('Did not ignore a conflicting note','לא התעלם מהערה סותרת')
 ][i]:`${i+1} · ${value(v)}`;
 const answer=v=>({barSupported:t('Ground supported','יש בסיס לשלילה'),notEstablished:t('Ground not established','לא הוכח בסיס לשלילה'),needsFinding:t('Review needed','נדרשת הכרעה')})[v];
 const value=v=>v===null?t('Unknown','לא ידוע'):v?t('Yes','כן'):t('No','לא');
 return `<section class="stack rule">
 <div class="spread"><h2>${t('Can enforcement against the second buyer be denied?','האם יש בסיס לשלילת אכיפה כלפי הרוכש השני?')}</h2>
 <span class="badge">${t('Examples checked in Lean','דוגמאות שנבדקו ב־Lean')}</span></div>
 ${r.reference&&!isExample(r)?`<div class="entry" dir="ltr">${esc(r.reference)}</div>`:''}
 <details><summary>${t('Earlier decisions and sources','פסיקה קודמת ומקורות')}</summary>${timeline(isExample(r))}</details>
 ${r.passage?`<blockquote dir="rtl">${esc(r.passage)}</blockquote>`:''}
 <blockquote dir="rtl" lang="he">${esc(plan.quote)}</blockquote>
 <div class="note stack tight"><b>${plan.effect==='exclude'?t('Proposed exception to this ground','חריג מוצע לעילת השלילה'):t('Additional requirement for this ground','תנאי נוסף לעילת השלילה')} · ${plan.logic==='all'?t('All findings','כל התנאים'):t('Any finding','לפחות תנאי אחד')}</b>
 ${plan.conditions.map((c,i)=>`<div dir="rtl">${i+1}. ${esc(c)}</div>`).join('')}</div>
 <p>${t('These are hypothetical comparisons. The second sale remains unregistered, so §9 priority is unproven throughout. Assume the Gantz findings initially support denying enforcement. Reassess the second buyer’s objective good faith using the new facts.','ההשוואות היפותטיות. העסקה השנייה טרם נרשמה ולכן עדיפות מכוח סעיף 9 אינה מוכחת בכל השורות. תחילה מניחים שממצאי גנז תומכים בשלילת אכיפה. כעת בוחנים מחדש את תום הלב האובייקטיבי של הרוכש השני לאור הנתונים החדשים.')}</p>
 <table class="effects"><thead><tr><th>${sample?t('Buyer’s conduct','התנהגות הרוכש'):t('New facts by number','נתונים לפי מספר')}</th><th>${t('After 2014','לאחר 2014')}</th><th>${t('With your reading','לפי הפרשנות שלך')}</th></tr></thead>
 <tbody>${cases.map(c=>`<tr><th scope="row">${c.values.map(finding).join('<br>')}${c.faith==='yes'?'':`<br>${t('Prior good faith','תום לב קודם')} · ${value(c.faith==='no'?false:null)}`}</th><td>${answer(c.previous)}</td><td><b>${answer(c.result)}</b></td></tr>`).join('')}</tbody></table>
 <small>${t('Our model leaves incomplete matches for review. This is a design choice. Lean checks consistency. You decide whether the legal interpretation holds.','במודל שלנו התאמה חלקית נשארת לבחינה. זו בחירה שלנו במידול. Lean בודק עקביות. את נכונות הפרשנות המשפטית יש לבחון בנפרד.')}</small>
 ${isExample(r)?`<div class="note">${t('2021 follow-up · Registration in 2019 puts the remedy outside these examples. A separate review is needed.','החלטת 2021 · הרישום בשנת 2019 מוציא את שאלת הסעד מגדר הדוגמאות האלה. נדרשת בדיקה נפרדת.')} ${link(r.reference+'/19014050-e11',t('Read decision','להחלטה'))}</div>`:''}
 <details><summary>${t('Generated Lean','הקוד שנוצר ב־Lean')}</summary><pre dir="ltr" class="entry">${esc(code)}</pre></details>
 ${r.confirmation?`<b>${t('Confirmed by contributor · pending human review','אושרה התאמה · ממתין לבדיקה אנושית')}</b>`:staff?'':`<form class="row" data-effects="${r.id}"><button type="submit" class="primary" value="match">${t('These examples match my view','הדוגמאות תואמות את עמדתי')}</button>${btn('edit:'+r.id,t('Revise and retest','תיקון ובדיקה חוזרת'))}</form>`}</section>`;
}
