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
    await page.waitForSelector("#trend svg");
    assert.equal(await page.innerText(".brand b"), "震情台");
    assert.equal(await page.locator("#summary strong").count(), 4);
    assert.equal(await page.locator("#distribution .legend button").count(), 5);
    assert.equal(await page.locator("#list tr").count(), 10);
    await shot("灾情总览");
    await page.locator("#trend g").last().click();
    await page.waitForFunction(() => document.querySelectorAll("#chips [data-remove]").length === 3);
    assert.equal(await page.innerText("#count"), result.days.at(-1).n + " 条");
    await page.click('[data-remove="all"]');
    await page.waitForFunction(() => document.querySelector("#workspace:not([hidden])") && !document.querySelector("#chips button"));
    await page.locator("#distribution [data-kind]").first().click();
    await page.waitForSelector('[data-remove="category"]');
    assert.equal(await page.inputValue("#category"), "1");
    await page.click('[data-cat=""]');
    await page.waitForSelector("#list [data-id]");
    await page.locator("#list [data-id]").first().click();
    await page.waitForSelector("#history");
    assert.equal(await page.innerText("#count"), result.summary.total + " 条");
    assert.equal(await page.locator("code").allTextContents().then((v) => v.join("")), result.items[0].id);
    await shot("报送管理");
    await page.click("#next");
    await page.waitForFunction(() => document.querySelector("#pageInfo")?.innerText.includes("第 2 /"));
    await page.click("#showFilters");
    await page.selectOption("#carrier", "1");
    assert.equal(await page.isDisabled("#export"), true);
    await page.route("**/api/files/*", (route) => route.fulfill({ status: 404 }), { times: 1 });
    await page.click("#filters .primary");
    await page.locator("#detail").filter({ hasText: "附件加载失败" }).waitFor();
    await page.locator("#list button").first().click();
    await page.waitForFunction(() => document.querySelector("#detail img")?.naturalWidth > 0);
    await page.click("#history");
    await page.click("#close");
    await page.click("#log");
    await page.waitForSelector("#modal[open] dl");
    await page.click("#close");
    await page.click("#import");
    await page.waitForSelector("#modal[open] h3");
    await page.click("#close");
    const imageId = await page.locator("#list tr").first().getAttribute("data-row");
    for (const [status, hint] of [[403, "权限"], [503, "重试"], [200, "重试"]]) {
      await page.route(/\/api\/export\?/, (route) => route.fulfill({ status, contentType: "text/html" }), { times: 1 });
      await page.click("#export");
      await page.locator("#modal[open] #modalBody").filter({ hasText: hint }).waitFor();
      await page.click("#close");
      assert.equal(page.url(), base + "/design/index.html");
      assert.equal(await page.inputValue("#carrier"), "1");
      assert.equal(await page.locator("#list tr").first().getAttribute("data-row"), imageId);
    }
    const download = page.waitForEvent("download");
    await page.click("#export");
    const csv = fs.readFileSync(await (await download).path(), "utf8");
    assert.ok(csv.includes(imageId));
    assert.equal(csv.trim().split(/\r?\n/).length, 1 + await page.locator("#list tr").count());
    for (const [carrier, tag] of [["2", "audio"], ["3", "video"]]) {
      await page.selectOption("#carrier", carrier);
      await page.click("#filters .primary");
      await page.waitForFunction((tag) => document.querySelector("#detail " + tag)?.readyState >= 1, tag);
    }
    await page.route(/\/api\/reports\?/, (route) => route.fulfill({ status: 401 }), { times: 1 });
    await page.click("#refresh");
    await page.locator("#message").filter({ hasText: "没有访问权限" }).waitFor();
    for (const button of ["export", "log", "import"]) assert.equal(await page.isDisabled("#" + button), true);
    await page.click("#message button");
    await page.waitForFunction(() => document.querySelectorAll("#list tr").length === 10);
    await page.click("#showFilters");
    await page.click("#situation");
    await page.waitForSelector(".pin");
    assert.equal(await page.locator(".pin").count(), result.points.length);
    const labels = await page.locator(".pin span").allTextContents();
    assert.equal(new Set(labels).size, result.points.length);
    assert.equal(await page.locator("#summary strong").first().innerText(), String(result.summary.total));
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
    await page.click('[data-remove="all"]');
    await page.selectOption("#scenario", "normal");
    await page.waitForSelector(".pin");
    for (const width of [1366, 390]) {
      await page.setViewportSize({ width, height: 844 });
      for (const id of ["home", "situation", "manage"]) {
        if (width < 960) await page.click("#fold");
        await page.click("#" + id);
        await page.waitForSelector(id === "home" ? "#trend svg" : id === "situation" ? ".pin" : "#history");
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
        if (id === "situation" && width === 390) {
          assert.equal(await page.locator("#pointList button:visible").count(), result.points.length);
          assert.equal(await page.locator(".pin span:visible").count(), 0);
          await page.locator("#pointList button").first().click();
          await page.waitForSelector("#history");
          assert.equal(await page.inputValue("#q"), result.points[0].id);
        }
      }
    }
    assert.deepEqual(errors, []);
    console.log("PASS read-only preview, report, filters, media, export retries, permissions, map, states, viewport and offline checks");
  } finally {
    await browser.close();
  }
}
verify().catch((err) => { console.error(err); process.exitCode = 1; });
