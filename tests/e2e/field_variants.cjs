// Same PNG bytes as receipt_variants.cjs, offline browser profile only.
const base = require("./qa-url.cjs"),
  { chromium } = require("playwright-core"),
  fs = require("node:fs");
(async () => {
  const b = await chromium.launch({ channel: "chrome" }),
    c = await b.newContext({ viewport: { width: 390, height: 844 } }),
    p = await c.newPage();
  try {
    await require("./sign-in.cjs")(p, base);
    await p.goto(base + "/field.html");
    await p.waitForFunction(() => navigator.serviceWorker.controller);
    const entries = await p.request.post(base + "/api/search", {
      headers: { Origin: base },
      data: { q: "", limit: 20000 },
    });
    const catalog = (await entries.json()).items.map(({ code }) => ({ code }));
    if (catalog.length < 11811)
      throw Error("Requires isolated inventory fixture");
    await p.evaluate((items) => {
      window.fixture = items;
    }, catalog);
    await c.setOffline(true);
    let rows = 0,
      full = 0;
    for (let i = 0; i < 10; i++) {
      const data =
        "data:image/png;base64," +
        fs
          .readFileSync(process.env.QA32DIR + "/variant" + i + ".png")
          .toString("base64");
      const start = Date.now();
      const draft = await p.evaluate(async (data) => {
        const worker = await Tesseract.createWorker(["eng", "ara"], 1, {
          workerPath: location.origin + "/reader/worker.min.js",
          workerBlobURL: false,
          corePath: location.origin + "/reader/core.js",
          langPath: location.origin + "/reader",
          cacheMethod: "none",
        });
        try {
          await worker.setParameters({ tessedit_pageseg_mode: "6" });
          const raw = (await worker.recognize(data)).data.text;
          return await printedDraft(data, raw, window.fixture);
        } finally {
          await worker.terminate();
        }
      }, data);
      const first = (i + 2) * (310.25 + i),
        second = (i + 3) * (182.5 + i),
        lines = [
          "113U1 " + (i + 2) + " " + (310.25 + i) + " " + first,
          "T6000 " + (i + 3) + " " + (182.5 + i) + " " + second,
        ];
      const hit = lines.filter((l) => draft.split("\n").includes(l)).length;
      const ref = [7064, 8652, 5738, 2691, 7956, 3417, 6298, 4953, 8637, 5169][
        i
      ];
      const ok =
        hit === 2 &&
        draft.includes(String(ref)) &&
        /2026-11-23|23-11-2026/.test(draft) &&
        draft.includes((first + second).toFixed(2));
      rows += hit;
      full += Number(ok);
      console.log(i, Date.now() - start, hit, ok, draft);
    }
    console.log({ rows, full });
  } finally {
    await b.close();
  }
})();
