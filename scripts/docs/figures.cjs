// Word 中用两倍分辨率的图，避免不同电脑的 SVG 字体替换影响排版。
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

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
    const page = await browser.newPage({
      viewport: { width: 1024, height: 900 },
      deviceScaleFactor: 2,
    });
    const root = path.resolve(__dirname, "../..");
    const figDir = path.join(root, "docs", "fig");
    const outDir = path.join(root, "tmp", "fig");
    fs.mkdirSync(outDir, { recursive: true });
    for (const file of fs.readdirSync(figDir).filter((f) => f.endsWith(".svg"))) {
      await page.goto(pathToFileURL(path.join(figDir, file)).href);
      await page.locator("svg").screenshot({ path: path.join(outDir, file.replace(/svg$/, "png")) });
    }
  } finally {
    await browser.close();
  }
})();
