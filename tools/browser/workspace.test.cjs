// Exercise the production guest UI with local assets and an in-memory reviewer.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright-core");
const root = path.resolve(__dirname, "../..");
const origin = "https://workspace.test";
const evidence = JSON.parse(fs.readFileSync(path.join(root, "docs/data/evidence/duplicates-0.json")));
const record = {...evidence.groups[0][0], label:["מספר סעיף חוזר","Repeated number"],
  row:{section:"20", times:2}, snapshot:evidence.snapshot, title:evidence.groups[0][0].instrument};

async function historyFixture(t, language) {
  const browser = await chromium.launch({channel:"chrome"});
  t.after(() => browser.close());
  const page = await browser.newPage({viewport:{width:360,height:800}});
  page.setDefaultTimeout(5000);
  const job = {id:"a".repeat(32), title:record.title, kind:"finding", findingId:record.id, finding:record,
    state:"in_review", version:1, report:{text:"Test only",source:"Original source"}, feedback:[], problems:{}};
  const data = {rows:[job], reads:0, fail:false, writes:[], errors:[]};
  page.on("pageerror", e => data.errors.push(e.message));
  t.after(() => {
    assert.deepEqual(data.errors,[]);
    assert.deepEqual(data.writes,[]);
  });
  await page.route("**/*", async route => {
    const req = route.request(), url = new URL(req.url()), key = url.pathname;
    if (url.origin === origin && key === "/submissions/" + job.id + "/read" && req.method() === "POST" &&
        job.receipt && req.postDataJSON().receipt === job.receipt) {
      data.ack = job.receipt;
      job.unread = 0;
      delete job.receipt;
      delete job.unreadIndices;
      return route.fulfill({json:{unread:0}});
    }
    if (req.method() !== "GET") data.writes.push(key);
    if (url.origin !== origin || req.method() !== "GET") return route.abort();
    if (key === "/" || key === "/intake.js" || key === "/intake.css")
      return route.fulfill({path:path.join(root, "intake/static", key === "/" ? "index.html" : key)});
    if (key === "/mode") return route.fulfill({json:{public:true, preview:false, session:true}});
    if (key === "/submissions/" + job.id) return route.fulfill({json:job});
    if (key !== "/submissions") return route.abort();
    data.reads++;
    if (data.fail) return route.fulfill({status:503,json:{error:"Temporary failure"}});
    if (data.hold) await data.hold;
    return route.fulfill({json:{credit:"", submissions:data.rows}});
  });
  await page.clock.install({time:new Date("2026-01-01T10:00:00Z")});
  await page.clock.pauseAt(new Date("2026-01-01T10:00:05Z"));
  await page.goto(origin + "/?lang=" + language + "#history");
  await page.waitForSelector("#history button");
  return {page,job,data};
}

test("unread counts survive preview, translation and refresh, then clear per opened review", async t => {
  const {page,job,data} = await historyFixture(t,"he");
  const second = {id:"c".repeat(32),title:"Section",state:"changes_requested",unread:1,
    latestReply:{author:"Reviewer",count:1,text:"Check the definition."}};
  data.rows.push(second);
  job.feedback = [{author:"Owner",text:"First",current:true},{author:"Owner",text:"Second",current:true}];
  job.latestReply = {author:"Owner",count:2,text:"Second"};
  Object.assign(job,{state:"feedback",unread:2,unreadIndices:[0,1],receipt:"first-set"});
  await page.clock.fastForward(15000);
  await page.waitForSelector("#inbox .unread-badge");
  assert.equal(await page.innerText("#inbox .unread-badge"),"3");
  assert.equal(await page.getAttribute("#mySubmissions .unread-badge","aria-label"),"3 תגובות חדשות");
  await page.click("#inbox");
  assert.equal(await page.evaluate(() => document.activeElement.id),"mySubmissions");
  await page.click("#lang");
  await page.click("#refresh");
  await page.getByText("2 new replies · Owner").waitFor();
  assert.equal(await page.getAttribute("#inbox .unread-badge","aria-label"),"3 new replies");
  assert.equal(data.ack,undefined);
  await page.locator("#history button").first().click();
  await page.waitForSelector("#feedback .note");
  await page.waitForSelector('#back .unread-badge[aria-label="1 new reply"]');
  assert.equal(data.ack,"first-set");
  assert.equal(await page.innerText("#trackReport .unread-badge"),"1");
  await page.click("#back");
  await page.getByText("Latest reply · Owner · (2)").waitFor();
  assert.equal(await page.locator("#history .unread").count(),1);
  await page.reload();
  await page.waitForSelector("#inbox .unread-badge");
  assert.equal(await page.innerText("#inbox .unread-badge"),"1");
  second.unread = 0;
  Object.assign(job,{unread:1,unreadIndices:[2],receipt:"another-set"});
  job.feedback.push({author:"Owner",text:"Third",current:true});
  job.latestReply = {author:"Owner",count:3,text:"Third"};
  await page.click("#refresh");
  await page.getByText("Third",{exact:true}).waitFor();
  await page.locator("#history button").first().click();
  await page.waitForSelector("#findingPanels");
  await page.waitForSelector("#back .unread-badge",{state:"detached"});
  assert.equal(data.ack,"another-set");
  assert.equal(await page.locator(".unread-badge").count(),0);
});

