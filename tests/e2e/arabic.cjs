const qaUrl = require("./qa-url.cjs");
// Run after invoice32.cjs with QA32DIR set to the isolated fixture directory.
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const c = await b.newContext({ viewport: { width: 390, height: 844 } }),
      p = await c.newPage();
    await require("./sign-in.cjs")(p, qaUrl);
    await p.goto(qaUrl + "/field.html");
    await p.waitForFunction(() => navigator.serviceWorker.controller);
    const data =
      "data:image/png;base64," +
      require("fs")
        .readFileSync(process.env.QA32DIR + "/synthetic.png")
        .toString("base64");
    await c.setOffline(true);
    const [ms, rows] = await p.evaluate(async (data) => {
      const t = performance.now();
      const worker = await Tesseract.createWorker(["eng", "ara"], 1, {
        workerPath: location.origin + "/reader/worker.min.js",
        workerBlobURL: false,
        corePath: location.origin + "/reader/core.js",
        langPath: location.origin + "/reader",
        cacheMethod: "none",
      });
      await worker.setParameters({ tessedit_pageseg_mode: "6" });
      const result = await worker.recognize(data);
      await worker.terminate();
      const draft = await printedDraft(data, result.data.text, [
        { code: "31410-24012" },
        { code: "57-013" },
      ]);
      return [Math.round(performance.now() - t), draft];
    }, data);
    console.log(ms, rows);
    for (const term of [
      "9732",
      "2026-12-29",
      "31410-24012 2 250.5 501",
      "57-013 3 1250.5 3751.5",
      "4,252.50",
    ])
      assert(rows.includes(term), term);
  } finally {
    await b.close();
  }
})();
