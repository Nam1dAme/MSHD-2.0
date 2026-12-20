// BASE_URL 必须指向单独的本机临时空库。禁止对正式库或演示库执行写入。
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");

(async () => {
  const base = new URL(process.env.BASE_URL);
  assert.equal(base.hostname, "127.0.0.1");
  const browser = await chromium.launch(
    process.env.PLAYWRIGHT_CHANNEL ? { channel: process.env.PLAYWRIGHT_CHANNEL } : {},
  );
  try {
    const p = await browser.newPage({ baseURL: base.href, viewport: { width: 1440, height: 960 } });
    p.setDefaultTimeout(7500);
    const errors = [];
    const writes = [];
    const downloads = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("request", (r) => {
      if (r.method() !== "GET") writes.push(r.url());
    });
    const click = (s) => p.locator(s).first().click();
    const waitText = (s, text) =>
      p.waitForFunction(
        ([s, text]) => document.querySelector(s)?.textContent.includes(text),
        [s, text],
      );
    const count = async () => (await (await p.request.get("/api/reports")).json()).summary.total;
    const screenshot = async (name) => {
      if (process.env.IMPORT_SCREENSHOT_DIR) {
        await p.screenshot({ path: process.env.IMPORT_SCREENSHOT_DIR + "/" + name + ".png" });
      }
    };
    await p.goto(base.href);
    await waitText("#status", "服务在线");
    assert.equal(await count(), 0);
    await click("#batches");
    await waitText("#batchPanel", "暂无导入批次");
    await click("#close");

    // 首次自动下载返回 503，导入结果必须仍可见。重试只能使用报告 GET。
    await p.route("**/api/import/batches/*/report*", (route) => {
      downloads.push(route.request().method());
      if (downloads.length === 1) {
        return route.fulfill({ status: 503, json: { error: "报告暂不可用" } });
      }
      return route.continue();
    });
    const upload = async (content, partial) => {
      await click("#add");
      await click('[data-tab="sheet"]');
      await p.setInputFiles("#file", {
        name: "导入测试.csv",
        mimeType: "text/csv",
        buffer: Buffer.from("id,description\n" + content),
      });
      const strategy = p.locator("#entry [name=on_error]");
      assert.equal(await strategy.isChecked(), true);
      if (!partial) await strategy.uncheck();
      await screenshot("import-sheet");
      const [post] = await Promise.all([
        p.waitForResponse((r) => r.url().endsWith("/api/import")),
        click("#entry .primary"),
      ]);
      await p.waitForSelector("#modal", { state: "hidden" });
      const body = await post.json();
      await waitText("#importReceipt", body.batch_id);
      return body;
    };
    const sample = "632626200206202105220204001010302001";
    const first = await upload(sample + ",TEST_ONLY\nbad,TEST_ONLY", true);
    assert.deepEqual([first.inserted, first.failed], [1, 1]);
    await waitText("#importReceipt", "报告暂不可用");
    assert.match(await p.innerText("#importReceipt"), /已导入 1 条，失败 1 条/);
    await screenshot("import-retry");
    const [csv] = await Promise.all([
      p.waitForEvent("download"),
      click("#importReceipt [data-format=csv]"),
    ]);
    assert.match(csv.suggestedFilename(), /\.csv$/);
    assert.ok(fs.readFileSync(await csv.path(), "utf8").includes("E101"));
    assert.deepEqual(downloads, ["GET", "GET"]);
    assert.equal(writes.length, 1);
    assert.equal(await count(), 1);

    // 严格模式的错误、建议、批次号和报告入口都应保留。
    const bad = await upload("<b>bad</b>,TEST_ONLY", false);
    assert.equal(bad.error_code, "E101");
    const receipt = await p.innerText("#importReceipt");
    assert.ok(receipt.includes("整批未写入") && receipt.includes(bad.suggestion));
    await click(".receipt-more");
    await waitText("#batchErrors", "第 2 行");
    assert.ok((await p.innerText("#batchErrors")).includes("<b>bad</b>"));
    assert.equal(await p.locator("#batchErrors b").count(), 0);
    const [xlsx] = await Promise.all([
      p.waitForEvent("download"),
      click("#batchPanel [data-format=xlsx]"),
    ]);
    assert.match(xlsx.suggestedFilename(), /\.xlsx$/);
    assert.equal(
      fs
        .readFileSync(await xlsx.path())
        .subarray(0, 2)
        .toString(),
      "PK",
    );
    await screenshot("import-detail");
    await click("#backBatches");
    await waitText("#batchPanel", "部分成功");
    assert.equal(await p.locator(".batch-row").count(), 2);
    const contained = (rows) => rows.every((row) => row.clientHeight >= row.scrollHeight);
    assert.ok(await p.locator(".batch-row").evaluateAll(contained), "批次信息不能跨行遮挡");
    await screenshot("import-history");
    await p.setViewportSize({ width: 390, height: 844 });
    assert.ok(await p.locator(".batch-row").evaluateAll(contained), "窄屏批次信息不能重叠");
    await click('[data-batch="' + first.batch_id + '"]');
    await waitText("#batchErrors", "第 3 行");
    await screenshot("import-mobile");
    assert.equal(
      await p.locator("#content").evaluate((el) => el.scrollWidth <= el.clientWidth),
      true,
    );
    assert.equal(await count(), 1);
    assert.equal(writes.length, 2);
    assert.deepEqual(downloads, ["GET", "GET", "GET"]);
    assert.deepEqual(errors, []);
    console.log("PASS import summary, retry GET, strict diagnostics, CSV/XLSX, history and mobile");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