test("a different submission gets a reply while writing with no focus or text loss", async t => {
  const {page,job,data} = await historyFixture(t,"he");
  const other = {id:"d".repeat(32),title:"Section",state:"in_review"};
  data.rows.push(other);
  await page.click("#refresh");
  await page.getByText("Section",{exact:true}).waitFor();
  job.state = "closed";
  await page.locator("#history button").first().click();
  await page.waitForSelector("#findingPanels");
  other.unread = 1;
  await page.clock.fastForward(15000);
  await page.waitForSelector("#back .unread-badge");
  assert.equal(await page.getAttribute("#back .unread-badge","aria-label"),"תגובה חדשה");
  assert.equal(data.ack,undefined);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),360);
  job.state = "in_review";
  await page.click("#update");
  await page.fill("#reference","Unsaved correction");
  other.unread = 2;
  await page.clock.fastForward(15000);
  await page.waitForSelector('#back .unread-badge[aria-label="2 תגובות חדשות"]');
  assert.equal(await page.inputValue("#reference"),"Unsaved correction");
  assert.equal(await page.evaluate(() => document.activeElement.id),"reference");
  assert.equal(data.ack,undefined);
});

test("offscreen replies stay unread until visible, even if a later reply is already read", async t => {
  const {page,job,data} = await historyFixture(t,"en");
  const note = text => ({author:"Owner",text,current:true});
  job.feedback = [note("Already read. ".repeat(260)),note("Updated guidance"),note("Also read")];
  Object.assign(job,{state:"feedback",unread:1,unreadIndices:[1],receipt:"edited"});
  await page.click("#history button");
  await page.waitForSelector("#back .unread-badge");
  await page.clock.fastForward(15000);
  assert.equal(data.ack,undefined);
  await page.getByText(/Updated guidance/).scrollIntoViewIfNeeded();
  await page.waitForSelector("#back .unread-badge",{state:"detached"});
  assert.equal(data.ack,"edited");
});

