// Photographs scene views through a running workbench. Called by library_previews.py --shoot.
// usage: node scripts/library_shots.js jobs.json      (jobs.json: {"url": ..., "jobs": [{"query": {...}, "file": ...}]})
const fs = require("fs");
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");

(async () => {
  const { url, jobs } = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL || "chrome", headless: true,
    args: ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--use-angle=swiftshader"] });
  let failed = 0;
  for (const job of jobs) {
    // A light page keeps the pictures readable on both themes of the workbench.
    const page = await browser.newPage({ viewport: { width: 640, height: 480 }, deviceScaleFactor: 2, colorScheme: "light" });
    const errors = [];
    page.on("pageerror", error => errors.push(String(error)));
    try {
      await page.goto(url + "/#bare?" + new URLSearchParams(job.query));
      await page.waitForSelector("html[data-ready='1']", { timeout: 120000, state: "attached" });
      await page.waitForTimeout(150);
      await page.locator("canvas").screenshot({ path: job.file, omitBackground: true });
      console.log("ok", job.file, errors.join(" | "));
    } catch (error) {
      failed += 1;
      console.log("FAILED", job.file, String(error).slice(0, 200), errors.join(" | "));
    }
    await page.close();
  }
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
