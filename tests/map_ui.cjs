// 仅在临时正式库及新演示库执行。禁止请求站外资源，检查每个分类与跨视图切换。
const { chromium } = require("playwright"),
  assert = require("node:assert/strict"),
  fs = require("fs");
const shotDir = process.env.UPDATE_EVIDENCE === "1" ? "evidence" : "tmp/screenshots";
fs.mkdirSync(shotDir, { recursive: true });
const launch = async () => {
  const opts = process.env.PLAYWRIGHT_CHANNEL
    ? { channel: process.env.PLAYWRIGHT_CHANNEL }
    : { channel: "chrome" };
  try {
    return await chromium.launch(opts);
  } catch {
    return await chromium.launch();
  }
};
(async () => {
  const browser = await launch();
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 935 } });
    p.setDefaultTimeout(8500);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    await p.route("**/*", (route) => {
      const url = new URL(route.request().url());
      if (url.hostname === "127.0.0.1") return route.continue();
      errors.push(url.hostname);
      return route.abort();
    });
    const click = (s) => p.locator(s).first().click();
    const view = (k) => click("button[data-view=" + k + "]");
    const waitText = (s, v) =>
      p.waitForFunction(([s, v]) => document.querySelector(s)?.innerText.includes(v), [s, v]);
    const search = async (q) => {
      await p.fill("#q", q);
      await p.press("#q", "Enter");
    };
    const load = async (url) => {
      await p.goto(url);
      await waitText("#status", "服务在线");
    };
    const expectCount = (n) =>
      p.waitForFunction((n) => document.getElementById("count").textContent === n + " 条", n);
    await load(process.env.DEMO_URL);
    await expectCount(97);
    assert.equal(await p.locator("select[name=category]").count(), 0);
    assert.equal(await p.locator("#categories button:visible").count(), 6);
    await view("data");
    await p.screenshot({ path: shotDir + "/records.png" });
    await click("#next");
    await waitText("#pageInfo", "第 2");
    const kinds = ["震情", "人员伤亡及失踪", "房屋破坏", "生命线工程灾情", "次生灾害"];
    for (const [i, kind] of kinds.entries()) {
      await click('[data-cat="' + (i + 1) + '"]');
      await waitText("#chips", kind);
      await expectCount([17, 9, 27, 27, 17][i]);
      await waitText("#pageInfo", "第 1");
      assert.ok((await p.locator(".badge").allTextContents()).every((s) => s === kind));
    }
    await search("玛多县");
    await waitText("#chips", "玛多县");
    await click('[data-cat="3"]');
    await waitText("#chips", "房屋破坏");
    assert.ok((await p.innerText("#chips")).includes("玛多县"));
    const n = Number.parseInt(await p.innerText("#count"));
    assert.ok(n > 0 && n < 27);
    await view("map");
    await waitText("#located", n + " 条已定位");
    await click('[data-cat=""]');
    await expectCount(27);
    await waitText("#chips", "玛多县");
    await view("data");
    await click("#side details:last-of-type summary");
    const [dl] = await Promise.all([p.waitForEvent("download"), click("#csv")]);
    const lines = fs
      .readFileSync(await dl.path(), "utf8")
      .trim()
      .split("\n")
      .slice(1);
    assert.equal(lines.length, 27);
    assert.ok(lines.every((line) => line.includes("玛多县")));
    console.log(
      "PASS UI03 five categories, first page, combined search, linked map, table and 27-row CSV",
    );
    await click('[data-remove="all"]');
    await expectCount(97);
    await view("map");
    await waitText("#located", "97 条已定位");
    await p.waitForTimeout(500);
    assert.equal(await p.locator("#map .extent").count(), 3);
    assert.equal(await p.locator(".geoPoint").count(), 6);
    await waitText("#focusInfo", "15 / 40 / 80");
    await p.screenshot({ path: shotDir + "/map.png" });
    await click("#overview");
    await p.waitForTimeout(450);
    const inside = () =>
      p.evaluate(() => {
        const b = document.querySelector("#map").getBoundingClientRect();
        return [...document.querySelectorAll(".geoPoint")].filter((e) => {
          const r = e.getBoundingClientRect();
          return r.left > b.left && r.right < b.right && r.top > b.top && r.bottom < b.bottom;
        }).length;
      });
    assert.equal(await inside(), 6);
    assert.equal(await p.locator(".extent").count(), 6);
    assert.equal(await p.locator(".km").count(), 0);
    await p.screenshot({ path: shotDir + "/map-all.png" });
    await click('.geoPoint[title*="西安"]');
    await waitText("#focusInfo", "新城区");
    await p.waitForTimeout(450);
    await p.screenshot({ path: shotDir + "/map-city.png" });
    await click("#mapDetail");
    await waitText("#content", "西安市");
    await click("#close");
    await click("#places button");
    const width = async () => (await p.locator(".extent").first().boundingBox()).width;
    await p.waitForTimeout(350);
    const before = await width();
    await click(".leaflet-control-zoom-in");
    await p.waitForTimeout(350);
    assert.ok((await width()) > before);
    await click("#refocus");
    await p.setViewportSize({ width: 390, height: 844 });
    await p.waitForTimeout(450);
    assert.ok((await width()) < 390);
    assert.equal(await p.evaluate(() => document.documentElement.scrollWidth), 390);
    await p.screenshot({ path: shotDir + "/map-mobile.png" });
    await click("#fold");
    await click('[data-cat="5"]');
    await expectCount(17);
    await search("从未登记的地点");
    await expectCount(0);
    assert.equal(await p.locator(".geoPoint,.extent,.km").count(), 0);
    console.log(
      "PASS UI04 demo, 6 map groups, 3 distances, zoom, overview, marker, detail, 390 px, empty results",
    );
    await p.setViewportSize({ width: 1440, height: 935 });
    await load(process.env.EMPTY_URL);
    await expectCount(0);
    await view("map");
    await waitText("#focusInfo", "没有灾情");
    const sample = "632626200206202105220204001010302001";
    await click("#new");
    await p.fill("#code", sample);
    await click("#geoEditor summary");
    await p.fill("#lon", "98.21");
    await p.fill("#lat", "34.91");
    await p.fill("#radii", "10,25,50");
    await click("#entry .primary");
    await waitText("#focusInfo", "报送范围");
    await waitText("#focusInfo", "10 / 25 / 50");
    await click("#mapDetail");
    await p.fill("#radii", "50,5");
    await click("#save");
    await waitText("#toast", "半径");
    await p.fill("#radii", "");
    await click("#save");
    await waitText("#focusInfo", "报送坐标");
    assert.equal(await p.locator(".extent").count(), 0);
    await click("#mapDetail");
    await p.fill("#lon", "");
    await p.fill("#lat", "");
    await click("#save");
    await waitText("#focusInfo", "区县参考点");
    assert.equal(await p.locator(".extent").count(), 0);
    const res = await p.request.post(process.env.EMPTY_URL + "/api/reports", {
      data: { id: "130171010001" + sample.slice(12) },
    });
    assert.equal(res.status(), 201);
    await click("#refresh");
    await waitText("#located", "1 条未定位");
    assert.equal(await p.locator(".geoPoint").count(), 1);
    await click("#places button:has-text('未定位')");
    await waitText("#focusInfo", "未定位");
    assert.equal(await p.locator("#refocus").isDisabled(), true);
    assert.deepEqual(errors, []);
    console.log(
      "PASS UI04 offline, empty database, range write, validation, clear, county fallback and unmatched region",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