test("Pages shows only the count on Findings and Review in both languages, with no stale digits", async t => {
  const browser = await chromium.launch({channel:"chrome"});
  t.after(() => browser.close());
  const production = "https://matanpaul.github.io";
  const url = production + "/lean-israel-law/";
  const endpoint = "https://volunteer-production-9d45eae4.up.railway.app/reply-count";
  for (const file of ["findings.html","review.html"]) {
    const page = await browser.newPage({viewport:{width:360,height:800}});
    page.setDefaultTimeout(5000);
    let count = 2;
    await page.route("**/*", async route => {
      const req = route.request(), target = new URL(req.url());
      if (target.href === endpoint) {
        assert.equal(req.headers().origin, production);
        assert.equal(req.headers().referer, undefined);
        return route.fulfill({json:{count},headers:{"Access-Control-Allow-Origin":production,
          "Access-Control-Allow-Credentials":"true"}});
      }
      if (!target.href.startsWith(url)) return route.abort();
      return route.fulfill({path:path.join(root,"docs",target.pathname.slice("/lean-israel-law/".length))});
    });
    await page.clock.install();
    await page.goto(url+file);
    const link = page.locator("#report-history, [data-history]");
    await link.locator(".reply-count").waitFor();
    assert.equal(await link.innerText(),"ההגשות שלי\n2");
    assert.equal(await link.locator(".reply-count").getAttribute("aria-label"),"2 תגובות חדשות");
    await page.click("#lang");
    assert.equal(await link.locator(".reply-count").getAttribute("aria-label"),"2 new replies");
    await page.click("#lang");
    assert.equal((await link.textContent()).trim(),"ההגשות שלי2");
    count = 0;
    await page.clock.fastForward(30000);
    await link.locator(".reply-count").waitFor({state:"detached"});
    assert.equal((await link.textContent()).trim(),"ההגשות שלי");
    assert.equal(new URL(await link.getAttribute("href")).hash,"#history");
    await page.close();
  }
});

test("visible history receives successive replies and status changes without a reload", async t => {
  const {page,job,data} = await historyFixture(t,"he");
  const row = page.locator("#history button");
  await row.focus();
  assert.match(await page.innerText("#historySync"), /אוטומטית/);
  // A quiet review must keep polling even when the initial response wasn't refreshing.
  data.fail = true;
  await page.clock.fastForward(15000);
  await page.waitForSelector("#syncError");
  assert.equal(await page.isVisible("#busy"),false);
  assert.equal(data.reads,2);
  data.fail = false;
  job.refreshing = true;
  await page.clock.fastForward(5000);
  await page.waitForSelector("#syncError",{state:"hidden"});
  job.refreshing = false;
  job.state = "feedback";
  job.latestReply = {author:"Reviewer",count:1,text:"Check <b>this</b>"};
  await page.clock.fastForward(2000);
  await page.getByText("Check <b>this</b>",{exact:true}).waitFor();
  assert.equal(await row.locator(".reply b").count(),0);
  assert.equal(await row.evaluate(node => node === document.activeElement),true);
  assert.match(await row.innerText(),/התקבלה תגובה מהצוות/);
  job.latestReply = {author:"Reviewer",count:2,text:"Second reply"};
  await page.clock.fastForward(15000);
  await page.getByText("Second reply").waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),360);
  job.state = "closed";
  await page.clock.fastForward(15000);
  await page.getByText("הדיווח נסגר",{exact:true}).waitFor();
  assert.equal(await page.isVisible("#historySync"),false);
  const reads = data.reads;
  await page.clock.fastForward(120000);
  assert.equal(data.reads,reads);
});

test("history resumes on visibility, follows section reviews and yields to navigation", async t => {
  const {page,job,data} = await historyFixture(t,"en");
  const setHidden = hidden => page.evaluate(value => {
    Object.defineProperty(document, "hidden", {configurable:true, value});
    document.dispatchEvent(new Event("visibilitychange"));
  },hidden);
  await setHidden(true);
  job.state = "closed";
  const section = {id:"c".repeat(32),title:"Section",state:"in_review"};
  data.rows.push(section);
  await page.clock.fastForward(60000);
  assert.equal(data.reads,1);
  await setHidden(false);
  await page.clock.runFor(1);
  await page.getByText("Section",{exact:true}).waitFor();
  section.state = "changes_requested";
  section.latestReply = {author:"Reviewer",count:1,text:"Please check the example."};
  await page.clock.fastForward(15000);
  await page.getByText("Please check the example.").waitFor();
  let release;
  data.hold = new Promise(resolve => { release = resolve; });
  const pending = page.waitForRequest(origin+"/submissions");
  await page.clock.fastForward(15000);
  await pending;
  await page.locator("#history button").first().click();
  await page.waitForSelector("#findingPanels");
  release();
  await page.clock.fastForward(30000);
  assert.ok(await page.isVisible("#findingPanels"));
  assert.ok(await page.isHidden("#workspace"));
  assert.ok(await page.isHidden("#syncError"));
});

