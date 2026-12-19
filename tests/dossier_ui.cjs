// 仅读取 tests/map_ui.py 建立的临时演示库。延迟和附件故障仅发生在浏览器中。
const { chromium } = require("playwright");
const assert = require("node:assert/strict");

async function run() {
  const { DEMO_URL, PLAYWRIGHT_CHANNEL } = process.env;
  assert.equal(new URL(DEMO_URL).hostname, "127.0.0.1");
  const browser = await chromium.launch(PLAYWRIGHT_CHANNEL ? { channel: PLAYWRIGHT_CHANNEL } : {});
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 930 } });
    p.setDefaultTimeout(9000);
    const errors = [];
    const writes = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("request", (r) => {
      if (r.method() !== "GET") writes.push(r.url());
    });
    const click = (sel) => p.locator(sel).first().click();
    const view = (k) => click('nav [data-view="' + k + '"]');
    const closed = () => p.waitForSelector("#modal", { state: "hidden" });
    const rows = p.locator("#list [data-id]");
    await p.goto(DEMO_URL);
    await p.waitForSelector(".geoPoint");
    // 快速切换后的档案与当前点位一致；键盘选择保留焦点。
    const sites = p.locator("#places button");
    const target = await sites.nth(1).locator("span").textContent();
    await sites.first().click();
    await sites.nth(2).press("Enter");
    await sites.nth(1).press("Enter");
    await p.waitForFunction(
      (name) => document.querySelector(".locationName h1")?.textContent === name,
      target,
    );
    await p.waitForFunction(() => {
      const rect = document.querySelector(".geoPoint .selected")?.getBoundingClientRect();
      const box = document.querySelector("#map").getBoundingClientRect();
      return (
        rect &&
        Math.abs(rect.x + rect.width / 2 - box.x - box.width / 2) < 45 &&
        Math.abs(rect.y + rect.height / 2 - box.y - box.height / 2) < 45
      );
    });

    await view("data");
    // 第一个请求晚于第二个返回，也不能把新档案替换掉。
    const first = await rows.nth(0).getAttribute("data-id");
    const second = await rows.nth(1).getAttribute("data-id");
    let release;
    const hold = new Promise((resolve) => {
      release = resolve;
    });
    await p.route(
      "**/api/reports/" + first,
      async (route) => {
        const response = await route.fetch();
        await hold;
        await route.fulfill({ response });
      },
      { times: 1 },
    );
    const oldReply = p.waitForResponse((r) => r.url().endsWith("/api/reports/" + first));
    await rows.first().click();
    await p.waitForSelector(".recordLoading");
    await p.keyboard.press("Escape");
    await closed();
    await rows.nth(1).click();
    await p.waitForSelector(".recordSheet");
    release();
    await (await oldReply).finished();
    await p.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
    );
    assert.equal(await p.textContent(".recordSheet code"), second);
    assert.equal(await p.innerText("#recordMode"), "模拟数据");
    const report = await (await p.request.get(DEMO_URL + "/api/reports/" + second)).json();
    assert.equal(await p.innerText(".recordHead h3"), report.metric);
    assert.equal(await p.inputValue("#desc"), report.desc);
    assert.ok(await p.isDisabled("#save"));
    await click("#editStatement");
    await p.keyboard.type("TEST_ONLY");
    assert.equal(await p.innerText("#recordState"), "尚未保存");
    assert.ok(await p.isEnabled("#save"));
    await p.fill("#desc", report.desc);
    assert.ok(await p.isDisabled("#save"));
    await click("#close");
    await closed();
    assert.ok(await rows.nth(1).evaluate((el) => document.activeElement === el));

    await p.emulateMedia({ reducedMotion: "reduce" });
    await p.route(
      "**/api/files/*",
      (route) => route.fulfill({ status: 503, json: { error: "附件暂不可用" } }),
      { times: 1 },
    );
    await click('[data-carrier="1"]');
    await p.waitForFunction(() => document.querySelectorAll("#list [data-id]").length === 1);
    await rows.first().click();
    await p.waitForSelector("#preview [role=alert]");
    assert.equal(
      await p.locator("#modal").evaluate((el) => el.getAnimations({ subtree: true }).length),
      0,
    );
    const source = await p.textContent(".recordSheet code");
    await click("#preview .assetBody button");
    await p.waitForFunction(() => document.querySelector("#preview img")?.naturalWidth > 0);
    assert.equal(await p.textContent(".recordSheet code"), source);
    for (const width of [390, 320]) {
      await p.setViewportSize({ width, height: 760 });
      assert.ok(await p.locator(".recordSheet").evaluate((el) => el.scrollWidth <= el.clientWidth));
      await p.locator("#radii").scrollIntoViewIfNeeded();
      const bottom = await p.locator(".recordFoot").boundingBox();
      assert.ok(bottom.y + bottom.height <= 760);
    }
    await p.keyboard.press("Escape");
    await closed();
    await p.setViewportSize({ width: 1366, height: 768 });
    // 浏览器时钟推进到真实轮询回调，核对键盘焦点及未改变的 DOM。
    await p.clock.install();
    await p.reload();
    await p.waitForSelector(".geoPoint");
    await view("data");
    await rows.first().focus();
    const focused = await rows.first().elementHandle();
    const poll = p.waitForResponse((r) => r.url().includes("/api/reports?"));
    await p.clock.fastForward(30500);
    await (await poll).finished();
    await p.waitForFunction(() => document.querySelector("#status").textContent === "服务在线");
    assert.ok(await focused.evaluate((el) => el.isConnected && document.activeElement === el));
    assert.deepEqual(writes, []);
    assert.deepEqual(errors, []);
    console.log(
      "PASS dossier: rapid switch, late response, draft, focus, media retry, narrow layout, reduced motion, automatic refresh",
    );
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
