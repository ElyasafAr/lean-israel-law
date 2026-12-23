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