test("a background reply preserves unsent text, focus and consent", async t => {
  const {page,job} = await historyFixture(t,"en");
  await page.click("#history button");
  await page.fill("#reference","My unsent correction");
  await page.focus("#reference");
  job.feedback = [{author:"Owner",text:"Thanks for checking!",current:true}];
  job.state = "feedback";
  await page.clock.fastForward(15000);
  await page.getByText(/Thanks for checking!/).waitFor();
  assert.ok(await page.locator("#reference").evaluate(node => node === document.activeElement));
  assert.equal(await page.inputValue("#reference"),"My unsent correction");
  assert.equal(await page.isChecked("#agree"),false);
  job.version++;
  job.report.source = "Other tab";
  await page.clock.fastForward(15000);
  await page.getByText(/This version changed/).waitFor();
  assert.equal(await page.inputValue("#reference"),"My unsent correction");
  assert.equal(await page.isVisible("#syncError"),false);
});

test("guest finding, consent, reviewer reply, correction, history, closure and mobile layout", async t => {
  const browser = await chromium.launch({channel:"chrome"});
  t.after(() => browser.close());
  const page = await browser.newPage();
  page.setDefaultTimeout(8000);
  const errors = [], writes = [];
  let job, session = false;
  page.on("pageerror", e => errors.push(e.message));
  await page.route("**/*", async route => {
    const req = route.request(), url = new URL(req.url());
    if (url.origin !== origin) return route.abort();
    const key = url.pathname;
    if (key === "/" || /^\/[\w.-]+\.(js|css)$/.test(key))
      return route.fulfill({path:path.join(root, "intake/static", key === "/" ? "index.html" : key)});
    if (key === "/mode") return route.fulfill({json:{public:true, preview:false, session}});
    if (key === "/findings/" + record.id) return route.fulfill({json:record});
    if (key === "/submissions") return route.fulfill({json:{credit:"", submissions:job ? [job] : []}});
    if (req.method() === "GET" && job && key === "/submissions/" + job.id) return route.fulfill({json:job});
    if (req.method() === "GET") return route.abort();
    const data = req.postDataJSON();
    writes.push([req.method(),key,data]);
    if (key === "/session") {
      session = true;
      return route.fulfill({json:{session}});
    }
    job = {id:"b".repeat(32), kind:"finding", finding:record, findingId:record.id, title:record.title,
      report:data.report, problems:{}, feedback:[], state:"in_review", version:(job?.version || 0)+1};
    return route.fulfill({status:202,json:job});
  });
  const link = origin + "/?lang=he&finding=" + record.id;
  await page.goto(origin+"/?lang=en#history");
  await page.waitForSelector("#history p");
  assert.equal(await page.evaluate(() => document.activeElement.id),"mySubmissions");
  assert.match(await page.innerText("#history"),/browser you used/);
  assert.match(await page.innerText("#browserInfo"),/No GitHub account or access key/);
  assert.equal(await page.getAttribute("#findings","href"),"https://matanpaul.github.io/lean-israel-law/findings.html?lang=en");
  await page.click("#lang");
  assert.match(await page.getAttribute("#findings","href"),/lang=he$/);
  assert.deepEqual(writes,[]);
  await page.goto(link);
  await page.waitForSelector("#findingPanels");
  assert.equal(await page.isVisible("#message"),false, await page.innerText("#message"));
  assert.equal(await page.innerText("#law"),record.title);
  assert.equal(await page.isVisible("#sectionPanels"),false);
  assert.equal(await page.isVisible("#login"),false);
  assert.equal(await page.getAttribute("#original","href"),"https://he.wikisource.org/w/index.php?oldid="+record.revision);
  assert.equal(await page.isVisible("#byline"),false);
  assert.ok(await page.isVisible("#reportAccess"));
  assert.match(await page.innerText("#reportAccess"),/אין צורך בחשבון GitHub/);
  assert.match(await page.innerText("#publication"),/בפומבי ב־GitHub.*בדיקה ואישור של הצוות.*לא כללתי מידע פרטי/);
  assert.equal(await page.innerText("#reportSend"),"פרסום הדיווח ושליחה לבדיקה");
  assert.match(await page.innerText("#tracking"),/ההגשות שלי.*באותו דפדפן/);
  assert.equal(await page.isVisible("#trackReport"),false);
  assert.equal(await page.isChecked("#agree"),false);
  for (const width of [320,390,860,1320]) {
    await page.setViewportSize({width,height:840});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),width);
  }
  await page.fill("#observations","בדיקה של שתי הכותרות");
  await page.check("#agree");
  await page.fill("#reference","מקור לבדיקה בלבד");
  assert.equal(await page.isChecked("#agree"),false);
  await page.click("#reportSend");
  assert.deepEqual(writes,[]);
  await page.click("#lang");
  assert.equal(await page.getAttribute("html","dir"),"ltr");
  assert.match(await page.innerText("#reportAccess"),/No GitHub account needed/);
  assert.match(await page.innerText("#publication"),/publicly on GitHub.*review and approve.*private information/);
  assert.equal(await page.innerText("#reportSend"),"Publish report for review");
  assert.match(await page.innerText("#tracking"),/My submissions.*same browser/);
  await page.check("#agree");
  await page.click("#reportSend");
  await page.getByText("Report sent for human review",{exact:true}).waitFor();
  assert.deepEqual(writes,[["POST","/session",{}],["POST","/findings",{finding:record.id,publish:true,
    report:{text:"בדיקה של שתי הכותרות",source:"מקור לבדיקה בלבד"}}]]);
  assert.ok(await page.isHidden("#reportAccess"));
  assert.equal(await page.isChecked("#agree"),false);
  await page.click("#trackReport");
  await page.waitForSelector("#history button");
  assert.equal(new URL(page.url()).hash,"#history");
  assert.equal(new URL(page.url()).search,"?lang=en");
  assert.match(await page.innerText("#history"),/Report sent for human review/);
  await page.click("#history button");
  await page.waitForSelector("#findingPanels");
  assert.equal(await page.innerText("#reportSend"),"Publish correction");
  job.state = "feedback";
  job.feedback = [{text:"Check the date <b>again</b>",author:"Reviewer",key:"",current:true}];
  await page.goto(link+"&size=1");
  await page.waitForSelector("#feedback .note");
  assert.match(await page.innerText("#feedback"),/<b>again<\/b>/);
  assert.equal(await page.locator("#feedback b").count(),0);
  await page.fill("#reference","Revised source and date");
  await page.check("#agree");
  await page.click("#reportSend");
  await page.getByText("הדיווח נשלח לבדיקה אנושית",{exact:true}).waitFor();
  assert.deepEqual(writes[2],["PATCH","/submissions/"+job.id,{publish:true,version:1,report:job.report}]);
  job.state = "closed";
  await page.click("#back");
  await page.waitForSelector("#history button");
  assert.match(await page.innerText("#history"),/הדיווח נסגר/);
  assert.ok(!page.url().includes("finding="));
  await page.reload();
  await page.click("#history button");
  await page.waitForSelector("#findingPanels");
  assert.equal(await page.inputValue("#reference"),"Revised source and date");
  assert.equal(await page.isVisible("#reportSend"),false);
  assert.equal(await page.isEditable("#observations"),false);
  await page.goto(origin+"/?lang=en&finding=invalid");
  await page.waitForSelector("#message");
  assert.equal(await page.isVisible("#reportForm"),false);
  assert.equal(writes.length,3);
  assert.deepEqual(errors,[]);
});

