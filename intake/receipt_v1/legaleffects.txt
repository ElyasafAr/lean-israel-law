'use strict';
// This whole read-back, including translated labels, is part of the candidate digest.
function effects(r) {
  if (r.stale) return `<div class="note warn">${t('The proposed test changed or is unavailable. A new review is needed.', 'הבדיקה המוצעת השתנתה או אינה זמינה. נדרשת בדיקה חדשה.')}</div>`;
  const model = r.comparison || r.preview;
  if (!model) return '';
  const changes = {
    all: t('All stated findings hold', 'כל הקביעות שפורטו מתקיימות'),
    possession: t('The second buyer did not take possession', 'הרוכש השני לא תפס חזקה'),
    unable: t('The first buyer could not record a note', 'הרוכש הראשון לא יכול היה לרשום הערה'),
    uncertain: t('Causation or the second buyer’s lack of fault is unresolved', 'הקשר הסיבתי או היעדר האשם של הרוכש השני טרם הוכרעו'),
    registered: t('The second buyer also registered the transaction', 'הרוכש השני רשם גם את העסקה'),
    goodFaith: t('Seeking enforcement was found to be in good faith', 'נקבע שדרישת האכיפה הייתה בתום לב'),
    scope: t('It is unclear whether this reading applies', 'תחולת הפרשנות אינה ברורה')
  };
  const outcomes = {
    barSupported: t('Ground to deny enforcement', 'יש עילה לשלילת אכיפה'),
    notEstablished: t('This ground is not established', 'עילה זו לא הוכחה'),
    needsFinding: t('Needs a human finding', 'נדרשת הכרעה אנושית'),
    outsideSlice: t('Outside this test', 'מחוץ לתחום הבדיקה')
  };
  const possibility = (a,b) => `<div class="stack tight">
    <div><b>${t('If possession is required','אם נדרשת חזקה')}</b> · ${outcomes[a]}</div>
    <div><b>${t('If possession is evidence only','אם החזקה היא ראיה בלבד')}</b> · ${outcomes[b]}</div>
  </div>`;
  const table = model.cases.map(({id, priority, result, alternative}) =>
    `<tr><th scope="row">${changes[id]}</th><td>${priority?t('Supported','יש תמיכה'):t('Not established','לא הוכחה')}</td>
      <td>${result===alternative?`<b>${outcomes[result]}</b>`:possibility(result, alternative)}</td></tr>`).join('');
  let response;
  if (r.preview) {
    response = btn('propose:'+r.id, t('Ask the contributor to check these examples','בקשת בדיקת הדוגמאות מהתורם'),'primary');
  } else if (r.confirmation) {
    response = `<div class="note"><b>${({required:t('Contributor selected possession as required','התורם בחר בחזקה כתנאי'),
          evidence:t('Contributor selected possession as evidence only','התורם בחר בחזקה כראיה בלבד'),
          revise:t('Contributor requests a correction','התורם מבקש תיקון')})[r.confirmation.answer]}</b>
      <div class="entry" dir="auto">${esc(r.confirmation.why)}</div></div>`;
  } else if (staff) {
    response = `<p>${t('Awaiting the contributor’s response in My opinions.','ממתינים לתשובת התורם בעמוד חוות הדעת שלי.')}</p>`;
  } else {
    response = `<form class="stack" data-effects="${r.id}">
      <h3>${t('Which reading captures your opinion?','איזו קריאה משקפת את חוות דעתך?')}</h3>
      <label>${t('Which fact or result should change? Required for a correction.','איזו עובדה או תוצאה יש לשנות? חובה בבקשת תיקון.')}
        <textarea dir="auto" name="why" maxlength="2000" rows="2"></textarea></label>
      <div class="row"><button type="submit" value="required">${t('Possession is required','חזקה היא תנאי')}</button>
      <button type="submit" value="evidence">${t('Possession is evidence only','חזקה היא ראיה בלבד')}</button>
      <button type="submit" value="revise">${t('Request correction','בקשת תיקון')}</button></div></form>`;
  }
  return `<section class="stack rule">
    <div class="spread"><h2>${t('What changes under Gantz?','מה משתנה בעקבות גנז?')}</h2>
    <span class="badge">${t('Lean checked · proposal only','נבדק ב־Lean · הצעה בלבד')}</span></div>
    <p>${t('Assume ordinary competing sales. The second buyer paid, acted in good faith, checked the register, took possession and recorded a cautionary note only. The first buyer could have filed a note and did not.', 'נניח עסקאות נוגדות רגילות. הרוכש השני שילם, פעל בתום לב, בדק את המרשם, תפס חזקה ורשם הערת אזהרה בלבד. הרוכש הראשון יכול היה לרשום הערה ולא עשה זאת.')}</p>
    <p>${t('For the first row, assume a reviewer found this interpretation applicable, the omission caused the conflict without fault by the second buyer, and insisting on enforcement was in bad faith. Each following row changes one input to test the boundary.', 'בשורה הראשונה נניח שנקבע כי הפרשנות חלה, המחדל גרם להתנגשות ללא אשם הרוכש השני, והעמידה על אכיפה הייתה בחוסר תום לב. כל שורה נוספת משנה נתון אחד לבדיקת גבולות הכלל.')}</p>
    <div class="note">${t('Is possession a requirement or evidence of reliance? The two readings differ in the second row. Both still require a finding about causation.', 'האם חזקה היא תנאי או ראיה להסתמכות? שתי הקריאות נבדלות בשורה השנייה. שתיהן דורשות הכרעה בקשר הסיבתי.')}</div>
    <table class="effects"><thead><tr><th>${t('Hypothetical facts','מקרה לדוגמה')}</th>
      <th>${t('§9 · Second buyer’s priority','סעיף 9 · עדיפות הרוכש השני')}</th>
      <th>${t('Gantz · First buyer’s enforcement against the second','גנז · אכיפה של הרוכש הראשון כלפי השני')}</th></tr></thead><tbody>${table}</tbody></table>
    <small>${t('Every §9 answer stays the same with or without this proposal. Failure to establish a bar does not grant enforcement. Damages remain a separate question. This response records fidelity only.', 'התוצאה לפי סעיף 9 נשארת זהה עם ההצעה ובלעדיה. היעדר עילה לשלילת אכיפה אינו מקנה זכות לאכיפה. הפיצויים נבחנים בנפרד. התשובה מתייחסת להתאמה בלבד.')}</small>
    ${response}
  </section>`;
}
