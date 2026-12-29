'use strict';
let discoveryPage=null;
async function loadDiscovery(cites,offset){
 const params=new URLSearchParams({section:selected.target,cites,offset});
 discoveryPage=await api('/legal/discovery?'+params);
}
function discoveryView(){
 const page=discoveryPage;
 const role={
  interprets:t('Possible interpretation','פרשנות אפשרית'),
  applies:t('Possible application','יישום אפשרי'),
  argument:t('Reported argument or earlier reasoning','טענה או הנמקה קודמת'),
  mention:t('Mention','אזכור'),
  unclear:t('Unclear','לא ברור')
 };
 const treatment={
  applies:t('Possible application by the court','יישום אפשרי בידי בית המשפט'),
  builds_on:t('May build on','ייתכן שמסתמך על'),
  limits:t('May limit','ייתכן שמצמצם'),
  overturns:t('Possible overruling · check authority','ביטול אפשרי · טעון בדיקת סמכות'),
  reported:t('Reported position · check the court’s own reasoning','טענה או הכרעה קודמת · יש לבדוק את הנמקת בית המשפט עצמו'),
  uncertain:t('Relationship unclear','היחס לפסק הדין לא ברור')
 };
 const label=(d)=>`<bdi>${esc(d)}</bdi>`;
 const passage=(item)=>`<p class="excerpt" lang="he" dir="rtl">…${esc(item.excerpt)}…</p>
 <small>${t('Character offset in source','מיקום תחילת הקטע במקור')} · ${item.offset}</small>`;
 return `<div class="stack">
 <section class="sheet pad stack">
 <div class="spread"><div class="label">${t('Private discovery · unreviewed','איתור מקומי · טרם נבדק')}</div>${btn('closeDiscovery',t('Return to section','חזרה לסעיף'))}</div>
 <h2 lang="he" dir="rtl">${esc(selected.title)} · סעיף ${esc(selected.label)}</h2>
 <div class="row">${(page.groups||[]).map(group=>`<a class="primary seriesLink" href="/legal/overlay?section=${encodeURIComponent(selected.target)}&amp;lang=${he?'he':'en'}&amp;cites=${encodeURIComponent(group)}">${t('Review AI proposals','בדיקת הצעות הבינה המלאכותית')} · <bdi>${esc(group)||t('Section','סעיף')}</bdi></a>`).join('')}</div>
 ${mode.series && selected.target==='R2962156L47'?`<div class="row"><a class="seriesLink" href="/legal/series?lang=${he?'he':'en'}">${t('Original ten-case walkthrough','להשוואה עם הבדיקה המקורית של עשרה פסקי דין אחרי גנז')}</a></div>`:''}
 <p>${t('Direct section references in the local collection. Historical coverage includes Supreme Court judgments through September 2022. Check the full judgment, speaker and applicable law before relying on a passage.','אזכורים ישירים במאגר המקומי. הכיסוי ההיסטורי כולל פסקי דין של בית המשפט העליון עד ספטמבר 2022. לפני הסתמכות על קטע יש לבדוק את פסק הדין המלא, זהות הדובר ונוסח החוק שחל במועד הרלוונטי.')}</p>
 <div class="row">${btn('citation:',t('All matches','כל האזכורים')+' · '+page.total,page.cited?'':'primary')}
 ${page.filters.map((f,i)=>f.count?btn('citation:'+i,t('Also cites','מזכיר גם')+' '+label(f.case)+' · '+f.count,page.cited===f.case?'primary':''):'').join('')}</div>
 <div class="note">${t('Matching texts','טקסטים מתאימים')} · <b>${page.matches}</b>  /  ${t('Screened by local AI','נבדקו בסינון ראשוני במודל המקומי')} · <b>${page.assessed}</b>
 <p>${t('A citation may refer to a party’s argument or a different holding. The AI labels are research leads.','אזכור עשוי להתייחס לטענת צד או להלכה אחרת. תוויות המודל הן הצעות להמשך בדיקה בלבד.')}</p></div>
 </section>
 ${page.items.map(r=>`<article class="sheet pad stack tight">
 <div class="spread"><h3>${r.dockets.map(label).join(' · ')}</h3><span class="badge">${r.analysis?'AI · '+role[r.analysis.role]:t('Awaiting screening','טרם סונן')}</span></div>
 <small>${esc(r.court)} · ${r.day?label(r.day):t('Date needs checking','יש לאמת מועד')} · ${r.source==='publication'?t('Local publication import','יבוא מקומי של פרסום'):t('Historical archive','ארכיון היסטורי')}</small>
 ${passage(r)}
 ${r.references.map(ref=>{
   const matches=r.analysis?.links.filter(l=>l.case===ref.case)||[];
   const later=r.analysis?.later?.[ref.case];
   return `<details><summary>${t('Citation in this document','אזכור באותו מסמך')} · ${label(ref.case)} ${later==='applies'||later==='limits'?' · '+treatment[later]:''}</summary>
   ${matches.map(a=>`<b>${treatment[a.relation]} · ${label(a.day)}</b>`).join(' ')}
   ${passage(ref)}
   ${ref.later?`<h3>${t('Later mention in the same text','אזכור מאוחר יותר באותו מסמך')}</h3>${later?`<b>AI · ${treatment[later]}</b>`:''}${passage(ref.later)}`:''}</details>`;
 }).join('')}
 </article>`).join('')}
 <div class="spread">${page.offset?btn('results:'+(page.offset-10),t('Previous','הקודם')):''}
 ${page.matches?label((page.offset+1)+'–'+(page.offset+page.items.length)+' / '+page.matches):t('No matching document here. Other sources may contain one.','לא נמצאו התאמות במאגר המקומי. ייתכנו התאמות במקורות אחרים.')}
 ${page.offset+10<page.matches?btn('results:'+(page.offset+10),t('Next','הבא')):''}</div>
 </div>`;
}