test("workspace requests five by default and respects explicit sizes", async t => {
  const {page} = await historyFixture(t, "en");
  const offers = [];
  await page.route(origin + "/tasks?*", route => {
    offers.push(new URL(route.request().url()).searchParams.get("size"));
    return route.fulfill({json:{title:"Example", sections:[], keys:[]}});
  });
  for (const [query, expected] of [["","5"],["&size=1","1"],["&size=10","10"]]) {
    await page.goto(origin + "/?lang=en" + query);
    await page.waitForSelector("#pick");
    assert.equal(await page.getAttribute('#sizes [aria-pressed="true"]', "value"), expected);
    await page.click("#pick");
    await page.waitForSelector("#offer");
    assert.equal(offers.at(-1), expected);
  }
  assert.deepEqual(offers, ["5","1","10"]);
});

test("draft lock clears both tabs and unlocks once for the browser", async t => {
  const browser = await chromium.launch({channel:"chrome"});
  t.after(() => browser.close());
  const context = await browser.newContext({viewport:{width:390,height:840}});
  context.setDefaultTimeout(8000);
  let state = "off", phrase;
  const saves=new Map();
  const urls=["https://example.org/private-one","https://example.org/private-two"];
  const unexpected=[];
  const errors = [];
  context.on("page", page => page.on("pageerror", error => errors.push(error.message)));
  await context.route("**/*", async route => {
    const req = route.request(), url = new URL(req.url()), key = url.pathname;
    if (url.origin !== origin) return route.abort();
    if (key === "/mode") return route.fulfill({json:{public:true,sectionAI:true,session:true,autosave:true,draftLock:state}});
    if (key === "/legal/context") return route.fulfill({json:{}});
    if (key === "/legal/autosave") {
      assert.equal(state==="locked",false);
      const data=req.postDataJSON();
      if(!data.state)return route.fulfill({json:saves.get(data.slot)});
      assert.ok(!JSON.stringify(data).includes("test phrase"));
      const revision=data.revision+1;
      saves.set(data.slot,{revision,state:data.state});
      return route.fulfill({json:{revision}});
    }
    if (key === "/legal/lock") {
      assert.equal(req.method(),"POST");
      const data=req.postDataJSON();
      if(data.action==="setup") phrase=data.passphrase;
      if(data.action==="unlock" && data.passphrase!==phrase) return route.fulfill({status:403,json:{}});
      if(data.action==="setup")assert.equal(saves.size,2);
      state=data.action==="unlock"?"open":"locked";
      return route.fulfill({json:{draftLock:state}});
    }
    if(key==="/legal" || /^\/[a-z-]+\.(js|css)$/.test(key))
      return route.fulfill({path:path.join(root,"intake/static",key==="/legal"?"legal.html":key)});
    if(req.method()!=="GET")unexpected.push(key);
    return route.abort();
  });
  const first=await context.newPage(), second=await context.newPage();
  for(const [page,lang] of [[first,"he"],[second,"en"]]){
    await page.goto(origin+"/legal?lang="+lang);
    await page.locator("#judgmentURL").waitFor();
  }
  await first.fill("#judgmentURL input",urls[0]);
  await first.getByRole("button",{name:"נעילת טיוטות"}).click();
  const secret="a test phrase for one profile";
  await first.fill("#lock-phrase",secret);
  await first.fill("#lock-confirm",secret);
  await second.fill("#judgmentURL input",urls[1]);
  await first.click("dialog .primary");
  for(const page of [first,second]){
    await page.locator("main.draft-lock").waitFor();
    assert.equal(await page.locator("#panel").count(),0);
    assert.ok(!await page.evaluate(()=>JSON.stringify(history.state).includes("private-")));
  }
  await second.reload();
  await second.fill("#lock-phrase",secret+"wrong");
  await second.click(".draft-lock .primary");
  await second.locator(".draft-lock [role=alert]").waitFor();
  await second.fill("#lock-phrase",secret);
  await second.click(".draft-lock .primary");
  for(const page of [first,second]) await page.locator("#judgmentURL").waitFor();
  assert.equal(await first.inputValue("#judgmentURL input"),urls[0]);
  assert.equal(await second.inputValue("#judgmentURL input"),urls[1]);
  await first.reload();
  await first.locator("#judgmentURL").waitFor();
  assert.equal(await first.inputValue("#judgmentURL input"),urls[0]);
  assert.deepEqual(unexpected,[]);
  assert.equal(await first.evaluate(()=>localStorage.length+sessionStorage.length),0);
  await second.getByRole("button",{name:"Lock drafts"}).click();
  assert.equal(await second.locator("#lock-phrase").count(),0);
  await second.click("dialog .primary");
  await first.locator("main.draft-lock").waitFor();
  assert.deepEqual(errors,[]);
});
