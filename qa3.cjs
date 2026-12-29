const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const p = await b.newPage();
    p.setDefaultTimeout(7500);
    p.on("pageerror", (e) => console.log("ERROR", e.message));
    await p.goto("http://127.0.0.1:18643");
    await p.locator("nav button").nth(1).click();
    await p.waitForSelector("article");
    for (const [width, height] of [
      [1366, 768],
      [1920, 1080],
      [390, 844],
    ]) {
      await p.setViewportSize({ width, height });
      await p.waitForTimeout(500);
      const result = await p.evaluate(() => [
        Array.from(document.querySelectorAll("article")).filter(
          (x) => x.getBoundingClientRect().bottom <= innerHeight,
        ).length,
        document.body.scrollWidth - innerWidth,
      ]);
      console.log(width, result);
      await p.screenshot({ path: "screen" + width + ".png" });
    }
    await p.setViewportSize({ width: 1366, height: 768 });
    for (let i of [2, 3, 4, 5, 6, 0]) {
      await p.locator("nav button").nth(i).click();
      await p.waitForTimeout(300);
      console.log(i, (await p.locator("main").innerText()).slice(0, 48));
    }
  } finally {
    await b.close();
  }
})();
