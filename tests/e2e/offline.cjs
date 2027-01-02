const qaUrl = require("./qa-url.cjs");
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch(
    process.env.CHROME
      ? { executablePath: process.env.CHROME }
      : { channel: "chrome" },
  );
  try {
    const c = await b.newContext({ viewport: { width: 390, height: 844 } }),
      p = await c.newPage();
    p.setDefaultTimeout(20000);
    p.on("pageerror", (e) => console.error(e.message));
    p.on("requestfailed", (r) => console.error(r.url().slice(0, 70)));
    async function open() {
      await require("./sign-in.cjs")(p, qaUrl);
      await p.goto(qaUrl + "/field.html");
      await p.fill("#pass", "QA offline only 31");
      await p.click("#unlock");
      await p.waitForSelector("#list button");
    }
    await open();
    await p.waitForFunction(() => navigator.serviceWorker.controller);
    const data = await p.evaluate(() => {
      let c = document.createElement("canvas");
      c.width = 1350;
      c.height = 430;
      let x = c.getContext("2d");
      x.fillStyle = "white";
      x.fillRect(0, 0, 1350, 430);
      x.fillStyle = "black";
      x.font = "44px Arial";
      [
        "Invoice 13579",
        "Item                  Qty        Price           Total",
        "Oil Filter              2           625.25        1250.50",
        "Total 1250.50",
      ].forEach((t, i) => x.fillText(t, 55, 75 + 85 * i));
      return c.toDataURL();
    });
    await c.setOffline(true);
    await p.setInputFiles("#file", {
      name: "fixture.png",
      mimeType: "image/png",
      buffer: Buffer.from(data.split(",")[1], "base64"),
    });
    const start = Date.now();
    await p.getByText("اقرأ على الجهاز").click();
    await p.waitForFunction(() =>
      document.querySelector("#pics textarea")?.value.includes("1250"),
    );
    console.log(
      "offline OCR ms",
      Date.now() - start,
      await p.inputValue("#pics textarea"),
    );
    const prior = await p.inputValue("#pics textarea");
    await p.getByText("اقرأ على الجهاز").click();
    await p.waitForFunction(() => !document.getElementById("desk").inert);
    assert.equal(await p.inputValue("#pics textarea"), prior);
    await open();
    await p.waitForSelector("#pics textarea");
    assert.match(await p.inputValue("#pics textarea"), /1250/);
    console.log("PASS persisted offline");
  } finally {
    await b.close();
  }
})();
