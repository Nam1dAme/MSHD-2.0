// 只读运行，DEMO_URL、EMPTY_URL 由 map_ui.py 指向两个临时库。
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");

async function run() {
  const { DEMO_URL, EMPTY_URL, PLAYWRIGHT_CHANNEL } = process.env;
  const browser = await chromium.launch(PLAYWRIGHT_CHANNEL ? { channel: PLAYWRIGHT_CHANNEL } : {});
  try {
    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
      permissions: ["clipboard-read", "clipboard-write"],
    });
    const failures = [];
    page.setDefaultTimeout(10000);
    page.on("pageerror", (e) => failures.push(e.message));
    await page.route("**/*", (route) => {
      const { hostname } = new URL(route.request().url());
      if (hostname === "127.0.0.1") return route.continue();
      failures.push(hostname);
      return route.abort();
    });
    const click = (selector) => page.locator(selector).first().click();
    const view = (name) => click("nav [data-view=" + name + "]");
    const expectCount = (count) =>
      page.waitForFunction(
        (n) => document.querySelector("#count").textContent === n + " 条",
        count,
      );
    const shot = async (name) => {
      const dir = "tmp/screenshots";
      fs.mkdirSync(dir, { recursive: true });
      await page.screenshot({ path: dir + "/" + name + ".png" });
    };
    // 取一片区域比对纹理，不依赖某个像素的颜色或字体栅格化方式。
    const canvasPatch = () =>
      page.evaluate(() => {
        const ctx = document.querySelector(".basemap").getContext("2d");
        return Array.from(ctx.getImageData(90, 90, 32, 32).data);
      });
    // 宽屏导航居中，窄屏导航换行。滑块的定位参照始终是导航本身。
    const checkNavigation = async () => {
      const geometry = await page.locator("nav").evaluate(async (nav) => {
        await Promise.all(nav.getAnimations({ subtree: true }).map((a) => a.finished));
        const slider = getComputedStyle(nav, "::before");
        const tab = nav.querySelector("[aria-current]").getBoundingClientRect();
        const frame = nav.getBoundingClientRect();
        const x =
          frame.left + parseFloat(slider.left) + new DOMMatrixReadOnly(slider.transform).m41;
        return {
          x: Math.abs(x - tab.left),
          width: Math.abs(parseFloat(slider.width) - tab.width),
          height: Math.abs(parseFloat(slider.height) - tab.height),
        };
      });
      for (const d of Object.values(geometry)) assert.ok(d < 1, JSON.stringify(geometry));
    };
    const relief = page.waitForResponse((r) => r.url().endsWith("/terrain/relief.webp"));
    await page.goto(DEMO_URL);
    await expectCount(97);
    assert.ok((await relief).ok());
    await page.waitForSelector("#map .geoPoint b");
    await page.waitForFunction(
      () => document.querySelector(".basemap").dataset.terrain === "ready",
    );
    const terrainPatch = await canvasPatch();
    assert.equal(await page.locator("#map .geoPoint").count(), 6);
    assert.equal(await page.locator("#map .extent").count(), 0);
    assert.equal(await page.locator("#trend button").count(), 14);
    assert.deepEqual(await page.locator("#summary strong").allTextContents(), ["97", "6", "3"]);
    await page.evaluate(() => document.fonts.ready);
    assert.ok(
      await page.evaluate(() =>
        [...document.fonts].some((f) => f.family === "Inter" && f.status === "loaded"),
      ),
    );
    await checkNavigation();
    await shot("workspace-1920");
    await click("#layers");
    await click("#terrain");
    assert.notDeepEqual(await canvasPatch(), terrainPatch);
    await click("#terrain");
    await click("#layers");
    await page.locator("#places button").first().hover();
    await page.waitForSelector(".geoPoint.linked");
    await click("#places button");
    await page.waitForSelector("#mapDetail");
    assert.match(await page.innerText("#focusInfo"), /玛多县/);
    assert.ok(
      await page
        .locator(".extent")
        .evaluateAll(
          (rings) =>
            rings.length === 3 &&
            rings.every((el) => el.hasAttribute("stroke-dasharray")) &&
            rings.filter((el) => Number(el.getAttribute("fill-opacity")) > 0).length === 1,
        ),
    );
    assert.equal(await page.locator("#timeline").isVisible(), false);
    await click("#layers");
    await click("#ranges");
    assert.equal(await page.locator("#map .extent").count(), 0);
    await click("#ranges");
    await click("#layers");
    await click("#areaReports");
    await expectCount(27);
    assert.equal(await page.inputValue("#q"), "632626200206");
    await click("#list [data-id]");
    await page.waitForSelector("[data-copy-code]");
    const code = await page.textContent(".codePanel code");
    assert.match(code, /^[0-9]{36}$/);
    await click("[data-copy-code]");
    await page.getByText("已复制", { exact: true }).waitFor();
    assert.equal(await page.evaluate(() => navigator.clipboard.readText()), code);
    await click("#close");
    await click('[data-remove="all"]');
    await expectCount(97);
    await click('#carriers [data-carrier="1"]');
    await expectCount(1);
    await view("analysis");
    assert.match(await page.innerText("#analysis .a-metrics"), /1\s*条/);
    await click('[data-remove="all"]');
    await expectCount(97);
    // 图表长度与显示的百分比共用筛选后的总条数，不能把占比最大的一类画成 100%。
    const share = await page
      .locator("#analysis .a-kind")
      .first()
      .evaluate((row) => {
        const bar = row.querySelector(".a-track i");
        return [parseFloat(bar.style.width), parseFloat(row.querySelector("small").textContent)];
      });
    assert.ok(Math.abs(share[0] - share[1]) <= 0.05);
    await page.locator("#analysis .a-peak").first().press("Enter");
    await expectCount(11);
    await view("home");
    assert.equal(await page.locator("#trend button").count(), 1);
    await click('[data-remove="all"]');
    await expectCount(97);
    for (const [width, height] of [
      [1366, 768],
      [1024, 768],
      [390, 844],
      [320, 690],
    ]) {
      await page.setViewportSize({ width, height });
      for (const mode of ["home", "map", "analysis", "data"]) {
        await view(mode);
        await checkNavigation();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, mode);
        if (mode === "data" && width < 740) {
          assert.ok(
            await page.locator("#grid").evaluate((el) => el.scrollWidth === el.clientWidth),
          );
        }
      }
    }
    await page.route("**/terrain/*.webp", (r) => r.abort());
    await page.goto(EMPTY_URL);
    await page.waitForSelector("#map .basemap");
    await expectCount(0);
    await page.waitForSelector("#mapError:not([hidden])");
    assert.match(await page.innerText("#mapError"), /矢量底图/);
    assert.ok(await page.locator(".basemap").evaluate((c) => c.width > 0 && c.height > 0));
    await view("analysis");
    await page.waitForSelector("#analysis .a-empty");
    assert.deepEqual(failures, []);
    console.log(
      "PASS workspace: terrain, navigation, keyboard, filters, clipboard, 1920/1366/1024/390/320, empty data",
    );
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
