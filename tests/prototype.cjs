// Launch through docs/ui/preview.py --check on an isolated demo database.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");

async function verify() {
  const base = process.env.BASE_URL;
  assert.match(base || "", /^http:\/\/127\.0\.0\.1:\d+$/);
  const out = "tmp/c07";
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL || "chrome" });
  try {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
    const errors = [];
    const date = new Date().toLocaleDateString("sv-SE").replaceAll("-", "");
    const shot = (name) => {
      const prefix = `${out}/T01-10_C_M0_${name}_${date}_v`;
      let v = 1;
      while (fs.existsSync(prefix + v + ".png")) v++;
      return page.screenshot({ path: prefix + v + ".png", fullPage: true });
    };
    page.on("pageerror", (e) => errors.push(e.message));
    page.setDefaultTimeout(9000);
    await page.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === base) return route.continue();
      errors.push("External request");
      return route.abort();
    });
    await page.goto(base);
    await page.waitForSelector("[data-id]");
    await shot("原型首页");
    const config = await (await page.request.get(base + "/api/config")).json();
    assert.equal(config.demo, true);
    const blocked = await page.request.post(base + "/api/reports", { data: {} });
    assert.equal(blocked.status(), 403);
    const result = await (await page.request.get(base + "/api/reports?map=1")).json();
    await page.goto(base + "/design/index.html");
    await page.waitForSelector("#history");
    assert.equal(await page.innerText("#count"), result.summary.total + " 条");
    assert.equal(await page.locator("code").allTextContents().then((v) => v.join("")), result.items[0].id);
    await shot("报送管理");
    await page.click("#next");
    await page.waitForFunction(() => document.querySelector("#page").innerText.startsWith("2 /"));
    await page.selectOption("#carrier", "1");
    assert.equal(await page.isDisabled("#export"), true);
    await page.route("**/api/files/*", (route) => route.fulfill({ status: 404 }), { times: 1 });
    await page.click("#filters .primary");
    await page.locator("#detail").filter({ hasText: "附件加载失败" }).waitFor();
    await page.locator("#rows button").first().click();
    await page.waitForFunction(() => document.querySelector("#detail img")?.naturalWidth > 0);
    await page.click("#history");
    await page.click("#close");
    await page.click("#log");
    await page.waitForSelector("#modal[open] dl");
    await page.click("#close");
    await page.click("#import");
    await page.waitForSelector("#modal[open] h3");
    await page.click("#close");
    const imageId = await page.locator("#rows tr").first().getAttribute("data-id");
    for (const [status, hint] of [[403, "权限"], [503, "重试"], [200, "重试"]]) {
      await page.route(/\/api\/export\?/, (route) => route.fulfill({ status, contentType: "text/html" }), { times: 1 });
      await page.click("#export");
      await page.locator("#modal[open] #modalBody").filter({ hasText: hint }).waitFor();
      await page.click("#close");
      assert.equal(page.url(), base + "/design/index.html");
      assert.equal(await page.inputValue("#carrier"), "1");
      assert.equal(await page.locator("#rows tr").first().getAttribute("data-id"), imageId);
    }
    const download = page.waitForEvent("download");
    await page.click("#export");
    const csv = fs.readFileSync(await (await download).path(), "utf8");
    assert.ok(csv.includes(imageId));
    assert.equal(csv.trim().split(/\r?\n/).length, 1 + await page.locator("#rows tr").count());
    for (const [carrier, tag] of [["2", "audio"], ["3", "video"]]) {
      await page.selectOption("#carrier", carrier);
      await page.click("#filters .primary");
      await page.waitForFunction((tag) => document.querySelector("#detail " + tag)?.readyState >= 1, tag);
    }
    await page.route(/\/api\/reports\?/, (route) => route.fulfill({ status: 401 }), { times: 1 });
    await page.click("#refresh");
    await page.locator("#message").filter({ hasText: "没有访问权限" }).waitFor();
    for (const button of ["export", "log", "import"]) assert.equal(await page.isDisabled("#" + button), true);
    await page.click("button[type=reset]");
    await page.waitForFunction(() => document.querySelectorAll("#rows tr").length === 10);
    await page.click("#situation");
    await page.waitForSelector(".pin");
    assert.equal(await page.locator(".pin").count(), result.points.length);
    const labels = await page.locator(".pin span").allTextContents();
    assert.equal(new Set(labels).size, result.points.length);
    assert.equal(await page.locator("#totals strong").first().innerText(), String(result.summary.total));
    await page.waitForFunction(() => document.querySelector("#map canvas")?.width > 0);
    await shot("综合态势");
    await page.locator(".pin").first().click();
    await page.waitForSelector("#history");
    assert.equal(await page.inputValue("#q"), (await page.locator("code").allTextContents()).join(""));
    for (const [value, expected] of [["loading", "读取"], ["error", "失败"], ["denied", "权限"], ["empty", "没有匹配"]]) {
      await page.selectOption("#scenario", value);
      await page.locator("#message").filter({ hasText: expected }).waitFor();
      assert.equal(await page.isVisible("#workspace"), false);
      assert.equal(await page.isDisabled("#export"), true);
    }
    await page.selectOption("#scenario", "unlocated");
    await page.waitForSelector("#history");
    assert.match(await page.innerText("#detail"), /无法定位/);
    await page.click("#situation");
    await page.locator("#mapNotice").filter({ hasText: "缺少可用坐标" }).waitFor();
    assert.equal(await page.locator(".pin").count(), 0);
    await page.click("button[type=reset]");
    await page.waitForSelector(".pin");
    for (const width of [1366, 390]) {
      await page.setViewportSize({ width, height: 844 });
      for (const id of ["situation", "manage"]) {
        await page.click("#" + id);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      }
    }
    assert.deepEqual(errors, []);
    console.log("PASS read-only preview, report, filters, media, export retries, permissions, map, states, viewport and offline checks");
  } finally {
    await browser.close();
  }
}
verify().catch((err) => { console.error(err); process.exitCode = 1; });
