const qaUrl = require("./qa-url.cjs");
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const base = qaUrl;
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 768 },
    });
    page.setDefaultTimeout(15000);
    await require("./sign-in.cjs")(page, qaUrl);
    await page.goto(base);
    const photos = [];
    for (const lang of ["en", "ar", "blank"]) {
      const data = await page.evaluate((lang) => {
        const c = document.createElement("canvas");
        c.width = 1750;
        c.height = 980;
        let x = c.getContext("2d");
        x.fillStyle = "white";
        x.fillRect(0, 0, c.width, c.height);
        x.fillStyle = "black";
        x.font = "bold 44px Arial";
        const ar = lang === "ar";
        function row(y, ...values) {
          values.forEach((v, i) =>
            x.fillText(
              ar
                ? v
                    .replace(/[0-9]/g, (n) => "٠١٢٣٤٥٦٧٨٩"[n])
                    .replaceAll(",", "٬")
                    .replaceAll(".", "٫")
                : v,
              [50, 460, 930, 1110, 1410][i],
              y,
            ),
          );
        }
        if (lang !== "blank") {
          row(90, ar ? "المورد: شركة قطع الغيار" : "Supplier: Parts Trading");
          row(195, ar ? "رقم الفاتورة 9732" : "Invoice 9732", "", "29-12-2026");
          row(
            330,
            ...(ar
              ? ["الكود", "الصنف", "العدد", "السعر", "الإجمالي"]
              : ["Code", "Name", "Qty", "Price", "Total"]),
          );
          row(
            455,
            "31410-24012",
            ar ? "ماستر" : "Master",
            "2",
            "250.50",
            "501.00",
          );
          row(
            580,
            "57-013",
            ar ? "رشاشات" : "Injector",
            "3",
            "1,250.50",
            "3,751.50",
          );
          row(730, ar ? "الإجمالي 4,252.50" : "Total 4,252.50");
        }
        return c.toDataURL();
      }, lang);
      photos.push(data);
      if (lang === "ar" && process.env.QA32DIR)
        require("node:fs").writeFileSync(
          process.env.QA32DIR + "/synthetic.png",
          Buffer.from(data.split(",")[1], "base64"),
        );
      const start = Date.now(),
        res = await page.request.post(base + "/api/invoice", {
          headers: { origin: base },
          data: { photo: data },
        });
      const d = await res.json();
      if (lang !== "blank") {
        assert.equal(d.number, "9732");
        assert.equal(+d.total, 4252.5);
        assert.equal(d.date, "2026-12-29");
        assert.deepEqual(
          d.lines.map((x) => [x.code, x.qty, x.cost]),
          [
            ["31410-24012", 2, 250.5],
            ["57-013", 3, 1250.5],
          ],
        );
        assert(d.lines[0].choices.every((x) => x.duplicateCode));
      }
      console.log(
        lang,
        res.status(),
        Date.now() - start,
        d.number,
        d.total,
        d.date,
        d.lines?.map((r) => [
          r.code,
          r.qty,
          r.cost,
          r.choices?.filter((x) => x.duplicateCode).length,
        ]),
      );
    }
    await page.locator("nav button").nth(6).click();
    await page
      .locator("main")
      .getByText("فاتورة مشتريات", { exact: true })
      .first()
      .click();
    const input = page.locator("main input[type=file][multiple]").first();
    await input.setInputFiles(
      [photos[0], photos[2]].map((v, i) => ({
        name: i + ".png",
        mimeType: "image/png",
        buffer: Buffer.from(v.split(",")[1], "base64"),
      })),
    );
    await page.getByText(/إعادة الصفحات المتوقفة/).waitFor();
    await page.waitForTimeout(2500);
    console.log(
      "review state",
      await page
        .locator("main button")
        .allTextContents()
        .then((v) => v.filter((t) => /مراجعة|متوقفة|محسومة/.test(t))),
    );
    for (let i = 0; i < 2; i++) {
      const line = page.locator("main .line").nth(i);
      await line.locator(".choices button").first().click();
      await line.locator("input[type=checkbox]").check();
    }
    const review = page.getByRole("button", { name: /مراجعة \d+ بند/ });
    assert(await review.isDisabled());
    console.log("PASS blocked partial review");
  } finally {
    await browser.close();
  }
})();
