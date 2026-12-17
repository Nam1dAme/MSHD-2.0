const { chromium } = require("playwright"),
  assert = require("node:assert/strict"),
  fs = require("node:fs");
const shotDir = process.env.UPDATE_EVIDENCE === "1" ? "evidence" : "tmp/screenshots";
fs.mkdirSync(shotDir, { recursive: true });
const launch = async () => {
  const opts = { headless: true };
  if (process.env.PLAYWRIGHT_CHANNEL) opts.channel = process.env.PLAYWRIGHT_CHANNEL;
  try {
    return await chromium.launch({ channel: "chrome", ...opts });
  } catch {
    return await chromium.launch({ headless: true });
  }
};
(async () => {
  const browser = await launch();
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    // 收集浏览器脚本异常，避免只验证界面元素是否存在。
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.setDefaultTimeout(6000);
    await p.goto(process.env.BASE_URL || "http://127.0.0.1:8066");
    await p.waitForSelector("[data-id]");
    await p.waitForTimeout(300);
    await p.screenshot({ path: shotDir + "/overview.png", fullPage: true });
    const click = (q) => p.locator(q).first().click();
    await click("[data-id]");
    await p.waitForSelector("#desc");
    await click("#close");
    await click("#translate");
    await click("#codec button.primary");
    await p.waitForSelector("#use");
    assert.match(await p.innerText("#result"), /果洛新村/);
    await p.screenshot({ path: shotDir + "/decode.png" });
    await click("#build");
    await p.fill("#term", "632626200206");
    await click("#lookup");
    await p.waitForFunction(() => document.querySelector("#locationsList").options.length > 0);
    await click("#codec .primary");
    await p.waitForSelector("#use");
    await click("#close");
    await click('[data-cat="5"]');
    await p.waitForFunction(() =>
      [...document.querySelectorAll(".badge")].every((x) => x.textContent === "次生灾害"),
    );
    await click("#showFilters");
    await click("#reset");
    await p.selectOption("[name=carrier]", "1");
    await p.waitForFunction(() => document.querySelectorAll("[data-id]").length === 1);
    await click("#hideSide");
    await click("[data-id]");
    await p.waitForSelector("#preview img");
    assert.ok(await p.locator("#preview img").evaluate((i) => i.naturalWidth > 0));
    await click("#close");
    await click("#showFilters");
    await click("#reset");
    await p.waitForFunction(() => document.querySelectorAll("[data-id]").length === 10);
    await click("#hideSide");
    await click("#next");
    await p.waitForFunction(() =>
      document.querySelector("#pageInfo").innerText.includes("第 2"),
    );
    await click("#add");
    await click('[data-tab="sheet"]');
    await p.waitForSelector("#file");
    await click("#close");
    await click("#audit");
    await p.waitForSelector("#expire");
    await click("#close");
    // 切换到手机宽度，表格可局部滚动，但整页不能横向溢出。
    await p.setViewportSize({ width: 390, height: 844 });
    await click("#showFilters");
    await click("#reset");
    await click("#hideSide");
    await p.waitForTimeout(500);
    await p.screenshot({ path: shotDir + "/mobile.png", fullPage: true });
    assert.equal(await p.evaluate(() => document.documentElement.scrollWidth), 390);
    assert.deepEqual(errors, []);
    console.log(
      "PASS Chrome desktop and mobile: dashboard, detail, decode, encode, regions, filters, image, pagination, upload form, audit, mobile width",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
