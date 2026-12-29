const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 } });
  const base = "http://127.0.0.1:18643";
  const setup = async (p) => {
    p.setDefaultTimeout(12000);
    p.on("pageerror", (e) => console.log(e));
    await p.goto(base + "/field.html");
    await p.fill("#pass", "QA testing only local");
    await p.click("#unlock");
    await p.waitForSelector("#list button");
  };
  try {
    let p = await ctx.newPage();
    await setup(p);
    await p.waitForFunction(() => navigator.serviceWorker.controller);
    await ctx.setOffline(true);
    await p.fill("#query", "QA-4");
    p.on("dialog", (d) => d.accept());
    await p.locator("#list button").first().click();
    await p.fill("#num", "1");
    await p.click("#form button");
    await p.waitForSelector("#queue button");
    await p.close();
    p = await ctx.newPage();
    await setup(p);
    await p.waitForSelector("#queue button");
    console.log(
      "Recovered offline after tab close",
      await p.innerText("#status3"),
    );
    await ctx.setOffline(false);
    await p.click("#sync");
    await p.waitForSelector("#queue button", { state: "detached" });
    let res = await p.request.post(base + "/api/search", {
      headers: { origin: base },
      data: { q: "QA-4" },
    });
    assert.equal((await res.json()).items[0].qty, 6);
    console.log("PASS queue -> server after network restored");
  } finally {
    await b.close();
  }
})();
