const { chromium } = require("playwright"),
  assert = require("node:assert/strict"),
  fs = require("fs"),
  path = require("node:path");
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
    const p = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    p.setDefaultTimeout(5500);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("response", (r) => {
      if (r.url().includes("/api/"))
        console.log(r.request().method(), new URL(r.url()).pathname, r.status());
    });
    await p.goto(process.env.BASE_URL);
    const click = (s) => p.locator(s).first().click();
    const evidence = process.env.MSHD_WORKFLOW_EVIDENCE;
    const count = (n) =>
      p.waitForFunction((n) => document.querySelector("#count").innerText === n + " 条", n);
    // 先确认是空库，再执行写入和归档。
    await count(0);
    for (const [mode, files, n] of [
      ["sheet", "samples/import.xlsx", 3],
      [
        "media",
        fs
          .readdirSync("samples")
          .filter((x) => x.startsWith("110101"))
          .map((x) => "samples/" + x),
        6,
      ],
    ]) {
      await click("#add");
      await click('[data-tab="' + mode + '"]');
      await p.setInputFiles("#file", files);
      await click("#entry button.primary");
      await count(n);
    }
    await p.fill("#q", "110101001001");
    await p.press("#q","Enter");
    await p.waitForTimeout(250);
    await click("[data-id]");
    await p.fill("#desc", "联调修改");
    await click("#save");
    await p.waitForSelector('td[title="联调修改"]');
    await click("[data-id]");
    await click("#versions");
    await p.waitForFunction(() => document.querySelector("#versionList").textContent.includes("当前版本 v2"));
    if (evidence) await p.screenshot({ path: path.join(evidence, "T04-08_B_M2_fixture-history.png") });
    await p.keyboard.press("Escape");
    // 先监听下载事件，再点击按钮，避免小文件下载过快错过事件。
    const [file] = await Promise.all([p.waitForEvent("download"), click("#exportExcel")]);
    assert.equal(file.suggestedFilename(), "MSHD.xlsx");
    assert.ok(fs.readFileSync(await file.path()).subarray(0, 2).equals(Buffer.from("PK")));
    await click("[data-id]");
    p.once("dialog", (d) => d.accept());
    await click("#del");
    await count(5);
    await click('[data-view="data"]');
    await click("#showFilters");
    await p.selectOption('select[name="status"]', "archived");
    await click("#filters button.primary");
    await count(1);
    await click("[data-id]");
    await p.waitForFunction(() => document.querySelector("#modal").textContent.includes("状态：归档"));
    if (evidence) await p.screenshot({ path: path.join(evidence, "T04-08_B_M2_fixture-archive.png") });
    assert.deepEqual(errors, []);
    console.log("PASS: clean start, xlsx 3, named media 3, edit and history, xlsx download, archive and query");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
