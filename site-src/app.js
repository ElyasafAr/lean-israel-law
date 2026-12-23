(() => {
  const root = document.documentElement;
  const toggle = document.querySelector("#lang");
  const menu = document.querySelector("#menu");
  const bar = document.querySelector(".bar");
  // A skip link moves focus without replacing the scenario or claim fragment.
  const main = document.getElementById("main");
  document.querySelector(".skip").addEventListener("click", event => {
    event.preventDefault();
    main.tabIndex = -1;
    main.focus({preventScroll:true});
    main.scrollIntoView();
  });

  function language(lang) {
    root.lang = lang;
    root.dir = lang === "he" ? "rtl" : "ltr";
    document.querySelectorAll("[data-en]").forEach(el => {
      if (!el.dataset.he) el.dataset.he = el.textContent;
      el.textContent = el.dataset[lang];
    });
    document.querySelectorAll("[data-placeholder]").forEach(el => {
      if (!el.dataset.original) el.dataset.original = el.placeholder;
      el.placeholder = lang === "en" ? el.dataset.placeholder : el.dataset.original;
    });
    document.dispatchEvent(new Event("langchange"));
  }

  // The guest workspace and Pages use different origins and cannot share a preference.
  const requestedLanguage = document.getElementById("report-history") && new URLSearchParams(location.search).get("lang");
  if (requestedLanguage === "en" || requestedLanguage === "he") language(requestedLanguage);
  else {
    try {
      if (localStorage.getItem("lil-lang") === "en") language("en");
    } catch {}
  }
  toggle.addEventListener("click", () => {
    language(root.lang === "he" ? "en" : "he");
    if (requestedLanguage) {
      const url = new URL(location.href);
      url.searchParams.set("lang", root.lang);
      history.replaceState(null, "", url);
    }
    try { localStorage.setItem("lil-lang", root.lang); } catch {}
  });

  const invite = document.getElementById("contribute");
  if (invite) {
    const button = invite.querySelector("[data-copy-task]");
    const status = invite.querySelector(".task-feedback");
    const repo = "https://github.com/matanpaul/lean-israel-law";
    const sizes = invite.querySelector(".task-size");
    const workspace = invite.querySelector("[data-workspace]");
    function updateWorkspace() {
      const url = new URL(workspace.href);
      url.searchParams.set("lang", root.lang);
      url.searchParams.set("size", sizes.querySelector("input:checked").value);
      workspace.href = url.href;
      const historyLink = document.querySelector("[data-history]");
      if (historyLink) historyLink.href = workspace.origin + "/?lang=" + root.lang + "#history";
    }
    updateWorkspace();
    document.addEventListener("langchange", updateWorkspace);
    sizes.addEventListener("change", updateWorkspace);
    function task() {
      const size = sizes.querySelector("input:checked").value;
      const single = size === "1";
      if (root.lang === "he") {
        const scope = single ? "סעיף אחד" : `${size} סעיפים קשורים מאותו חוק`;
        const batch = single ? "" : ` בשלב בחירת הסעיפים הריצו python3 tools/contribute.py start --size ${size} והכינו טיוטה נפרדת לכל סעיף להגשה יחד בבקשת משיכה אחת.`;
        return `עזרו לי לתרום ${scope} לפרויקט ${repo}. פתחו עותק נקי, קראו את AGENTS.md ובצעו את משימת ההתנדבות.${batch} השתמשו רק בכלים ובמינוי הקיימים שלי. הציגו לי בעברית את ${single ? "הטיוטה" : "כל הטיוטות"} ומה נבדק. בקשו אישור לפני כל פרסום ב־GitHub. אם אין גישה, החזירו לי את ${single ? "קובץ הטיוטה" : "קובצי הטיוטות"}.`;
      }
      const scope = single ? "one section" : `${size} related sections from the same law`;
      const batch = single ? "" : ` For the selection step, run python3 tools/contribute.py start --size ${size} and prepare one draft per section for a single pull request.`;
      return `Help me contribute ${scope} to ${repo}. Open a clean checkout, read AGENTS.md and follow the volunteer task.${batch} Use only my existing tools and subscription. Show me ${single ? "the draft" : "each draft"} and checks in plain English. Ask before posting anything on GitHub. If access is unavailable, give me the draft ${single ? "file" : "files"}.`;
    }
    const clearFeedback = () => status.replaceChildren();
    document.addEventListener("langchange", clearFeedback);
    sizes.addEventListener("change", clearFeedback);
    button.addEventListener("click", async () => {
      const text = task();
      try {
        await navigator.clipboard.writeText(text);
        if (text === task()) status.textContent = root.lang === "he"
          ? "ההנחיה הועתקה. עכשיו הדביקו אותה בשיחה חדשה עם העוזר."
          : "Copied. Paste it into a new chat with your coding assistant.";
      } catch {
        if (text !== task()) return;
        const field = document.createElement("textarea");
        field.readOnly = true;
        field.rows = 5;
        field.value = text;
        field.setAttribute("aria-label", button.textContent.trim());
        status.replaceChildren(root.lang === "he" ? "בחרו ״העתקה״ והדביקו את הטקסט בשיחה עם העוזר."
          : "Copy the selected text and paste it into your coding assistant.", field);
        field.focus();
        field.select();
      }
    });
  }

  function showMenu(show) {
    menu.setAttribute("aria-expanded", String(show));
    bar.classList.toggle("open", show);
  }
  menu.addEventListener("click", () => showMenu(!bar.classList.contains("open")));
  document.addEventListener("click", e => {
    if (!bar.contains(e.target) || e.target.closest("a")) showMenu(false);
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && bar.classList.contains("open")) {
      showMenu(false);
      menu.focus();
    }
  });
})();
