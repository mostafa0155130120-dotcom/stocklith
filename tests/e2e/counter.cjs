// Isolated QA only. Intercept window.print before loading the application.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");
const base = require("./qa-url.cjs");
(async () => {
  const browser = await chromium.launch(
    process.env.CHROME
      ? { executablePath: process.env.CHROME }
      : { channel: "chrome" },
  );
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 768 },
    });
    page.setDefaultTimeout(12000);
    const errors = [];
    let commits = 0;
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (r) => {
      if (r.url() === base + "/api/commit") commits++;
    });
    await page.addInitScript(() => {
      window.printouts = [];
      window.print = () => {
        const sheet = document.querySelector(".counterPaper");
        window.printouts.push({
          text: sheet.textContent,
          rows: sheet.querySelectorAll("tbody tr").length,
          unsafe: !!sheet.querySelector("img,script"),
        });
      };
    });
    await require("./sign-in.cjs")(page, base);
    const call = async (path, data) => {
      const r = await page.request.post(base + "/api/" + path, {
        headers: { Origin: base },
        data,
      });
      assert.equal(r.status(), 200, path);
      return r.json();
    };
    const add = async (price) =>
      (
        await call("change", {
          op: "إضافة",
          item: {
            name: "خرطوم <img> اختبار",
            code: "Q-" + randomUUID().slice(0, 10),
            price,
            qty: 8,
            cost: 7.19,
          },
        })
      ).after;
    const stock = async (item) =>
      (await call("search", { q: item.code })).items[0].qty;
    const a = await add(146.25),
      b = await add(28.75);
    await page.goto(base);
    await page.locator("nav button").last().click();
    await page.getByRole("button", { name: "بيع سريع", exact: true }).click();
    const review = page.locator(".dock3 button.green");
    const append = async (item, n) => {
      await page.keyboard.press("F2");
      const row = page.locator(".line").last();
      await row.locator("input[placeholder]").fill(item.code);
      await row
        .locator(".choices button")
        .filter({ hasText: item.code })
        .first()
        .click();
      await row.locator('input[type="number"]').first().fill(String(n));
    };
    await append(a, 9);
    assert(await review.isDisabled());
    await page.locator('.line input[type="number"]').first().fill("2");
    await append(a, 1);
    assert(await review.isDisabled());
    await page.locator(".line").last().getByText("حذف").click();
    await append(b, 3);
    await page.keyboard.press("F8");
    await page.getByRole("button", { name: "طباعة عرض سعر" }).click();
    const [quote] = await page.evaluate(() => window.printouts);
    assert.equal(quote.rows, 2);
    assert(!quote.unsafe);
    assert(
      quote.text.includes("عرض سعر") &&
        quote.text.includes(a.code) &&
        quote.text.includes(b.code),
    );
    assert(!quote.text.includes("7.19"));
    assert(quote.text.includes("378.75"));
    assert.equal(commits, 0);
    assert.equal(await stock(a), 8);
    assert.equal(await stock(b), 8);
    const purchase = page.waitForResponse(base + "/api/commit");
    await page
      .getByRole("button", { name: "تأكيد وتحديث المخزون" })
      .evaluate((el) => {
        el.click();
        el.click();
      });
    const { group } = await (await purchase).json();
    const receipt = page.getByRole("button", { name: "طباعة إيصال بيع" });
    await receipt.click();
    await receipt.click();
    await page.waitForFunction(() => window.printouts.length === 3);
    const [, printed, reprint] = await page.evaluate(() => window.printouts);
    assert.deepEqual(printed, reprint);
    assert(
      printed.text.includes(group) &&
        printed.text.includes("378.75") &&
        !printed.text.includes("7.19"),
    );
    assert.equal(commits, 1);
    assert.equal(await stock(a), 6);
    assert.equal(await stock(b), 5);
    assert.deepEqual(errors, []);
    console.log(
      "PASS F2/F8, invalid quantities and duplicate blocking, quote, double confirmation, receipt reprint",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
