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
    document.querySelectorAll("a[data-legal]").forEach(link => {
      const address = new URL(link.href);
      address.searchParams.set("lang", lang);
      link.href = address.href;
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

  // Only the count is readable here. The workspace session is first-party only.
  const inbox = document.querySelector("#report-history, [data-history]");
  if (inbox && location.origin === "https://matanpaul.github.io") {
    if (!inbox.dataset.he) inbox.dataset.he = inbox.textContent;
    const endpoint = new URL("/reply-count", inbox.href);
    const badge = document.createElement("span");
    badge.className = "reply-count";
    badge.setAttribute("role", "status");
    let count = 0, timer, pending;
    function paintCount() {
      if (!count) { badge.remove(); return; }
      const he = root.lang === "he";
      const label = count === 1 ? (he ? "תגובה חדשה" : "1 new reply") :
        count + (he ? " תגובות חדשות" : " new replies");
      if (badge.title !== label) {
        badge.title = label;
        badge.setAttribute("aria-label", label);
        badge.textContent = count > 99 ? "99+" : count;
      }
      // Translating a link replaces its previous text and children.
      if (!badge.isConnected) inbox.append(badge);
    }
    async function checkCount() {
      clearTimeout(timer);
      pending?.abort();
      if (document.hidden) return;
      const controller = pending = new AbortController();
      try {
        const response = await fetch(endpoint, {credentials:"include", redirect:"error",
          referrerPolicy:"no-referrer", cache:"no-store",
          signal:AbortSignal.any([controller.signal, AbortSignal.timeout(12000)])});
        if (!response.ok) return;
        const data = await response.json();
        if (!controller.signal.aborted && Number.isSafeInteger(data.count) && data.count >= 0) {
          count = data.count;
          paintCount();
        }
      } catch {
        // The link still works when the workspace is offline or cookies are blocked.
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(checkCount, 30000);
      }
    }
    document.addEventListener("langchange", paintCount);
    document.addEventListener("visibilitychange", checkCount);
    window.addEventListener("pageshow", event => { if (event.persisted) checkCount(); });
    checkCount();
  }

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
        const batch = single ? " הריצו python3 tools/contribute.py start --size 1 כדי לבחור סעיף אחד." : ` בשלב בחירת הסעיפים הריצו python3 tools/contribute.py start --size ${size} והכינו טיוטה נפרדת לכל סעיף להגשה יחד בבקשת משיכה אחת.`;
        return `עזרו לי לתרום ${scope} לפרויקט ${repo}. פתחו עותק נקי, קראו את AGENTS.md ובצעו את משימת ההתנדבות.${batch} השתמשו רק בכלים ובמינוי הקיימים שלי. הציגו לי בעברית את ${single ? "הטיוטה" : "כל הטיוטות"} ומה נבדק. בקשו אישור לפני כל פרסום ב־GitHub. אם אין גישה, החזירו לי את ${single ? "קובץ הטיוטה" : "קובצי הטיוטות"}.`;
      }
      const scope = single ? "one section" : `${size} related sections from the same law`;
      const batch = single ? " Run python3 tools/contribute.py start --size 1 to select one section." : ` For the selection step, run python3 tools/contribute.py start --size ${size} and prepare one draft per section for a single pull request.`;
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
