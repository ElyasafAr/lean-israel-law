(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const tr = (he, en) => document.documentElement.lang === "he" ? he : en;
  const repo = "https://github.com/matanpaul/lean-israel-law";
  const {version, accepted} = JSON.parse(el("review-data").textContent);
  const modelIndex = JSON.parse(el("models").textContent);
  const knesset = "https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/LawPrimary.aspx?t=lawlaws&st=lawlaws&lawitemid=";
  const btl = "https://www.btl.gov.il/";
  const pension = knesset + "2000198";
  const age = btl + "benefits/Old_age/Pages/tosefetVetek.aspx";
  const bill = "https://fs.knesset.gov.il/26/law/26_lst_16768234.docx";
  const basic = btl + "Mediniyut/GeneralData/Pages/הסכום הבסיסי לחישוב קצבאות.aspx";
  const wage = btl + "MEDINIYUT/GENERALDATA/Pages/שכר ממוצע.aspx";
  const blocks = {
    children: ["קצבת ילדים", "Child allowance"],
    pension: ["קצבת אזרח ותיק", "Old-age pension"],
    support: ["הבטחת הכנסה לזוג", "Couple income support"],
    tax: ["נקודות זיכוי לתושב", "Resident tax credits"]
  };
  // Stable task IDs link the review record to the exact question asked.
  const tasks = {
    children: {
      ask: ["עבור אילו ילדים משולמת התוספת?", "Which children receive the supplement?"],
      scope: ["סעיף 68 לחוק הביטוח הלאומי. השוו בין משפחות עם 3, 4 ו־5 ילדים זכאים בשנת 2026. ההורה זכאי לתוספת. חשבו את הסכום החודשי לפני קיזוזים.",
        "National Insurance Law §68. Compare 3, 4 and 5 eligible children in 2026. Assume the parent qualifies for the supplement. Calculate gross monthly amounts."],
      model: ["המודל מוסיף 113 ₪ לילד השלישי והרביעי בלבד. הסכומים שחושבו הם 724, 1,056 ו־1,229 ₪ בהתאמה.",
        "The model adds ₪113 for the third and fourth children only. It returns ₪724, ₪1,056 and ₪1,229 respectively."],
      refs: [[btl + "benefits/children/pages/שיעורי%20הקצבה.aspx", "תעריפי הביטוח הלאומי", "National Insurance rates"], [pension,"נוסח החוק בכנסת","Knesset law record"]]
    },
    pension: {
      short: ["ותק ותלויים", "Seniority and dependants"],
      ask: ["האם תוספת הוותק חלה גם על התוספת לתלויים?", "Does seniority increase the dependants’ supplement?"],
      scope: ["בדקו את סעיפים 244(ב) ו־248 לחוק הביטוח הלאומי לשנת 2026. חשבו קצבה לזוג עם בן זוג תלוי, 25 שנות ביטוח, ללא ילדים, מתחת לגיל 80 וללא דחייה.",
        "Check National Insurance Law §§244(b) and 248 for 2026. Use a pensioner under 80 with a dependent spouse, 25 qualifying years, no children and no deferral."],
      model: ["הסימולטור מעגל תחילה את רכיבי הבסיס ומחיל ותק על תוספות לבני זוג ולילדים. לזוג מתקבלים 4,143 ₪ לעומת 3,681 ₪ אם הוותק חל רק על הקצבה האישית. סעיף 248 אינו מזכיר במפורש תוספות תלויים. הדוגמה הרשמית מתייחסת לזוג. נדרשת בדיקה נפרדת לילדים.",
        "The simulator rounds base components first and applies seniority to spouse and child supplements. This couple gets ₪4,143 or ₪3,681 if only the personal amount earns seniority. Section 248 does not explicitly name dependants. The official example covers a spouse. Please check children separately."],
      refs: [[age,"תוספת ותק","Seniority guidance"],
        [btl+"Publications/booklet/hebrew_booklet/Documents/EzrahVatik.pdf#page=2","דוגמה לזוג, עמ׳ 2","Couple example, p. 2"],
        ["https://www.kolzchut.org.il/he/תוספת_ותק_לקצבת_זיקנה","כל זכות","Kol Zchut"]]
    },
    deferral: {
      short: ["דחיית קצבה", "Deferral"],
      ask: ["על אילו תוספות חלה תוספת הדחייה?", "Which supplements increase with deferral?"],
      scope: ["בדקו את סעיף 249 לחוק הביטוח הלאומי לשנת 2026. האם התוספת בגיל 80 והתוספת לתלויים נכללות בבסיס לחישוב הדחייה?",
        "Check §249 of the National Insurance Law for 2026. Consider the age-80 supplement and the dependants’ supplement separately."],
      model: ["הטיוטה כוללת את תוספת גיל 80 בחישוב הדחייה ומחריגה את התוספת לתלויים. מה בנוסח מצדיק את ההבחנה?",
        "The draft includes the age-80 supplement and excludes the dependants’ supplement. What wording supports that distinction?"]
    },
    base: {
      short: ["הסכום הבסיסי", "Basic amount"],
      ask: ["איזה סכום בסיסי חל על קצבת אזרח ותיק?", "Which basic amount applies to the pension?"],
      scope: ["השוו את ההגדרות בסעיף 1 לחוק הביטוח הלאומי לסעיף 244 ולסכומים שפורסמו בינואר 2026.",
        "Compare the definitions in §1 of the National Insurance Law with §244 and the rates published for January 2026."],
      model: ["הטיוטה משתמשת בסכום בסיסי 3, בסך 10,382 ₪, לפי התאמה לתעריפים. דרוש אישור מההגדרה בחוק.",
        "The draft uses basic amount 3 (₪10,382) because it matches the rates. Check this choice against the statutory definition."],
      refs: [[basic,"טבלת הסכומים הבסיסיים","Basic amounts table"]]
    },
    wage: {
      short: ["השכר בהצעת החוק", "Wage in the bill"],
      ask: ["לאיזה שכר ממוצע מתייחסת הצעת החוק?", "Which average wage does the bill refer to?"],
      scope: ["קראו את הצעת החוק 2246035 בנוסח שהונח ואת ההגדרות בסעיפים 1 ו־2 לחוק הביטוח הלאומי. בדקו אם אפשר לזהות את נתון השכר לשנת 2026.",
        "Read bill 2246035 as tabled and §§1–2 of the National Insurance Law. Can you identify which 2026 wage figure the proposal would use?"],
      model: ["ברירת המחדל היא 13,769 ₪ והחלופה היא 13,566 ₪. ההפרש בקצבה האישית לפני עיגול הוא 40.60 ₪ בחודש.",
        "The simulator defaults to ₪13,769 and offers ₪13,566. Before rounding, the proposed individual rates differ by ₪40.60 a month."],
      refs: [[bill,"הצעת החוק (Word)","Bill (Word)"],[wage,"טבלת השכר","Wage table"]]
    },
    rounding: {
      short: ["עיגול סכומים", "Rounding"],
      ask: ["באיזה שלב מעגלים את סכום הקצבה?", "When is the pension rounded?"],
      scope: ["חפשו הוראה רשמית לשנת 2026 לגבי עיגול רכיבי קצבת אזרח ותיק. נסו למצוא מקרה שבו שיטות העיגול נותנות סכומים שונים.",
        "Look for an official 2026 rounding instruction for old-age pensions. Find a case where rounding individual amounts changes the total."],
      model: ["הסימולטור מעגל את רכיבי הבסיס לפני התוספות. לזוג עם ותק מרבי מתקבלים 4,143 ₪ לעומת 4,142 ₪ בעיגול בסוף בלבד.",
        "The simulator rounds the base components first. A couple with maximum seniority gets ₪4,143 compared with ₪4,142 if rounded only at the end."],
      refs: [[btl+"Laws1/02_0001_110690.pdf","תקנות העיגול","Rounding regulations"]]
    },
    currency: {
      short: ["עדכניות הנוסח", "Text currency"],
      ask: ["האם הנוסח במאגר כולל את התיקונים הרלוונטיים?", "Does the snapshot include the applicable amendments?"],
      scope: ["השוו את סעיפים 244, 247א, 248 ו־249 לחוק הביטוח הלאומי בגרסת המאגר מ־1.12.2026 לפרסומים הרשמיים. ציינו את מועד התחולה של כל שינוי.",
        "Compare National Insurance Law §§244, 247א, 248 and 249 in the December 1, 2026 snapshot with official publications. Record effective dates for any changes."],
      model: ["הטיוטה נשענת על ויקיטקסט. נדרשת השוואה לפרסום הרשמי של כל תיקון רלוונטי.",
        "The draft uses Wikisource. Check each applicable amendment against its official publication."],
      refs: [["https://he.wikisource.org/wiki/חוק_הביטוח_הלאומי?action=history","היסטוריית גרסאות בוויקיטקסט","Wikisource history"]]
    },
    support: {
      ask: ["איזה תעריף חל כשאחד מבני הזוג עבר את גיל 55?", "Which rate applies when one partner is over 55?"],
      scope: ["סעיפים 5–6 לחוק הבטחת הכנסה. בשנת 2026 בני הזוג בני 54 ו־56, ויש להם ילד זכאי אחד. חשבו את התעריף הרגיל לפני מבחן הכנסה וקיזוזים. החליפו את סדר בני הזוג וחזרו על החישוב.",
        "Income Support Law §§5–6. Use ages 54 and 56 with one qualifying child in 2026. Calculate the standard rate before income tests and deductions. Swap the partners and repeat."],
      model: ["בשני המקרים המודל בוחר בתעריף הגבוה, 4,516 ₪. הדוגמה אינה כוללת מקבלי גמלה ברצף מדצמבר 2002.",
        "The model takes the higher rate, ₪4,516, in either order. The example excludes continuous claims dating to December 2002."],
      refs: [[btl+"benefits/Income_support/Pages/סכומי%20הקצבה.aspx","סכומי הקצבה","Benefit rates"],[knesset+"2000193","רשומת החוק","Knesset law record"]]
    },
    tax: {
      ask: ["מה השווי השנתי של נקודות הזיכוי הבסיסיות?", "What is the annual value of basic credit points?"],
      scope: ["בדקו את סעיפים 33א, 34, 36 ו־36א לפקודת מס הכנסה לשנת 2026. חשבו לתושב ולתושבת לשנה מלאה, ללא זיכויים אחרים ולפני מגבלת חבות המס.",
        "Use Income Tax Ordinance §§33א, 34, 36 and 36א for 2026. Compare a male and a female resident for a full year before the tax-liability limit. Exclude other credits."],
      model: ["המודל משתמש ב־2,904 ₪ לנקודה בשנה. לפי 2.25 ו־2.75 נקודות מתקבלים 6,534 ו־7,986 ₪.",
        "The model uses ₪2,904 per point per year. At 2.25 and 2.75 points it returns ₪6,534 and ₪7,986."],
      refs: [["https://www.gov.il/he/pages/tax-return-application-guide?chapterIndex=6","מדריך רשות המסים","Tax Authority guide"],[knesset+"2000944","רשומת הפקודה","Knesset ordinance record"]]
    }
  };
  const group = id => tasks[id].short ? "pension" : id;
  const entries = Object.keys(tasks);
  const params = new URLSearchParams(location.search);
  const mode = () => el("method").querySelector(":checked").value;
  const current = () => entries.includes(location.hash.slice(1)) ? location.hash.slice(1) : "children";
  const make = (tag, text) => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  function link(url, label) {
    const a = make("a", label);
    a.href = url;
    if (!url.startsWith("#")) {
      a.target = "_blank";
      a.rel = "noopener";
    }
    return a;
  }
  const drafts = new Map();
  const inputs = Array.from(el("report").elements).filter(input => input.tagName !== "BUTTON");
  let last;
  function toggleFields() {
    for (const [key, show] of [["bot",mode() === "ai"],["by",el("optin").checked]]) {
      el(key).hidden = el(key+"-label").hidden = !show;
      el(key).required = show;
      el(key).disabled = !show;
    }
    el("assisted").hidden = mode() !== "ai";
    el("human-step").textContent = mode() === "ai"
      ? tr("פתחו בעצמכם כל קישור שהכלי הציע. ודאו שהציטוט קיים ושהתאריך מתאים. חשבו שוב בעצמכם. אם נשאר ספק, בקשו חוות דעת של מומחה.",
          "Open each source the AI cites. Check the exact wording and effective date, then redo the calculation yourself. If anything remains unclear, request a specialist’s opinion.")
      : tr("השוו את התוצאה שלכם להנחת המודל. אם יש פער, ציינו באיזה שלב הוא נוצר.",
          "Compare your result with the model. If they differ, identify the first step where they diverge.");
  }
  function draw() {
    const id = current(), task = tasks[id], block = group(id);
    if (last !== id) {
      if (last) drafts.set(last, inputs.map(i => i.type === "checkbox" ? i.checked : i.value));
      el("report").reset();
      el("reason").setCustomValidity("");
      inputs.forEach((i,n) => {
        if (drafts.has(id)) i[i.type === "checkbox" ? "checked" : "value"] = drafts.get(id)[n];
      });
      el("compare").open = false;
      last = id;
    }
    el("queue").replaceChildren();
    for (const [key, name] of Object.entries(blocks)) {
      const card = link("#"+key, "");
      if (key === block) card.setAttribute("aria-current","true");
      const count = entries.filter(k => group(k) === key &&
        !accepted.some(c => c.task === k && c.version === version && c.resolved)).length;
      const automated = accepted.some(c => c.block === key && c.version === version && c.automated);
      const reviewLabel = automated ? tr("יש ממצאי AI לעיון", "AI evidence available") :
        key === "pension" ? tr("שתי בדיקות AI תועדו", "Two AI reviews recorded") :
          tr("פתוח לבדיקה בסיוע AI", "AI review open");
      card.append(make("strong",tr(...name)),
        make("span", reviewLabel),
        make("b",tr("שאלות פתוחות: "+count, count+" open "+(count === 1 ? "question" : "questions"))));
      card.addEventListener("click", e => {
        if (location.hash === card.hash) { e.preventDefault(); focusTask(); }
      });
      el("queue").append(card);
    }
    el("question").replaceChildren(...entries.filter(k => tasks[k].short).map((k,i) =>
      new Option((i+1)+" · "+tr(...tasks[k].short),k)));
    el("question").hidden = el("choose").hidden = block !== "pension";
    el("question").value = id;
    el("topic").textContent = tr(...blocks[block])+" · "+(block === "pension" ?
      tr("למומחי ביטוח לאומי", "Specialist review") : tr("בדיקת תעריף", "Rate check"));
    el("ask").textContent = tr(...task.ask);
    const resolved = accepted.some(c => c.task === id && c.version === version && c.resolved);
    el("status").textContent = resolved ? tr("הבדיקה הושלמה לגרסה זו", "Reviewed for this version") :
      tr("ממתין לבדיקה אנושית", "Awaiting human review");
    el("status").append(" · v"+version);
    el("by-task").replaceChildren();
    for (const c of accepted.filter(c => c.task === id && c.name)) {
      el("by-task").append(link("#credit-"+c.issue, (c.automated ? tr("בדיקת AI בלבד · ", "AI-only check · ") : tr("בדיקה של ", "Reviewed by "))+c.name+" · v"+c.version), " ");
    }
    el("scope").textContent = tr(...task.scope);
    const refs = [...(task.refs || [])];
    if (block === "pension") refs.push([pension,"רשומת החוק בכנסת","Knesset law record"]);
    el("refs").replaceChildren(...refs.map(([url,he,en]) => link(url,tr(he,en))));
    el("claim").href = repo+"/issues?q="+encodeURIComponent('is:issue in:title "review-'+id+'"');
    const prompt = [
      tr("בדקו את השאלה באופן עצמאי לפי המקורות המצורפים. השתמשו בדוגמאות בדויות בלבד.",
        "Answer independently from the supplied sources. Use fictional cases only."),
      tr(...task.ask), tr(...task.scope), ...refs.map(r => r[0]),
      tr("אם אין גישה למקור, בקשו ממני את הטקסט ועצרו. ציינו את הסעיף, הקישור ותאריך התחולה. הביאו ציטוט קצר והראו את החישוב שלב אחר שלב אם רלוונטי. הציגו קריאה חלופית אפשרית ומה ישתנה לפיה. סמנו מה נשאר לא ודאי. אל תפרסמו דבר.",
        "If a source is inaccessible, stop and ask me for its text. Give the section, URL, effective date and a short quotation. Show arithmetic step by step where relevant. Test a competing reading and explain its effect. Flag anything unresolved. Do not post anything.")
    ].join("\n\n");
    el("prompt").value = prompt;
    el("copied").textContent = "";
    el("download").download = "review-"+id+"-"+version+".txt";
    el("download").href = fileUrl(prompt+"\n\n"+tr("לבודק האנושי: פתחו את המקור, בדקו את התשובה וחזרו לכאן להשוואה ולהגשה.",
      "Human reviewer: open the source, check the answer and return here to compare and submit.")+"\n"+location.href);
    el("model").textContent = tr(...task.model);
    const model = modelIndex.find(m => m.links.review === "review.html#"+block);
    const labels = {calculator: model?.calculatorLabel || ["למחשבון","Try the calculator"],
      compare:["השוואת הצעות","Compare bills"],simulate:["סימולטור","Simulator"],
      claims:["בדיקת טענות","Claim checks"]};
    el("model-links").replaceChildren(...Object.entries(model?.links || {})
      .filter(([kind]) => labels[kind]).map(([kind,href]) => link(href,tr(...labels[kind]))),
      link(repo+"/blob/main/"+(block === "pension" ? "blocks/old-age-pension.md" : "IlLaw/Rules.lean"),
        tr("פרטי המודל","Model details")));
    toggleFields();
    el("roll").replaceChildren();
    const published = accepted.filter(c => c.name);
    if (!published.length) el("roll").append(make("p",tr("עדיין אין בדיקות שפורסמו עם קרדיט. אפשר להתחיל בשאלה אחת.",
      "No credited reviews yet. You can start with one question.")));
    for (const c of published) {
      const line = make("p","");
      line.id = "credit-"+c.issue;
      const reviewed = c.block === "findings"
        ? link("findings.html?type="+encodeURIComponent(c.task),tr(...c.description))
        : link("#"+c.task,tr(...tasks[c.task].ask));
      line.append(make("bdi",c.name), " · ",reviewed, " · ",
        c.automated ? tr("בדיקת AI בלבד", "AI-only check") : c.ai ? tr("בסיוע AI","AI-assisted") : tr("בדיקה עצמאית","Independent review"),
        " · ", c.date, " · v"+c.version+" · ",link(repo+"/issues/"+c.issue,"#"+c.issue));
      el("roll").append(line);
    }
  }
  function focusTask() {
    el("task").scrollIntoView({block:"start"});
    el("ask").focus({preventScroll:true});
  }
  const fileUrl = value => "data:text/plain;charset=utf-8,"+encodeURIComponent(value);
  el("question").onchange = e => { location.hash = e.target.value; };
  el("method").onchange = () => {
    el("confirmed").checked = false;
    const url = new URL(location.href);
    if (mode() === "ai") url.searchParams.set("mode","ai");
    else url.searchParams.delete("mode");
    history.replaceState(null,"",url);
    draw();
  };
  el("optin").onchange = toggleFields;
  el("evidence").oninput = () => { el("confirmed").checked = false; };
  el("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(el("prompt").value);
      el("copied").textContent = tr("הועתק","Copied");
    } catch {
      el("prompt").select();
      el("copied").textContent = tr("הטקסט נבחר. בחרו בהעתקה.","Text selected. Use Copy.");
    }
  };
  function report() {
    const id = current();
    return [
      tr(...tasks[id].ask), "v"+version+" · "+new URL("review.html#"+id,location.href).href,
      el("verdict").selectedOptions[0].textContent,
      tr("אסמכתה","Source")+" — "+el("evidence").value.trim(),
      el("reason").value.trim(),
      mode() === "ai" ? tr("בסיוע AI","AI-assisted")+" · "+el("bot").value.trim() : tr("בדיקה עצמאית","Independent review"),
      el("confirmed").checked ? tr("בדקתי את המקור בעצמי.","I checked the source myself.") : "",
      el("optin").checked ? tr("קרדיט באתר בהסכמתי","Site credit requested")+" · "+el("by").value.trim() :
        tr("ללא קרדיט באתר","No site credit")
    ].join("\n\n");
  }
  el("save").onclick = () => {
    const a = document.createElement("a");
    a.download = "review-"+current()+".txt";
    a.href = fileUrl(report());
    a.click();
  };
  el("reason").oninput = () => el("reason").setCustomValidity("");
  el("report").onsubmit = e => {
    e.preventDefault();
    if (!el("reason").value.trim()) {
      el("reason").setCustomValidity(tr("כתבו מה מצאתם","Describe your finding"));
      el("reason").reportValidity();
      return;
    }
    const url = new URL(repo+"/issues/new");
    url.searchParams.set("title","[review-"+current()+"] "+tr(...tasks[current()].ask));
    url.searchParams.set("body",report());
    window.open(url.href,"_blank","noopener,noreferrer");
  };
  const tracked = JSON.parse(el("validation").textContent);
  const title = el("law-title");
  const section = el("law-section");
  title.value = (params.get("law") || "").slice(0,240);
  el("law-work").open = !!title.value.trim();
  section.value = (params.get("section") || "").slice(0,100);
  function renderProgress(law) {
    const list = el("progress-list");
    const panel = el("law-progress");
    list.replaceChildren();
    panel.replaceChildren();
    if (!law) {
      for (const entry of Object.values(tracked)) {
        const query = new URLSearchParams({law:entry.title,registry:entry.id});
        const a = make("a",entry.title+" · "+tr("אישור אנושי ","Human approval ")+entry.human+"/"+entry.total);
        a.className = "link";
        a.href = "review.html?"+query+"#new-law";
        list.append(a);
      }
      return;
    }
    panel.append(make("h3",tr("התקדמות לפי סעיף","Section progress")+" · "+law.edition));
    const metrics = make("div","");
    metrics.className = "law-metrics";
    for (const [label,n] of [[tr("אישור אנושי","Human approval"),law.human],
        [tr("השוואה למקור בעזרת AI","AI source comparison"),law.compared],
        [tr("סעיפים עם הוכחה ב־Lean","Sections with a Lean proof"),law.modeled]]) {
      const card = make("div","");
      const bar = make("progress","");
      bar.max = law.total;
      bar.value = n;
      bar.setAttribute("aria-label",label);
      card.append(make("span",label),make("bdi",n+"/"+law.total+" · "+Math.floor(100*n/law.total)+"%"),bar);
      metrics.append(card);
    }
    panel.append(metrics,make("p",tr(
      "הספירה מתייחסת לגרסה המוצגת. לכל סעיף נספרת לכל היותר הוכחה אחת, גם אם היא מכסה רק חלק מהסעיף. נדרש אישור אנושי לפרשנות ולנאמנות למקור.",
      "Counts apply to this edition. A proof can cover just one part of a section. Each section counts once. A person still needs to verify the reading against the source.")));
    const refs = make("div","");
    refs.className = "rv-actions";
    refs.append(link(law.source,tr("פרסום רשמי","Official publication")),link(law.comparison,tr("גרסה להשוואה","Comparison text")));
    if (law.notes) refs.append(link(repo+"/blob/main/"+law.notes,tr("היקף ההוכחות ומגבלותיהן","What each proof covers")));
    if (law.ai) refs.append(make("span","AI · "+law.ai));
    panel.append(refs);
    for (const item of law.sections) {
      const row = make("div","");
      row.className = "section-row";
      const detail = make("div","");
      detail.append(make("strong","§"+item.id+" · "+tr(...item.label)),make("p",tr(...item.question)));
      const state = make("small",item.accepted.length ? tr("אישור אנושי התקבל","Human approved") :
        tr("ממתין לאישור אנושי","Awaiting human approval"));
      if (item.aiReviewed) state.append(" · "+tr(...item.comparisonNote));
      if (item.theorem) state.append(" · ",link(repo+"/blob/main/"+law.model+"#L"+item.line,"Lean ↗"));
      for (const vote of item.accepted)
        state.append(" · ",link(repo+"/issues/"+vote.issue,vote.credit || "#"+vote.issue));
      detail.append(state);
      const choose = make("button",tr("בדיקת הסעיף","Review section"));
      choose.type = "button";
      choose.className = "link";
      choose.onclick = () => {
        section.value = "§ "+item.id;
        lawDraft();
        el("law-actions").scrollIntoView({block:"center"});
        el("law-issue").focus({preventScroll:true});
      };
      row.append(detail,choose);
      panel.append(row);
    }
  }
  function lawDraft() {
    const name = title.value.trim();
    const links = el("law-links");
    links.replaceChildren();
    el("law-actions").hidden = !name;
    const law = Object.values(tracked).find(l => l.title === name);
    renderProgress(law);
    if (!name) return;
    const scope = section.value.trim() || tr("החוק כולו", "Whole law");
    const heading = name+" · "+scope;
    const selected = law?.sections.find(s => s.id === scope.replace(/^§\s*/, ""));
    const context = law ? [law.edition,law.source,law.comparison,
      repo+"/blob/main/blocks/validation/"+law.id+".json",
      selected ? tr(...selected.question)+" · "+selected.revision : "",
      law.model ? repo+"/blob/main/"+law.model+(selected?.line ? "#L"+selected.line : "") : ""].filter(Boolean) : [];
    el("law-issue").textContent = tr("פתיחת טיוטה ב־GitHub","Open GitHub draft")+" · "+scope;
    const wiki = "https://he.wikisource.org/wiki/"+encodeURIComponent(name.replaceAll(" ", "_"));
    const registry = params.get("registry");
    links.append(link(repo+"/issues?q="+encodeURIComponent('"'+name+'"'),tr("בדיקות קיימות","Check existing work")),
      link(wiki,tr("ויקיטקסט","Wikisource")));
    if (name === params.get("law") && /^\d+$/.test(registry))
      links.append(link(knesset+registry,tr("רשומת החוק בכנסת","Knesset record")));
    for (const a of links.children) a.className = "link";
    const guide = repo+"/blob/main/blocks/TEMPLATE.md";
    const instructions = selected?.theorem ? tr(
      "קראו את הסעיף בפרסום הרשמי והשוו אותו לגרסה המצורפת. נסחו את הכלל באופן עצמאי לפני קריאת קוד Lean 4. לאחר מכן בדקו כל הנחה בקוד מול המקור וחפשו דוגמה נגדית. תעדו את מגבלות ההוכחה ואת מה שנשאר לבדיקת אדם. אם מקור חסר, עצרו ובקשו אותו. אין לסמן את הסעיף כמאושר.",
      "Read the official section and compare the pinned copy. Draft your own reading before opening Lean 4. Then check every assumption against the text and try a counterexample. Explain exactly what the proof leaves open for a human. Request inaccessible sources before continuing. Leave approval to a person."
    ) : null;
    const download = el("law-guide");
    download.href = fileUrl([heading, wiki, ...context, guide,
      ...(selected?.theorem ? [`Lean ${download.dataset.leanVersion} · lake env lean -DwarningAsError=true ${law.model}`] : []),
      instructions || tr(
      "עבדו רק מהמקורות שאצרף. אם חסר מקור רשמי או תאריך תחולה, בקשו אותם. הכינו טבלה לכל סעיף עם ציטוט וקישור, הבדלים מהנוסח במאגר ומה שטרם נבדק. נסחו כלל אחד בכל פעם ב־Lean 4. תעדו תנאים וחריגים והציגו פרשנויות חלופיות בנפרד. כתבו בדיקות גבול והוכיחו טענה מפורשת לפי המדריך. הריצו lake env lean על הקובץ אם אפשר ודווחו מה הורץ ומה נכשל. השאירו שאלות פתוחות לבדיקת אדם.",
      "Use only sources I supply. Ask for missing official text or effective dates. For each section list a quote and link, differences from the corpus and unchecked items. Draft one rule at a time in Lean 4. Map conditions and exceptions to clauses. Keep alternative readings separate. Add boundary tests and prove a stated property following the guide. Run lake env lean on the file if available and report what ran or failed. List open questions for human review."
    )].join("\n\n"));
    const issue = new URL(repo+"/issues/new");
    issue.searchParams.set("title","[law] "+heading);
    issue.searchParams.set("body",[heading, wiki, ...context, selected ? tr(
      "מה בדקתי מול המקור (כולל ציטוט ומיקום)\n\nמה המודל מכסה ומה דורש שינוי\n\nמסקנה ונימוק (אישור / תיקון / שאלה פתוחה)\n\nסיוע AI ובדיקות שביצעתי בעצמי\n\nשם לקרדיט פומבי (רשות)",
      "Source I checked personally, with location and short quote\n\nModel coverage and gaps\n\nDecision and reasons (accept / correct / unresolved)\n\nAI assistance and my independent checks\n\nOptional public credit"
    ) : tr(
      "שלב (התחלת עבודה / בדיקת מקור / טיוטת Lean)\n\nמקור רשמי ותאריך תחולה\n\nסעיפים שבדקתי בעצמי, ציטוטים והבדלים\n\nהכלל והחריגים, קישור לקוד ותוצאות בדיקות\n\nמה נותר פתוח וסיוע AI שקיבלתי\n\nשם לקרדיט באתר (רשות, בהסכמה לפרסום)",
      "Stage (claim / source review / Lean draft)\n\nOfficial source and effective date\n\nSections I checked personally, quotes and discrepancies\n\nRule and exceptions, code link and test results\n\nRemaining work and any AI assistance\n\nOptional public credit name (leave blank to opt out)"
    )].join("\n\n"));
    el("law-issue").href = issue.href;
  }
  title.oninput = section.oninput = lawDraft;
  document.addEventListener("langchange",lawDraft);
  lawDraft();
  if (params.get("mode") === "ai") el("method").querySelector('[value="ai"]').checked = true;
  addEventListener("hashchange", () => {
    draw();
    if (entries.includes(location.hash.slice(1))) focusTask();
  });
  document.addEventListener("langchange", draw);
  draw();
  if (entries.includes(location.hash.slice(1))) focusTask();
})();
