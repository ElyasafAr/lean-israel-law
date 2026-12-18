window.FINDING_CATEGORIES = {"internal":{"label":["הפניה פנימית ללא התאמה","Unmatched internal reference"],"unit":["הפניות","references"],"method":["בדיקת מיקום ב־Lean","Lean position check"],"reason":["במיקום שנמסר ל־Lean לא נמצאה התאמה למספר הסעיף ולגוף החוק או לתוספת שנבחרו. יש לבדוק את היעד שפוענח ואת נוסח המקור.","The supplied position did not match the section number and body or schedule. Check how the decoder chose the target against the source wording."],"csv":"internal-faults.csv"},"external":{"label":["שם שלא זוהה במאגר","Unresolved title in this collection"],"unit":["קבוצות שמות וסיבות","title and reason groups"],"csv_unit":["הפניות","citations"],"method":["בדיקת כותרות ב־Lean","Lean title check"],"reason":["השם לא התאים במיקום שנבחר במפתח הכותרות. בדקו בקובץ את השם ואת החלופה הקרובה, אם נמצאה. ייתכן שמדובר בכינוי, בשם היסטורי או בהבדל בשנה.","The name did not match at the proposed index position. Check the citation and nearest candidate in the CSV. An alias, historical title or different year may explain the result."],"csv":"external-faults.csv"},"ambiguous":{"label":["כמה יעדים אפשריים","Multiple possible targets"],"unit":["שורות לבדיקה","review rows"],"method":["פענוח ב־Python","Python decoder"],"reason":["אותו מספר נמצא בגוף החוק וגם בתוספת או בנספח המפנים אליו. שתי האפשרויות נשמרו לבדיקה ידנית מחוץ לבדיקות הסעיפים וסעיפי המשנה.","Both the body and the citing schedule or annex contain the number. Both candidates remain open for human review, excluded from section and subdivision checks."],"csv":"ambiguous-sections.csv"},"cross":{"label":["הפניה לסעיף בחוק אחר ללא התאמה","Unmatched cross-law reference"],"unit":["הפניות","references"],"method":["בדיקת סעיף ב־Python","Python section lookup"],"reason":["דבר החקיקה נמצא, אך לא נמצאה התאמה למספר בהקשר שנבחר. יש לבדוק לאיזה חוק ולאיזו תוספת התכוונה ההפניה.","The instrument was found, but the section number did not match in the selected context. Check the law and schedule named or implied by the citation."],"csv":"cross-faults.csv"},"subdivision":{"label":["הפניה לסעיף קטן ללא התאמה","Unmatched subdivision"],"unit":["הפניות","references"],"method":["בדיקת סימון ב־Python","Python label lookup"],"reason":["הבדיקה משווה רק את הסימון הראשון בכל עומק, בכל מופעי הסעיף באותו הקשר. יש לבדוק את הנתיב המלא ואת הנוסח המתאים.","The first cited label did not match at any depth across occurrences of this section in the selected context. Verify the full path and applicable version."],"csv":"subdivision-faults.csv"},"duplicates":{"label":["מספר סעיף חוזר","Repeated section number"],"unit":["קבוצות","groups"],"method":["קיבוץ ב־Python","Python grouping"],"reason":["בדקו את הכותרות ואת ההערות לכל מופע. ייתכנו נוסח עתידי, מספור שתועד במקור או התחלה מחדש של המספור. באתר מוצגות חזרות תחת אותה כותרת בגוף החוק.","Inspect each heading and note for a future version, documented numbering issue or restart. The site lists groups with a repeat under the same body heading."],"csv":"duplicates.csv"},"notinforce":{"label":["הפניה לחוק שמסומן כלא בתוקף במאגר הכנסת","Target marked inactive in the registry"],"unit":["צמדי חוקים","instrument pairs"],"method":["הצלבה עם מאגר הכנסת","Registry lookup"],"reason":["מאגר הכנסת מסמן את החוק המצוטט כבטל, פקע או נושן. הוראות מעבר עשויות להפנות אליו במכוון. בדקו את התאריך ואת מעמד החוק המפנה בנפרד.","The registry marks the target as repealed, expired or obsolete. Transitional provisions may cite it intentionally. Check the date and citing instrument’s status separately."],"csv":"not-in-force-refs.csv"},"coverage":{"label":["חוק בתוקף ללא התאמה לפי מזהה הכנסת","Active law without a matching registry ID in this collection"],"unit":["חוקים","registry laws"],"method":["התאמה לפי מזהה","Registry ID match"],"reason":["מזהה החוק שסומן כתקף לא נמצא בין המזהים שחולצו. ייתכן שיש דף מקור או נוסח. יש לבדוק שמות, הפניות ומזהים בנפרד.","The active registry ID was absent from the extracted IDs. A source page or text may still exist. Check names, redirects and identifiers independently."],"csv":"registry-in-force-without-text.csv"},"unchecked":{"label":["הפניה בטקסט ללא סעיפים ממוספרים","Reference in text without numbered sections"],"unit":["הפניות","references"],"method":["רשומת Lean","Lean record"],"reason":["הטקסט לא סיפק סעיפים ממוספרים לבדיקה. יש לבדוק את מבנה המקור.","No numbered sections were available for comparison. Check the source structure."],"csv":"internal-unchecked.csv"}};
// Shared navigation, search and pagination for the two data pages.

