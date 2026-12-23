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
