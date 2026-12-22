// Run against an isolated preview. No access key, account or public writes.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const path = require("node:path");
const url = "http://127.0.0.1:" + (process.env.INTAKE_PORT || "8787");
const snapshots = process.env.INTAKE_SCREENSHOTS;

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage({viewport: {width: 1360, height: 880}});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.setDefaultTimeout(14000);
    await page.route("**/*", r => r.request().url().startsWith(url + "/") ? r.continue() : r.abort());
    const screenshot = async name => {
      if (snapshots) await page.screenshot({path: path.join(snapshots, name + ".png"), fullPage: true});
    };
    await page.goto(url);
    await page.waitForSelector("#preview");
    await page.waitForSelector("#workspace");
    await page.evaluate(() => document.fonts.ready);
    await screenshot("picker-he");
    assert.equal(await page.locator("html").getAttribute("dir"), "rtl");
    await page.click("#lang");
    assert.equal(await page.locator("html").getAttribute("dir"), "ltr");
    await screenshot("picker-en");
    await page.click("#sizes [value='5']");
    await page.click("#pick");
    await page.waitForSelector("#sample details:nth-child(5)");
    await page.click("#sizes [value='1']");
    await page.click("#pick");
    await page.waitForSelector("#offer:not([hidden])");
    const response = page.waitForResponse(r => r.url().endsWith("/claim"));
    await page.click("#claim");
    const job = await (await response).json();
    assert.equal(job.keys.length, 1);
    await page.waitForSelector("#edit");
    await screenshot("assignment");
    await page.click("#template");
    const drafts = JSON.parse(await page.inputValue("#brief"));
    const [key] = job.keys;
    const example = days => ({input:{flag:true, days}, supports:days === 14});
    Object.assign(drafts[key], {
      quote:job.sections[0].text.slice(0, 40), effect:"Preview test only.",
      limits:"Fictional condition for browser testing.", facts:{days:"Nat", flag:"Bool"},
      when:"flag and days <= 14", requires:"days < 15", examples:[example(14), example(12)]
    });
    await page.fill("#drafts", JSON.stringify(drafts));
    await page.click("#send");
    await page.waitForSelector("#feedback .error");
    assert.match(await page.innerText("#feedback"), /Example 2/);
    await page.click("#lang");
    await page.setViewportSize({width:390, height:844});
    await screenshot("correction-he");
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    drafts[key].examples[1] = example(15);
    await page.fill("#drafts", JSON.stringify(drafts));
    await page.click("#send");
    await page.waitForSelector(".status.good");
    await page.click("#back");
    await page.waitForSelector("#history button");
    await page.reload();
    await page.locator("#history button").first().click();
    await page.waitForSelector(".status.good");
    assert.equal(await page.locator("#message").isVisible(), false);
    for (const width of [320, 390, 820, 1360]) {
      await page.setViewportSize({width, height:844});
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
    }
    assert.deepEqual(errors, []);
    console.log("PASS: preview, language, batches, claim, invalid example, correction, reload, responsive layout");
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