(() => {
  const $ = selector => document.querySelector(selector);
  const laws = document.body.classList.contains("laws");
  const q = $("#q");
  const results = $("#results");
  const params = new URLSearchParams(location.search);
  const pageSize = 25;
  let page = Number(params.get("page")) || 1;
  let data, rows, columns, spelling, areas;
  let exactSpelling = params.get("exact") === "1";
  const spellingOptions = el("div", null, "spelling-options");
  spellingOptions.hidden = true;
  const spellingHint = el("span");
  const spellingToggle = el("button", null, "link");
  spellingToggle.type = "button";
  spellingToggle.onclick = () => {
    exactSpelling = !exactSpelling;
    page = 1;
    draw();
  };
  spellingOptions.append(spellingHint, spellingToggle);
  results.before(spellingOptions);
  const tr = (he, en) => document.documentElement.lang === "he" ? he : en;
  const fmt = n => n.toLocaleString("en-US");
  const normalize = text => text.toLowerCase().replace(/["'\u05f3\u05f4“”]/g, "")
    .replace(/[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "")
    .replace(/[:־–—-]/g, " ").replace(/\s+/g, " ").trim();

  function searchTest(text, exact = false) {
    const pattern = !exactSpelling && spelling.spellingPattern(text);
    if (!pattern) return exact ? value => value === text : value => value.includes(text);
    const re = new RegExp(exact ? "^" + pattern + "$" : pattern);
    return value => re.test(value);
  }

  function showSpellings(query) {
    const words = new Set(query.match(/[א-ת]+/g) || []);
    const others = new Set();
    for (const word of words) {
      for (const form of spelling.spellings(word).slice(1)) others.add(form);
    }
    spellingOptions.hidden = !query || (!others.size && !exactSpelling);
    if (spellingOptions.hidden) return;
    spellingHint.textContent = exactSpelling
      ? tr("החיפוש מוגבל לכתיב שהוקלד", "Using the spelling you entered")
      : tr("החיפוש כולל גם ", "Also searching for ");
    if (!exactSpelling) spellingHint.append(el("bdi", [...others].join(", ")));
    spellingToggle.textContent = exactSpelling
      ? tr("חיפוש גם בכתיב חלופי", "Include spelling variants")
      : tr("כתיב מדויק בלבד", "Use exact spelling");
  }

  // Search hints only. Nicknames may describe past amendments or multiple laws.
  // Keys are Knesset IDs. Keep the source titles and proof inputs unchanged.
  const lawAliases = new Map([
    [2000002, ["חוק הספאם", "חוק דואר זבל", "חוק הבזק", "חוק ניתוק זיקה"]], // חוק התקשורת (בזק ושידורים)
    [2000018, ["חוק החופים"]], // חוק שמירת הסביבה החופית
    [2000037, ["החוק הנורבגי", "חוק נורבגי", "החוק הנורווגי", "חוק נורווגי", "חוק ההדחה"]], // חוק-יסוד: הכנסת
    [2000040, ["חוק הנבצרות", "חוק דרעי", "חוק הרוטציה", "חוק המשילות", "החוק הנורבגי", "חוק נורבגי", "החוק הנורווגי", "חוק נורווגי"]], // חוק-יסוד: הממשלה
    [2000042, ["חוק הסבירות", "ביטול עילת הסבירות"]], // חוק-יסוד: השפיטה
    [2000045, ["חוק ירושלים"]], // חוק-יסוד: ירושלים בירת ישראל
    [2000085, ["חוק הסלקציה", "חוק המועדונים", "חוק איסור אפליה"]], // חוק איסור הפליה במוצרים, בשירותים ובכניסה למקומות בידור ולמקומות ציבוריים
    [2000089, ["חוק איסור הוצאת דיבה", "חוק הדיבה"]], // חוק איסור לשון הרע
    [2000105, ["מפעל ההזנה"]], // חוק ארוחה יומית לתלמיד
    [2000140, ["חוק גרוניס"]], // חוק בתי המשפט
    [2000191, ["חוק בדר עופר", "חוק באדר עופר", "חוק המשילות"]], // חוק הבחירות לכנסת
    [2000198, ["חוק לרון", "חוק הסיעוד", "חוק ביטוח סיעוד", "חיסכון לכל ילד"]], // חוק הביטוח הלאומי
    [2000206, ["חוק איסור עישון", "חוק העישון"]], // חוק למניעת העישון במקומות ציבוריים והחשיפה לעישון
    [2000209, ["חוק הפוטושופ", "חוק הדוגמניות"]], // חוק הגבלת משקל בתעשיית הדוגמנות
    [2000237, ["חוק הטכנאים", "חוק הפופקורן", "חוק שש הדקות", "חוק 6 הדקות", "חוק 6 דקות", "חוק שש דקות", "חוק סימון מחירים", "חוק סימון המחירים", "חוק אל תתקשרו אלי", "חוק אל תתקשרו אליי"]], // חוק הגנת הצרכן
    [2000242, ["חוק רן כהן"]], // חוק הדיור הציבורי (זכויות רכישה)
    [2000247, ["חוק ההגבלים העסקיים"]], // חוק התחרות הכלכלית
    [2000249, ["חוק ההוצל\"פ", "חוק הוצל\"פ"]], // חוק ההוצאה לפועל
    [2000285, ["חוק הקופאיות", "חוק הכיסאות"]], // חוק הזכות לעבודה בישיבה ובתנאים הולמים
    [2000322, ["דיני ירושה", "חוק ירושה"]], // חוק הירושה
    [2000323, ["חוק המאגר הביומטרי", "חוק הביומטריה", "החוק הביומטרי"]], // חוק הכללת אמצעי זיהוי ביומטריים ונתוני זיהוי ביומטריים במסמכי זיהוי ובמאגר מידע
    [2000325, ["חוק מופז"]], // חוק הכנסת
    [2000326, ["חזקת הגיל הרך"]], // חוק הכשרות המשפטית והאפוטרופסות
    [2000415, ["חוק החיזוק"]], // חוק המקרקעין (חיזוק בתים משותפים מפני רעידות אדמה)
    [2000450, ["חוק הסדרת הלוואות חוץ בנקאיות"]], // חוק אשראי הוגן
    [2000458, ["חוק הפונדקאות"]], // חוק הסכמים לנשיאת עוברים (אישור הסכם ומעמד היילוד)
    [2000479, ["חוק דרומי", "חוק שי דרומי", "חוק הפרוטקשן"]], // חוק העונשין
    [2000529, ["חוק טבריה"]], // חוק הרשויות המקומיות (בחירות)
    [2000587, ["סעיף הנכד"]], // חוק השבות
    [2000596, ["חוק שכירות הוגנת"]], // חוק השכירות והשאילה
    [2000613, ["חוק קמיניץ", "חוק הפרגולות", "חוק המרפסות", "חוק התכנון והבנייה"]], // חוק התכנון והבניה
    [2000634, ["חוק החמץ"]], // חוק זכויות החולה
    [2000641, ["חוק זכויות יוצרים"]], // חוק זכות יוצרים
    [2000647, ["חוק החמץ"]], // חוק חג המצות (איסורי חמץ)
    [2000650, ["חוק השקיפות", "חוק העמותות"]], // חוק חובת גילוי לגבי מי שנתמך על ידי ישות מדינית זרה
    [2000664, ["חוק השילוב"]], // חוק חינוך מיוחד
    [2000665, ["חוק נהרי"]], // חוק חינוך ממלכתי
    [2000670, ["חוק החסינות"]], // חוק חסינות חברי הכנסת, זכויותיהם וחובותיהם
    [2000695, ["חוק פינוי פיצוי"]], // חוק ההתנתקות והפיצויים לנפגעיה
    [2000697, ["חוק הנכבה"]], // חוק יסודות התקציב
    [2000709, ["חוק השומרוני הטוב"]], // חוק לא תעמוד על דם רעך
    [2000724, ["רפורמת בכר"]], // חוק להגברת התחרות ולצמצום הריכוזיות וניגודי הענינים בשוק ההון בישראל (תיקוני חקיקה)
    [2000725, ["חוק מס הכנסה שלילי"]], // חוק להגדלת שיעור ההשתתפות בכוח העבודה ולצמצום פערים חברתיים (מענק עבודה)
    [2000728, ["חוק העז השחורה"]], // חוק להגנת הצומח (נזקי עזים)
    [2000741, ["חוק האריזות"]], // חוק להסדרת הטיפול באריזות
    [2000748, ["חוק הפסולת האלקטרונית"]], // חוק לטיפול סביבתי בציוד חשמלי ואלקטרוני ובסוללות
    [2000752, ["חוק חינוך חובה"]], // חוק לימוד חובה
    [2000756, ["חוק האיזוק האלקטרוני", "חוק האיזוק"]], // חוק למניעת אלימות במשפחה
    [2000758, ["חוק הסרטונים"]], // חוק למניעת הטרדה מינית
    [2000766, ["חוק כנוביץ'", "חוק קנוביץ'"]], // חוק למניעת מפגעים
    [2000767, ["חוק החרם"]], // חוק למניעת פגיעה במדינת ישראל באמצעות חרם
    [2000832, ["חוק ההנמקות"]], // חוק לתיקון סדרי המינהל (החלטות והנמקות)
    [2000839, ["חוק הקורנפלקס"]], // חוק הגנה על בריאות הציבור (מזון)
    [2000846, ["חוק ועדות הקבלה"]], // פקודת האגודות השיתופיות
    [2000889, ["חוק בן גביר"]], // פקודת המשטרה
    [2000907, ["חוק המרכולים", "חוק ההסמכה"]], // פקודת העיריות
    [2000944, ["חוק מילצ'ן"]], // פקודת מס הכנסה
    [2001068, ["חוק מע\"מ"]], // חוק מס ערך מוסף
    [2001072, ["חוק מס שבח"]], // חוק מיסוי מקרקעין (שבח ורכישה)
    [2001118, ["חוק המעצרים"]], // חוק סדר הדין הפלילי (סמכויות אכיפה – מעצרים)
    [2001119, ["חוק האח הגדול"]], // חוק סדר הדין הפלילי (סמכויות אכיפה – נתוני תקשורת)
    [2001122, ["חוק ההמלצות", "חסד\"פ"]], // חוק סדר הדין הפלילי
    [2001131, ["חוק המישוש"]], // חוק סמכויות לשם שמירה על ביטחון הציבור
    [2001158, ["חוק הדייר הסרבן"]], // חוק פינוי ובינוי (עידוד מיזמי פינוי ובינוי)
    [2001163, ["חוק הפלת\"ד", "חוק פלת\"ד"]], // חוק פיצויים לנפגעי תאונות דרכים
    [2001177, ["ממדים ללימודים"]], // חוק קליטת חיילים משוחררים
    [2001218, ["חוק הנגישות"]], // חוק שוויון זכויות לאנשים עם מוגבלות
    [2001236, ["חוק סל שיקום"]], // חוק שיקום מתמודדי נפש בקהילה
    [2001238, ["חוק טל"]], // חוק דחיית שירות לתלמידי ישיבות שתורתם אומנותם
    [2001374, ["חוק הספרים"]], // חוק להגנת הספרות והסופרים בישראל (הוראת שעה)
    [2001377, ["חוק הריכוזיות"]], // חוק לקידום התחרות ולצמצום הריכוזיות
    [2001381, ["חוק המזון"]], // חוק קידום התחרות בענפי המזון והפארם
    [2001386, ["חוק הגיוס", "חוק גיוס חרדים", "חוק שירות ביטחון"]], // חוק שירות בטחון
    [2001389, ["חוק השב\"כ"]], // חוק שירות הביטחון הכללי
    [2001417, ["חוק טיבי"]], // חוק שירותי תעופה (פיצוי וסיוע בשל ביטול טיסה או שינוי בתנאיה)
    [2002322, ["חוק התאגיד"]], // חוק השידור הציבורי הישראלי
    [2002335, ["חוק הגישור"]], // חוק להסדר התדיינויות בסכסוכי משפחה
    [2002362, ["חוק השקיות"]], // חוק לצמצום השימוש בשקיות נשיאה חד-פעמיות
    [2002364, ["חוק שכר הבכירים"]], // חוק תגמול לנושאי משרה בתאגידים פיננסיים (אישור מיוחד ואי-התרת הוצאה לצורכי מס בשל תגמול חריג)
    [2013655, ["חוק שטרום"]], // חוק להגברת התחרות ולצמצום הריכוזיות בשוק הבנקאות בישראל (תיקוני חקיקה)
    [2015037, ["חוק ההסדרה"]], // חוק להסדרת ההתיישבות ביהודה והשומרון
    [2068051, ["חוק המזומן"]], // חוק לצמצום השימוש במזומן
    [2073356, ["חוק הקיזוז"]], // חוק להקפאה וניכוי של כספים ששילמה הרשות הפלסטינית בזיקה לטרור מהכספים המועברים אליה מממשלת ישראל
    [2073979, ["חוק האפיפן"]], // חוק החזקת תכשיר אפינפרין במוסדות חינוך ובמקומות ציבוריים
    [2073986, ["חוק הלאום"]], // חוק-יסוד: ישראל – מדינת הלאום של העם היהודי
    [2078321, ["חוק המצלמות"]], // חוק התקנת מצלמות לשם הגנה על פעוטות במעונות יום לפעוטות
    [2078364, ["חוק הפללת הלקוח"]], // חוק איסור צריכת זנות (הוראת שעה ותיקון חקיקה)
    [2142135, ["חוק איכוני השב\"כ"]], // חוק הסמכת שירות הביטחון הכללי לסייע במאמץ הלאומי לצמצום התפשטות נגיף הקורונה החדש (הוראת שעה)
    [2143516, ["חוק הקורונה הגדול"]], // חוק סמכויות מיוחדות להתמודדות עם נגיף הקורונה החדש (הוראת שעה)
    [2217248, ["חוק אל-ג'זירה"]], // חוק מניעת פגיעת גוף שידורים זר בביטחון המדינה (הוראת שעה – חרבות ברזל)
    [2238276, ["חוק אל-ג'זירה"]], // חוק מניעת פגיעת גוף שידורים זר בביטחון המדינה (הוראת שעה)
  ]);

  const lawIndex = new Map();
  const matchedAliases = new Map();
  const topicsByLaw = new Map();
  const topicMatches = new Map();

  // Topics are search aids. They never add an instrument or suppress full-text hits.
  function indexTopics() {
    for (const topic of JSON.parse($("#models").textContent)) {
      const list = topicsByLaw.get(topic.lawId) || [];
      topic.names = [...topic.label, ...topic.aliases].map(normalize);
      list.push(topic);
      topicsByLaw.set(topic.lawId, list);
    }
  }

  function matchTopics(query, sameTitle) {
    topicMatches.clear();
    if (!query) return;
    // A number alone is a bill identifier only on an exact match. A section
    // number must be qualified to avoid treating every "1" as a law search.
    const bill = query.match(/^(?:(?:הצעת חוק|הצעה|bill)\s*#?\s*|פ\s*\/\s*)?(\d+)(?:\s*\/\s*(\d+))?$/);
    const section = query.match(/^(.*?)\s*(?:סעיף|section|§)\s*(\d+[א-ת]?)(?:\s+(.+))?$/);
    const qualifier = section && (section[1] || section[3] || "").replace(/^ל(?=חוק|פקודת)/,"");
    for (const [id, topics] of topicsByLaw) {
      const matches = [];
      for (const topic of topics) {
        const proposal = bill && topic.bills?.find(b => (
          String(b.billNumber) === bill[1] || String(b.billId) === bill[1]) &&
          (!bill[2] || String(b.knesset) === bill[2]));
        if (proposal || topic.names.some(sameTitle) || (section && topic.sections.includes(section[2])
            && (!qualifier || topic.names.includes(qualifier) || topic.title?.includes(qualifier)))) {
          matches.push({topic, proposal});
        }
      }
      if (matches.length) topicMatches.set(id, matches);
    }
  }

  function indexLaws() {
    indexTopics();
    for (const row of data) {
      // Wikisource subpages can share their parent law's ID.
      const names = row[0].includes("/") ? [] : lawAliases.get(row[2]) || [];
      if (!row[0].includes("/")) {
        for (const topic of topicsByLaw.get(row[2]) || []) topic.title = normalize(row[0]);
      }
      lawIndex.set(row, {
        titles: [normalize(row[0]), normalize(row[1] || "")],
        aliases: names.map(name => ({ name, key: normalize(name) }))
      });
    }
  }

  // Areas narrow the results and never change their order. The counts cover
  // the current search, so an ambiguous word shows where it is used.
  const areaSelect = $("#area");
  let area = (laws && params.get("area")) || "";
  const areasByLaw = new Map();
  function indexAreas() {
    if (!areas || areas.laws.length !== data.length) {
      areaSelect.closest("label").hidden = true;
      area = "";
      return;
    }
    data.forEach((row, i) => areasByLaw.set(row, {
      tags: areas.laws[i], via: data[areas.via[i]], method: areas.method?.[i]
    }));
    if (area !== "none" && !areas.areas.some(names => names[0] === area)) area = "";
  }

  function filterArea(found) {
    if (!areasByLaw.size) return found;
    const counts = areas.areas.map(() => 0);
    let none = 0;
    for (const row of found) {
      const {tags} = areasByLaw.get(row);
      for (const tag of tags) counts[tag]++;
      if (!tags.length) none++;
    }
    const options = [new Option(tr("כל תחומי המשפט", "All areas of law"), "")];
    const add = (name, value, count) => {
      if (count || value === area) options.push(new Option(name + " (" + fmt(count) + ")", value));
    };
    const order = areas.areas.map((names, i) => [tr(...names), names[0], counts[i]]);
    if (document.documentElement.lang !== "he") order.sort((a, b) => a[0].localeCompare(b[0], "en"));
    for (const entry of order) add(...entry);
    add(tr("ללא תחום", "No area recorded"), "none", none);
    areaSelect.replaceChildren(...options);
    areaSelect.value = area;
    if (!area) return found;
    const chosen = areas.areas.findIndex(names => names[0] === area);
    return found.filter(row => {
      const {tags} = areasByLaw.get(row);
      return area === "none" ? !tags.length : tags.includes(chosen);
    });
  }

  function areaLinks(row) {
    const {tags, via, method} = areasByLaw.get(row);
    const box = el("div", null, "law-areas");
    box.append(el("strong", tr("תחומי משפט", "Areas of law")));
    const list = el("span", null, "sources");
    for (const tag of tags) {
      const names = areas.areas[tag];
      list.append(link("?" + new URLSearchParams({area: names[0]}), tr(...names)));
    }
    box.append(tags.length ? list : el("small", tr("לא נרשם תחום", "No area recorded")));
    if (via) {
      // The Knesset tags the linked law. Applying its tags here is an inference.
      const reasons = {
        authority_clause: ["סיווג משוער לפי החוק המוזכר בפסקת ההסמכה ", "Area inferred from the law named in the authority clause, "],
        preamble: ["סיווג משוער לפי אזכור בפתיח של ", "Area inferred from an opening reference to "],
        ambiguous: ["מוזכרים כמה חוקים. הסיווג המשוער מבוסס על ", "Several laws are mentioned. Area inferred from "],
        name: ["סיווג משוער לפי דמיון לשם החוק המוזכר בפתיח ", "Area inferred from a similar name in the opening text, "],
        title: ["סיווג משוער לפי התאמת הכותרת לשם ", "Area inferred from a title match with "],
        indirect: ["סיווג משוער לפי הפניה עקיפה אל ", "Area inferred from an indirect reference to "]
      };
      const note = el("small", tr(...(reasons[method] || ["סיווג משוער לפי ", "Area inferred from "])));
      note.append(el("bdi", via[0]));
      box.append(note);
    }
    return box;
  }

  // Shards are generated from the catalog snapshot by tools/search_index.py.
  const files = new Map();
  const matchedText = new Map();
  let searchKey, pending, timer;
  function bucket(word) {
    while (word.length > 3 && "ובכלמשה".includes(word[0])) word = word.slice(1);
    let h = 0;
    for (const char of word) h = (31*h + char.charCodeAt(0)) % 256;
    return h.toString(16).padStart(2,"0");
  }

  // Include common inflections when searching for wills. The same word index
  // handles other topics, with prefixes such as ב, ל and ה.
  const wills = ["צוואה", "צוואות", "צוואת", "צוואתו", "צוואתה", "צוואותיהם", "צוואותיהן"];
  function variants(term) {
    if (exactSpelling) return [term];
    return /^(?:ו?[הבכלמש]?)?צווא(?:ה|ות|ת|תו|תה|ותיהם|ותיהן)$/.test(term) ? wills : spelling.spellings(term);
  }
  function readSearchFile(key) {
    if (!files.has(key)) {
      if (files.size >= 24) files.delete(files.keys().next().value);
      files.set(key, fetch("data/search/"+key+".json"+version)
        .then(response => {
          if (!response.ok) throw Error("Search data unavailable");
          return response.json();
        }).catch(error => {
          files.delete(key);
          throw error;
        }));
    }
    return files.get(key);
  }

  async function postings(term) {
    const forms = variants(term);
    const shards = await Promise.all([...new Set(forms.map(bucket))].map(readSearchFile));
    const matches = new Map();
    for (const shard of shards) {
      for (const [word, flat] of Object.entries(shard)) {
        if (!forms.some(form => word.endsWith(form) &&
            /^[ובכלמשה]{0,3}$/.test(word.slice(0, -form.length)))) continue;
        for (let i=0; i<flat.length; i+=3) {
          const id = flat[i], n = flat[i+1];
          const entry = matches.get(id) || {total:0, peak:0};
          entry.total += n;
          if (n > entry.peak) Object.assign(entry, {word, section:flat[i+2], peak:n});
          matches.set(id, entry);
        }
      }
    }
    return matches;
  }

  function updateTextSearch(query, terms, sameTitle) {
    const key = JSON.stringify([query, exactSpelling]);
    if (searchKey === key) return;
    searchKey = key;
    clearTimeout(timer);
    matchedText.clear();
    pending = "";
    // Keep known titles and aliases precise. For topics, intersect the
    // posting lists so every word must occur in the same instrument.
    if (!terms.length || !terms.every(t => /^[א-ת]{3,}$/.test(t)) ||
        [...lawIndex.values()].some(v => v.titles.some(sameTitle) ||
          v.aliases.some(alias => sameTitle(alias.key)))) return;
    pending = "loading";
    timer = setTimeout(async () => {
      try {
        const [metadata,...lists] = await Promise.all([readSearchFile("manifest"),
          ...[...new Set(terms)].map(postings)]);
        if (searchKey !== key) return;
        if (metadata.revisions.length !== data.length) throw Error("Index mismatch");
        lists.sort((a,b) => a.size-b.size);
        for (const [id, first] of lists[0]) {
          if (!lists.every(list => list.has(id))) continue;
          const score = lists.reduce((s, list) => s + Math.log1p(list.get(id).total), 0);
          matchedText.set(data[id], {...first, score, revision:metadata.revisions[id]});
        }
        pending = "";
      } catch {
        if (searchKey !== key) return;
        pending = "error";
      }
      draw();
    }, 220);
  }

  function evidenceText(hit) {
    const node = el("small", null, "body-match");
    const source = "https://he.wikisource.org/w/index.php?oldid="+hit.revision;
    node.append(tr("בנוסח המקור · ", "In source text · "), el("bdi",hit.word), " · ",
      el("bdi",fmt(hit.peak)), tr(" מופעים", hit.peak === 1 ? " occurrence" : " occurrences"),
      hit.section ? tr(" · סעיף ", " · § ")+hit.section : "", " · ",
      link(source+"#:~:text="+encodeURIComponent(hit.word), tr("למקור", "View source"), "link"));
    return node;
  }

  function searchLaws(query, terms, tests) {
    const sameTitle = searchTest(query, true);
    matchTopics(query, sameTitle);
    updateTextSearch(query, terms, sameTitle);
    matchedAliases.clear();
    if (!terms.length) return rows;
    const official = [], alternate = [], exactAlias = [], modeled = [], partial = [];
    for (const row of rows) {
      const { titles, aliases } = lawIndex.get(row);
      if (titles.includes(query)) {
        official.push(row);
        continue;
      }
      if (titles.some(sameTitle)) {
        alternate.push(row);
        continue;
      }
      if (!row[0].includes("/") && topicMatches.has(row[2])) {
        modeled.push(row);
        continue;
      }
      const missing = tests.filter(test => !titles.some(test));
      const direct = aliases.find(alias => sameTitle(alias.key));
      // Require one alias to cover all terms missing from the official title.
      const match = direct || (missing.length && aliases.find(alias =>
        missing.every(test => test(alias.key))));
      if (missing.length && !match) continue;
      if (match) matchedAliases.set(row, match.name);
      if (direct) exactAlias.push(row);
      else partial.push(row);
    }
    const titles = official.concat(alternate, exactAlias, modeled, partial);
    const seen = new Set(titles);
    const body = rows.filter(row => matchedText.has(row) && !seen.has(row));
    if (!$("#sort").value) body.sort((a,b) => matchedText.get(b).score - matchedText.get(a).score);
    return titles.concat(body);
  }

  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }

  function link(href, label, cls) {
    const node = el("a", label, cls);
    node.href = href;
    return node;
  }

  function wiki(title) {
    return "https://he.wikisource.org/wiki/" + encodeURIComponent(title.replaceAll(" ", "_"));
  }

  function knesset(id) {
    return "https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/LawPrimary.aspx?t=lawlaws&st=lawlaws&lawitemid=" + encodeURIComponent(id);
  }

  const tracked = laws ? JSON.parse($("#validation").textContent) : {};
  // Keep the selection when the background text index finishes or language changes.
  const expanded = new Map();
  let lastSearch;

  function actionsFor({topic, proposal}) {
    const labels = {
      simulate: ["סימולטור", "Simulator"],
      calculator: topic.calculatorLabel || ["מחשבון", "Calculator"],
      compare: proposal ? ["הצעה "+proposal.billNumber, "Bill "+proposal.billNumber] :
        ["השוואת הצעות", "Compare bills"],
      claims: ["בדיקת טענות", "Claim checks"],
      review: ["בדיקת הנחות", "Review assumptions"]
    };
    return Object.entries(topic.links).map(([kind, target]) => {
      let href = target;
      if (kind === "compare" && proposal) href += "#bill-"+proposal.billNumber;
      return {href, labels:labels[kind]};
    });
  }

  function primaryTool(match) {
    const {topic} = match;
    const actions = actionsFor(match);
    const query = normalize(q.value);
    const requested = actions.find(a => a.labels.some(name =>
      query===normalize(name) || query.endsWith(" "+normalize(name))));
    const action = requested || actions[0];
    if (!action) return null;
    const node = link(action.href, tr(...topic.label)+" · "+tr(...action.labels), "primary-tool");
    node.dataset.model = topic.key;
    node.append(el("span", tr("←","→")));
    return node;
  }

  function lawStatus(row, hasModels) {
    const status = el("div", null, "law-status");
    const law = tracked[row[2]];
    if (law?.title === row[0]) {
      const count = n => el("bdi", n+"/"+law.total);
      status.append(el("bdi",law.edition), el("br"),
        tr("אישור אנושי ","Human approval "),count(law.human),el("br"),
        tr("השוואת AI ","AI comparison "),count(law.compared),el("br"),
        tr("סעיפים עם הוכחה ב־Lean ","Sections with a Lean proof "),count(law.modeled));
    } else {
      status.append(tr("טרם תועדה בדיקה אנושית מלאה","No full human review recorded"), el("br"),
        hasModels ? tr("מידול חלקי ב־Lean","Partial Lean model") :
          tr("טרם תועד מודל ב־Lean","No Lean model recorded"));
    }
    return status;
  }

  function modelTools(row, topics, matches) {
    const tools = el("div", null, "law-tools");
    const group = el("div", null, "model-links");
    const show = topic => {
      expanded.set(row, topic.key);
      group.dataset.model = topic.key;
      const hit = matches.find(m => m.topic === topic);
      group.replaceChildren(...actionsFor(hit || {topic}).map(a => link(a.href,tr(...a.labels))));
    };
    const selected = topics.find(t => t.key === expanded.get(row)) || matches[0]?.topic || topics[0];
    if (topics.length === 1) {
      tools.append(el("strong",tr(...selected.label)));
    } else {
      const label = el("label", tr("נושא","Topic"));
      const select = el("select");
      for (const t of topics) select.add(new Option(tr(...t.label),t.key,false,t===selected));
      select.onchange = () => show(topics[select.selectedIndex]);
      label.append(select);
      tools.append(label);
    }
    show(selected);
    tools.append(group);
    return tools;
  }

  function lawActions(row, line) {
    const parent = !row[0].includes("/");
    const topics = (parent && topicsByLaw.get(row[2])) || [];
    const matches = (parent && topicMatches.get(row[2])) || [];
    const primary = matches.length === 1 && primaryTool(matches[0]);
    if (primary) line.cells[0].append(primary);
    const label = topics.length ? tr("כלים ומקורות","Tools & sources") : tr("פרטים ומקורות","Details & sources");
    const toggle = el("button", label, "law-toggle");
    toggle.type = "button";
    toggle.setAttribute("aria-label",label+" · "+row[0]);
    const cell = line.insertCell();
    cell.className = "source";
    cell.append(toggle);
    let detail;
    function setOpen(open) {
      toggle.setAttribute("aria-expanded",String(open));
      line.classList.toggle("is-open",open);
      if (!open) {
        expanded.delete(row);
        detail?.remove();
        return;
      }
      detail = el("tr", null, "law-detail");
      const full = detail.insertCell();
      full.colSpan = columns.length;
      const panel = el("div", null, "law-panel");
      if (topics.length) panel.append(modelTools(row,topics,matches));
      else expanded.set(row,null);
      const refs = el("div");
      refs.append(el("strong",tr("מקורות","Sources")), sources(row));
      if (primary && matchedText.has(row)) refs.append(evidenceText(matchedText.get(row)));
      if (areasByLaw.size) refs.append(areaLinks(row));
      const review = el("div");
      review.append(el("strong",tr("מצב הבדיקה","Review status")), lawStatus(row,topics.length));
      panel.append(refs,review);
      full.append(panel);
      line.after(detail);
      detail.onkeydown = e => {
        if (e.key === "Escape") {
          setOpen(false);
          toggle.focus();
        }
      };
    }
    toggle.onclick = () => setOpen(!expanded.has(row));
    setOpen(expanded.has(row));
  }

  function sources(row) {
    const links = el("span", null, "sources");
    links.append(link(wiki(row[0]), tr("ויקיטקסט", "Wikisource")));
    if (row[2]) links.append(link(knesset(row[2]), tr("כנסת", "Knesset")));
    const query = new URLSearchParams({law: row[0]});
    if (row[2]) query.set("registry", row[2]);
    links.append(link("review.html?" + query + "#new-law", tr("בדיקה ומידול", "Validate & formalize"), "start-law"));
    return links;
  }

  const reports = window.FINDING_CATEGORIES;
  const resultsBase = "https://github.com/matanpaul/lean-israel-law/blob/main/results/";

  // The table counts groups for some reports. Preserve the separate lookup totals.
  function reportScope(type) {
    const {kernel_proved: k, executable: e, reference_classes: c} = data.counts;
    const bySource = e.refs_to_laws_not_in_force_by_source;
    switch (type) {
      case "internal": {
        const count = fmt(k.internal_refs_in_instruments_without_numbered_sections);
        return link(resultsBase + "internal-unchecked.csv",
          tr(count + " הפניות נוספות בטקסטים ללא סעיפים ממוספרים (CSV)",
             count + " other references in texts without numbered sections (CSV)"), "link");
      }
      case "external":
        return tr(fmt(k.external_faults) + " הפניות מקובצות לפי השם שצוטט וסיבת אי־ההתאמה המשוערת.",
                  fmt(k.external_faults) + " citations grouped by cited name and possible reason.");
      case "ambiguous":
        return tr(fmt(c.ambiguous) + " קישורים סווגו כך. פירוק טווחים יכול ליצור כמה שורות מקישור אחד.",
                  fmt(c.ambiguous) + " links received this classification. A range can generate several rows.");
      case "duplicates":
        return tr(`קובץ ה־CSV כולל גם ${fmt(e.duplicate_sections_numbering_restarts)} קבוצות תחת כותרות שונות ו־${fmt(e.duplicate_sections_schedules)} קבוצות בתוספות ובנספחים.`,
                  `The CSV also includes ${fmt(e.duplicate_sections_numbering_restarts)} groups under different headings and ${fmt(e.duplicate_sections_schedules)} in schedules and annexes.`);
      case "notinforce":
        return tr(`מתוך ${fmt(e.refs_to_laws_not_in_force)} הפניות, ב־${fmt(bySource.in_force)} דבר החקיקה המפנה סומן כתקף וב־${fmt(bySource.unknown)} מעמדו לא ידוע. מועד עדכון המרשם אינו ידוע.`,
                  `Of ${fmt(e.refs_to_laws_not_in_force)} citations, ${fmt(bySource.in_force)} come from instruments marked active and ${fmt(bySource.unknown)} from instruments with unknown status. The registry date is unknown.`);
      case "coverage":
        return tr("מועד עדכון המרשם אינו ידוע.", "The registry date is unknown.");
      default:
        return "";
    }
  }

  const fields = {
    instrument: ["דבר חקיקה", "Instrument"], site: ["מיקום", "Location"],
    cited_section: ["סעיף מצוטט", "Cited section"], reference_text: ["לשון ההפניה", "Citation"],
    source_line: ["שורה", "Line"], cited_instrument: ["דבר החקיקה המצוטט", "Cited instrument"],
    attribution: ["שיוך", "Attribution"], cited_subdivision: ["חלוקה מצוטטת", "Subdivision"],
    context: ["הקשר", "Context"], section: ["סעיף", "Section"], times: ["מופעים", "Occurrences"],
    where: ["מיקום", "Location"], cited_law: ["החוק המצוטט", "Cited law"],
    registry_status: ["מעמד במאגר", "Registry status"], references: ["הפניות", "References"],
    cited_name: ["השם שצוטט", "Cited title"], class: ["סיווג", "Reason"],
    citing_instruments: ["מסמכים מצטטים", "Citing texts"], knesset_id: ["מזהה כנסת", "Knesset ID"],
    name: ["שם החוק", "Law"], status: ["מעמד", "Status"]
  };
  const categories = {
    "same name as a corpus instrument, different year": ["שם זהה, שנה שונה", "Same title, different year"],
    "short name, not resolved": ["שם מקוצר שלא פוענח", "Unresolved short title"],
    "full citation, instrument not in the corpus": ["ציטוט מלא ללא התאמה", "Unresolved full citation"],
    "name fits more than one corpus instrument": ["יותר מהתאמה אחת", "Multiple matches"],
    "in the Knesset registry, no text in the corpus": ["התאמת שם במאגר הכנסת", "Registry name match"],
    "same heading": ["תחת אותה כותרת", "Same heading"],
    "body": ["גוף החוק", "Body"],
    "תקף": ["תקף", "In force"], "בטל": ["בטל", "Repealed"],
    "פקע": ["פקע", "Expired"], "נושן": ["נושן", "Obsolete"]
  };

  function locationLabel(value, heading) {
    const [part, section] = value.split(":");
    if (part === "body") return section ? tr("סעיף ", "Section ") + section : tr("גוף החוק", "Body");
    if (part === "front") return tr("פתיח", "Preamble") + (section ? " " + section : "");
    if (/^sch\d+$/.test(part)) return (heading || tr("תוספת", "Schedule")) + (section ? " · " + section : "");
    return value;
  }

  function label(value) {
    return Object.hasOwn(categories, value) ? tr(...categories[value]) : value;
  }

  function findingCell(field, value) {
    if (["instrument", "cited_instrument", "cited_law"].includes(field) && value)
      return link(wiki(value), value);
    if (field === "knesset_id") return link(knesset(value), value);

    if (["registry_status", "status", "context", "class", "where"].includes(field)) return label(value);
    return value || "—";
  }

  function evidenceLink(type, row, details = null, credit = false) {
    const report = data[type];
    const issue = new URL("https://github.com/matanpaul/lean-israel-law/issues/new");
    issue.searchParams.set("title", "[finding-" + type + "] " + String(row[0]).slice(0, 100));
    const body = [
      tr(...reports[type].label) + " · " + data.counts.latest_revision,
      location.href,
      ...(details || [$("#raw-report").href]),
      report.head.map((key, i) => key + ": " + row[i]).join("\n"),
      tr("איזו הפניה בדקתי ומה מצאתי?", "Which citation did I check and what did I find?"),
      tr("קישור למקור הרשמי, סעיף ותאריך תחולה", "Official source, section and effective date"),
      tr("אם נעזרתי ב־AI, מה בדקתי בעצמי?", "If I used AI, what did I verify myself?"),
      !details ? tr("קרדיט באתר (רשות): השאירו ריק כדי לוותר", "Optional site credit: leave blank to decline")
        : credit ? tr("ארצה קרדיט באתר בשם הבא", "I would like site credit under this name")
        : tr("ללא קרדיט באתר", "No site credit requested")
    ];
    issue.searchParams.set("body", body.join("\n\n"));
    const action = details
      ? link(issue.href, tr("פתיחת טיוטה לרשומה זו", "Open draft for this record"), "rv-btn evidence-draft")
      : link(issue.href, tr("שליחת אסמכתה", "Submit evidence"), "evidence-link");
    action.target = "_blank";
    action.rel = "noopener";
    return action;
  }

  const machineLabels = {
    unmatched: ["ללא התאמה", "Unmatched"], ambiguous: ["כמה אפשרויות", "Ambiguous"],
    unchecked: ["לא נבדקה נכונות ההפניה", "Citation correctness unchecked"]
  };
  const explanations = {
    year_conflict: ["שנה שונה", "Year conflict"], registry_id_gap: ["פער במזהה הכנסת", "Registry ID gap"],
    historical_reference: ["ייתכן שמדובר בהפניה היסטורית", "Possible historical reference"],
    unknown: ["טרם נקבע", "Undetermined"], multiple_targets: ["כמה יעדים אפשריים", "Multiple possible targets"],
    repeated_number: ["מספר סעיף חוזר", "Repeated number"]
  };

  function evidenceRecord(type, row, meta, item) {
    const card = el("div");
    const fieldsList = el("dl");
    const details = [];
    function add(name, value, cls) {
      if (!value) return;
      const dd = el("dd", null, cls);
      dd.append(el(cls === "finding-id" ? "code" : "bdi", value));
      fieldsList.append(el("dt", name), dd);
      details.push(name + " · " + value);
    }
    const column = key => row[data[type].head.indexOf(key)];
    add(tr("דבר חקיקה", "Instrument"), item.instrument || column("name"));
    add(tr("מזהה כנסת", "Knesset ID"), column("knesset_id"));
    const registryStatus = column("registry_status") || column("status");
    if (registryStatus) add(tr("מעמד במאגר הכנסת", "Registry status"), label(registryStatus));
    if (item.site) {
      const location = locationLabel(item.site, column("site_heading"));
      add(tr("מיקום", "Location"), location === item.site ? item.site : location + " · " + item.site);
    }
    add(tr("שורה במקור", "Source line"), item.source_line);
    add(tr("הפניה", "Citation"), item.citation || column("cited_name"));
    add(tr("סעיף", "Section"), column("section") || column("cited_section"));
    add(tr("סעיף קטן", "Subdivision"), column("cited_subdivision"));
    add(tr("הקשר היעד", "Target context"), column("context") || column("target_context"));
    add(tr("חוק מצוטט", "Cited law"), column("cited_law") || column("cited_instrument"));
    if (type === "notinforce") add(tr("הפניות בצמד", "Citations in pair"), column("references"));
    const options = item.candidates.map(name => {
      if (!/^(body|sch\d+)$/.test(name)) return name;
      const heading = name === item.site?.split(":")[0] ? column("site_heading") : null;
      return locationLabel(name, heading) + " (" + name + ")";
    });
    add(tr("יעדים אפשריים", "Candidates"), options.join(" · ") ||
      tr("אין חלופות מתועדות", "No candidates recorded"), "evidence-candidates");
    add(tr("שיטת הבדיקה", "Method"), tr(...reports[type].method));
    add(tr("תוצאת הבדיקה", "Machine result"), tr(...machineLabels[item.result]));
    add(tr("הסבר אפשרי", "Possible reason"), tr(...explanations[item.explanation]));
    add(tr("בדיקה אנושית", "Human review"), tr("אין הכרעה ברשומה זו", "No decision in this record"));
    add(tr("מזהה הממצא", "Finding ID"), item.id, "finding-id");
    if (meta.proof_digest && data.verified && ["internal","external"].includes(type)) {
      add(tr("קלט לריצת Lean מתועדת", "Recorded Lean inputs"), meta.proof_digest.slice(0, 12) + "…");
    }
    const sources = el("div", null, "evidence-sources");
    const csv = $("#raw-report").href.replace("/blob/main/", "/blob/" + (meta.csv_commit || "main") + "/") + "#L" + item.line;
    details.push(csv);
    if (column("knesset_id")) sources.append(link(knesset(column("knesset_id")), tr("מאגר הכנסת", "Knesset registry")));
    if (item.revision) {
      const url = "https://he.wikisource.org/w/index.php?oldid=" + item.revision;
      sources.append(link(url, tr("גרסת ויקיטקסט ", "Wikisource revision ") + item.revision, "pinned-source"));
      details.push(url);
    } else {
      sources.append(el("p", tr("אין גרסת ויקיטקסט מזוהה לרשומה זו.", "No pinned Wikisource revision for this record.")));
    }
    sources.append(link(csv, tr("שורת CSV מספר ", "CSV line ") + item.line, "evidence-csv"));

    const review = el("div", null, "evidence-review");
    const consent = el("input");
    consent.type = "checkbox";
    const choice = el("label");
    choice.append(consent, tr("ארצה קרדיט באתר אם הבדיקה תתקבל", "Credit me on the site if my review is accepted"));
    const draft = evidenceLink(type, row, details);
    consent.onchange = () => { draft.href = evidenceLink(type, row, details, consent.checked).href; };
    review.append(el("p", tr("השוו לנוסח הרשמי לפני שליחה. רק שליחה ב־GitHub תפרסם את הדיווח עם שם המשתמש שלכם.",
      "Check the official text first. GitHub publishes your review under your username only when you submit it.")), choice, draft);
    card.append(fieldsList, sources, review);
    return card;
  }

  function evidenceGroup(type, row, meta, items) {
    const group = el("div");
    group.append(el("h3", tr(...reports[type].label)), el("p", tr(...reports[type].reason)));
    const record = el("div");
    if (items.length > 1) {
      const bar = el("div", null, "evidence-pager");
      const previous = el("button", tr("הקודם", "Previous"));
      const next = el("button", tr("הבא", "Next"));
      const select = el("select");
      select.setAttribute("aria-label", tr("בחירת רשומה", "Choose record"));
      items.forEach((item, i) => select.add(new Option((i + 1) + tr(" מתוך ", " of ") + items.length, i)));
      function show(i) {
        select.selectedIndex = i;
        previous.disabled = i === 0;
        next.disabled = i === items.length - 1;
        record.replaceChildren(evidenceRecord(type, row, meta, items[i]));
      }
      previous.onclick = () => { show(select.selectedIndex - 1); select.focus(); };
      next.onclick = () => { show(select.selectedIndex + 1); select.focus(); };
      select.onchange = () => show(select.selectedIndex);
      bar.append(previous, select, next);
      group.append(bar);
      show(0);
    } else {
      record.append(evidenceRecord(type, row, meta, items[0]));
    }
    group.append(record);
    return group;
  }

  async function showEvidence(type, row) {
    const dialog = $("#evidence");
    const status = el("p", tr("טעינת אסמכתאות…", "Loading evidence…"));
    status.setAttribute("role", "status");
    $("#evidence-content").replaceChildren(status);
    dialog.showModal();
    dialog.scrollTop = 0;
    // Original row identity survives search and pagination, including duplicate values.
    const index = data[type].rows.indexOf(row);
    // Keep the 25-group and 250-citation page boundaries in sync with batches().
    let part = 0, slot = 0, count = 0;
    for (let i = 0; i <= index; i++) {
      const size = type === "external" ? data.external.rows[i][2] : 1;
      if (slot && (slot === pageSize || count + size > 250)) {
        part++;
        slot = count = 0;
      }
      count += size;
      slot++;
    }
    try {
      const response = await fetch("data/evidence/" + type + "-" + part + ".json" + version);
      if (!response.ok) throw Error(response.status);
      const meta = await response.json();
      const items = meta.groups?.[slot - 1];
      if (!dialog.open || !status.isConnected) return;
      if (meta.version !== 1 || meta.type !== type || meta.page !== part ||
          meta.snapshot !== data.counts.latest_revision ||
          !(meta.csv_commit === null || /^[a-f0-9]{40}$/.test(meta.csv_commit)) ||
          !(meta.proof_digest === null || /^[a-f0-9]{64}$/.test(meta.proof_digest)) ||
          !Array.isArray(meta.groups) || !Array.isArray(items) || !items.length ||
          (type === "external" && items.length !== row[data.external.head.indexOf("references")]) ||
          items.some(item =>
            typeof item.id !== "string" || !item.id || !Number.isSafeInteger(item.line) || item.line < 2 ||
            (item.revision !== null && (!Number.isSafeInteger(item.revision) || item.revision < 1)) ||
            !Array.isArray(item.candidates) || item.candidates.some(c => typeof c !== "string") ||
            !Object.hasOwn(machineLabels, item.result) ||
            !Object.hasOwn(explanations, item.explanation))) throw Error("Invalid evidence");
      if (items.some(item => type === "external" ? item.citation !== row[0]
          : type !== "coverage" && item.instrument !== row[0])) throw Error("Stale evidence");
      const group = evidenceGroup(type, row, meta, items);
      status.className = "sr";
      status.textContent = tr("האסמכתאות נטענו", "Evidence loaded");
      status.after(group);
    } catch {
      status.replaceChildren(tr("לא ניתן לטעון את האסמכתאות. ", "Evidence unavailable. "),
        link($("#raw-report").href, tr("לדוח המלא (CSV)", "Open the full report (CSV)"), "link"));
    }
  }

  function evidenceButton(type, row) {
    const button = el("button", tr("עיון במקור", "View evidence"), "view-evidence");
    button.type = "button";
    button.setAttribute("aria-haspopup", "dialog");
    button.setAttribute("aria-label", button.textContent + " · " + row[0]);
    button.onclick = () => showEvidence(type, row);
    return button;
  }

  function renderReports() {
    const group = $("#categories");
    const select = $("#type");
    const requested = params.get("type");
    const type = select.value || (Object.hasOwn(reports, requested) && data[requested]?.rows ? requested : "internal");
    group.replaceChildren();
    select.replaceChildren();
    for (const [key, report] of Object.entries(reports)) {
      if (!data[key]?.rows) continue; // CSV-only reports have no interactive table.
      const name = tr(...report.label);
      const number = fmt(data[key].rows.length);
      const option = new Option(name + " (" + number + ")", key);
      select.add(option);
      const item = link("?type=" + key, name);
      if (key === type) item.setAttribute("aria-current", "page");
      item.append(el("span", number));
      group.append(item);
    }
    select.value = type;
    const report = reports[type];
    $("#raw-report").href = resultsBase + report.csv;
    $("#heading").textContent = tr(...report.label);
    $("#about").textContent = tr(...report.reason);
    $("#scope").replaceChildren(reportScope(type));
    const kind = $("#kind");
    const lean = type === "internal" || type === "external";
    kind.className = lean && data.verified ? "proved" : "";
    kind.textContent = tr(...report.method);
    if (lean) kind.append(data.verified
      ? tr(" · תיעוד ריצה קודמת", " · recorded run")
      : tr(" · הריצה לא אומתה", " · run unconfirmed"));
    const head = data[type].head;
    const details = {site: "source_line", reference_text: "attribution", cited_section: "target_context"};
    const hidden = new Set([...Object.values(details), "site_heading", "target_heading"]);
    columns = head.flatMap((field, i) => hidden.has(field) ? [] : [{
      title: tr(...fields[field]),
      cls: ["times", "references", "citing_instruments"].includes(field) ? "num" : field,
      value: row => {
        const value = field === "site"
          ? locationLabel(row[i], row[head.indexOf("site_heading")])
          : findingCell(field, row[i]);
        const extra = details[field];
        const note = row[head.indexOf(extra)];
        if (!note) return value;
        const combined = el("span");
        let description;
        if (extra === "target_context") {
          if (note.includes("|")) {
            description = row[head.indexOf("site_heading")].startsWith("נספח")
              ? tr("גוף החוק או הנספח", "Body or this annex")
              : tr("גוף החוק או התוספת", "Body or this schedule");
          } else {
            description = locationLabel(note, row[head.indexOf("target_heading")]);
          }
        } else {
          description = tr(...fields[extra]) + " " + note;
        }
        combined.append(value, el("small", description));
        return combined;
      }
    }]);
    rows = data[type].rows;
  }

  function renderLaws() {
    const filters = {
      internal: r => r[5], external: r => r[6], clear: r => !r[5] && !r[6]
    };
    const sorts = {
      name: (a, b) => a[1].localeCompare(b[1], "he"),
      sections: (a, b) => b[3] - a[3],
      flags: (a, b) => (b[5] + b[6]) - (a[5] + a[6])
    };
    columns = [
      { title: tr("דבר חקיקה", "Instrument"), cls: "instrument", value: r => r[1] || r[0] },
      { title: tr("סעיפים", "Sections"), cls: "num", value: r => fmt(r[3]) },
      { title: tr("בדיקות Lean", "Lean lookups"), cls: "num", value: r => fmt(r[4]) },
      { title: tr("הפניות פנימיות ללא התאמה", "Unmatched internal refs"), cls: "num flag", value: r => r[5] || "—" },
      { title: tr("שמות שלא זוהו", "Unresolved titles"), cls: "num flag", value: r => r[6] || "—" },
      { title: tr("אפשרויות", "Actions"), cls: "source" }
    ];
    rows = data.filter(filters[$("#filter").value] || (() => true));
    rows.sort(sorts[$("#sort").value] || ((a, b) => b[4] - a[4]));
  }

  function urlFor(n) {
    const url = new URL(location.href);
    for (const input of document.querySelectorAll(".browse input[id], .browse select[id]")) {
      if (input.value) url.searchParams.set(input.id, input.value);
      else url.searchParams.delete(input.id);
    }
    if (exactSpelling) url.searchParams.set("exact", "1");
    else url.searchParams.delete("exact");
    if (n > 1) url.searchParams.set("page", n);
    else url.searchParams.delete("page");
    return url;
  }

  function pager(pages) {
    const bar = el("div", null, "pager");
    bar.setAttribute("role", "navigation");
    bar.setAttribute("aria-label", tr("עמודים", "Pages"));
    function go(n, text) {
      const item = link(urlFor(n), text);
      if (page === n) item.setAttribute("aria-current", "page");
      item.addEventListener("click", e => {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        page = n;
        draw();
        results.focus({preventScroll: true});
        results.scrollIntoView({block: "start"});
      });
      bar.append(item);
    }
    if (page > 1) go(page - 1, tr("הקודם", "Prev"));
    let previous = 0;
    for (let n = 1; n <= pages; n++) {
      if (n !== 1 && n !== pages && Math.abs(page - n) > 1) continue;
      if (n - previous > 1) bar.append(el("span", "…"));
      go(n, fmt(n));
      previous = n;
    }
    if (page < pages) go(page + 1, tr("הבא", "Next"));
    return bar;
  }

  function tableFor(visible) {
    const table = el("table");
    const head = table.createTHead().insertRow();
    for (const col of columns) {
      const th = el("th", col.title, col.cls);
      if (laws && col.cls === "source") th.replaceChildren(el("span",col.title,"sr"));
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    for (const row of visible) {
      const line = body.insertRow();
      for (const col of columns) {
        if (laws && col.cls === "source") {
          lawActions(row,line);
          continue;
        }
        const cell = line.insertCell();
        cell.className = col.cls;
        const value = col.value(row);
        const content = el("bdi");
        const instrument = laws && col.cls === "instrument";
        content.append(instrument ? link(wiki(row[0]),value,"law-title") : value);
        if (!laws && col === columns[0]) {
          const type = $("#type").value;
          content.append(evidenceButton(type, row), evidenceLink(type, row));
        }
        if (instrument && matchedAliases.has(row)) {
          const hint = el("small", tr("נמצא לפי ", "Matched on "));
          hint.append(el("bdi", matchedAliases.get(row)));
          content.append(hint);
        }
        if (instrument && matchedText.has(row) &&
            (row[0].includes("/") || topicMatches.get(row[2])?.length !== 1))
          content.append(evidenceText(matchedText.get(row)));
        cell.append(el("span", col.title, "cell-label"), content);
      }
    }
    const box = el("div", null, "panel tablebox");
    box.append(table);
    return box;
  }

  function draw() {
    if (!data) return;
    // Vocalized צַוָּאָה uses a single vav where unpointed צוואה uses two.
    const query = normalize(laws ? q.value.replace(/צ[ַָּ]+ו[ָּ]+א[ַָ]*ה/g, "צוואה") : q.value);
    const terms = query.split(" ").filter(Boolean);
    showSpellings(query);
    if (laws) $("#sort").options[0].textContent = query ? tr("לפי התאמה", "Best match") :
      tr("הכי הרבה הפניות", "Most references");
    const tests = terms.map(term => searchTest(term));
    const filtered = laws ? filterArea(searchLaws(query, terms, tests)) : !terms.length ? rows : rows.filter(row => {
      const index = normalize(row.join(" ") + " " + row.map(label).join(" "));
      return tests.every(test => test(index));
    });
    const pages = Math.ceil(filtered.length / pageSize);
    if (!laws || pending !== "loading") page = Math.max(1, Math.min(pages, Math.trunc(page)));
    const startReview = laws && !lastSearch && params.get("view")==="review";
    const url = urlFor(page);
    if (startReview) url.searchParams.delete("view");
    if (lastSearch !== url.search) expanded.clear();
    if (startReview && query && filtered.length===1) expanded.set(filtered[0],null);
    lastSearch = url.search;
    history.replaceState(null, "", url);
    const start = (page - 1) * pageSize;
    const visible = filtered.slice(start, start + pageSize);
    const line = el("div", null, "result-line");
    const count = el("span");
    count.setAttribute("role", "status");
    if (visible.length) {
      count.append(el("bdi", fmt(start + 1) + "–" + fmt(start + visible.length)),
        tr(" מתוך ", " of "), fmt(filtered.length), " ",
        laws ? tr("תוצאות", "results") : tr(...reports[$("#type").value].unit));
    }
    line.append(count);
    if (q.value || $("#filter")?.value || area) {
      const clear = el("button", tr("ניקוי סינון", "Clear filters"), "link");
      clear.onclick = () => {
        q.value = "";
        exactSpelling = false;
        if (laws) $("#filter").value = areaSelect.value = area = "";
        reset();
        q.focus();
      };
      line.append(clear);
    }
    results.replaceChildren(line);
    if (laws && pending) {
      const hint = pending === "loading"
        ? tr("מחפשים גם בגוף הטקסט…", "Searching source texts…")
        : tr("חיפוש בתוכן אינו זמין כרגע. מוצגות התאמות לשמות בלבד.", "Text search is unavailable. Showing title matches only.");
      count.append(visible.length ? " · " : "",hint);
      if (!visible.length) return;
    }
    if (visible.length) {
      results.append(tableFor(visible));
      if (pages > 1) results.append(pager(pages));
    } else {
      count.textContent = tr("אין תוצאות", "No results");
      const hint = laws ? tr("נסו מילה בעברית בת שלוש אותיות לפחות או הסירו מסננים.", "Try a Hebrew word of at least three letters or clear the filters.")
        : tr("נסו שם קצר יותר או הסירו מסננים.", "Try a shorter Hebrew title or clear the filters.");
      results.append(el("div", hint, "panel message"));
    }
  }

  function refresh() {
    if (!data) return;
    if (laws) renderLaws();
    else renderReports();
    draw();
  }
  function reset() {
    page = 1;
    refresh();
  }
  q.value = params.get("q") || "";
  q.addEventListener("input", () => {
    if (!q.value.trim()) exactSpelling = false;
    page = 1;
    draw();
  });
  document.querySelectorAll(".browse select").forEach(input => {
    if (laws && params.has(input.id)) {
      input.value = params.get(input.id);
      if (input.selectedIndex < 0) input.selectedIndex = 0;
    }
    input.addEventListener("change", () => {
      if (input === areaSelect) area = input.value;
      if (!laws) { q.value = ""; exactSpelling = false; }
      reset();
    });
  });
  results.textContent = tr("טוען נתונים…", "Loading…");
  document.addEventListener("langchange", refresh);
  const version = new URL(import.meta.url).search;
  const records = fetch((laws ? "data/laws.json" : "data/results.json") + version)
    .then(response => {
      if (!response.ok) throw Error(response.status);
      return response.json();
    });
  // A missing spelling file must leave literal titles, aliases and reports usable.
  const spellingIndex = Promise.all([
    import("./hebrew-spelling.js" + version), readSearchFile("spelling"),
    readSearchFile("families").catch(() => undefined)
  ]).then(([module, index, reviewed]) => module.createSpellingSearch(index, reviewed))
    .catch(() => ({spellings: word => [word], spellingPattern: () => null}));
  // Without the areas file the search works as before and hides the filter.
  const areaIndex = laws && fetch("data/areas.json" + version)
    .then(response => response.ok ? response.json() : null).catch(() => null);
  Promise.all([records, spellingIndex, areaIndex])
    .then(([payload, index, tags]) => {
      data = payload;
      spelling = index;
      areas = tags;
      if (laws) {
        indexLaws();
        indexAreas();
      }
      refresh();
    })
    .catch(error => {
      console.error(error);
      results.replaceChildren(link(location.href, tr("טעינת הנתונים נכשלה. נסו שוב", "Unable to load data. Try again"), "link"));
    });
})();
