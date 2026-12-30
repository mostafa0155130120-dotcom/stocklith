// Only run against a disposable shop. Verify the rendered cards and the two downloaded sheets.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");
const { execFileSync } = require("node:child_process");
const base = require("./qa-url.cjs");

async function checkExport(page, name, country, query, code) {
  const link = page.locator('a[download="' + name + '"]');
  const params = new URL(await link.getAttribute("href"), base).searchParams;
  assert.equal(params.get("origin"), country);
  assert.equal(params.get("q"), query);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    link.click(),
  ]);
  assert.equal(await download.failure(), null);
  // Both Stocklith spreadsheets store inline text, with the original SKU in column B.
  const result = execFileSync(
    "python",
    [
      "-X",
      "utf8",
      "-c",
      `
import sys,json,zipfile,xml.etree.ElementTree as ET
with zipfile.ZipFile(sys.argv[1]) as book:
    sheet=ET.fromstring(book.read('xl/worksheets/sheet1.xml'))
    rows=sheet.findall('.//{*}row')[1:]
    print(json.dumps([row.findtext("{*}c[@r='B"+row.attrib['r']+"']/{*}is/{*}t") for row in rows]))
`,
      await download.path(),
    ],
    { encoding: "utf8" },
  );
  assert.deepEqual(JSON.parse(result), [code]);
}

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 768 },
    });
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));
    await require("./sign-in.cjs")(page, base);
    const post = async (path, data) => {
      const response = await page.request.post(base + "/api/" + path, {
        headers: { Origin: base },
        data,
      });
      assert.equal(response.status(), 200, path);
      return response.json();
    };
    const name = "طقم اختبار " + randomUUID().slice(0, 9);
    const variants = [];
    for (const brand of ["ياباني", "كوري"]) {
      const item = {
        name,
        brand,
        price: 23,
        qty: 0,
        code: "REV-" + randomUUID().slice(0, 10),
      };
      variants.push((await post("change", { op: "إضافة", item })).after);
    }
    const rows = variants.map(({ id, rev }) => ({ id, rev }));
    await post("families", { rows, confirm: true });
    await page.goto(base);
    await page.locator("nav button").nth(3).click();
    const search = page.locator(".search input");
    const country = page.locator('select:has(option:text-is("المنشأ"))');
    const cards = page.locator(".products article");
    await search.fill(name);
    for (const { code, brand } of variants.reverse()) {
      await country.selectOption({ label: brand });
      await cards.locator("bdi").filter({ hasText: code }).waitFor();
      assert.equal(await cards.count(), 1);
      await checkExport(page, "needs.xlsx", brand, name, code);
      const [res] = await Promise.all([
        page.waitForResponse(
          (r) =>
            r.url() === base + "/api/search" &&
            r.request().postDataJSON()?.q === code,
        ),
        search.fill(code),
      ]);
      assert.equal((await res.json()).count, 1);
      await cards.locator("bdi").filter({ hasText: code }).waitFor();
      await checkExport(page, "inventory.xlsx", brand, code, code);
      await search.fill(name);
    }
    assert.deepEqual(errors, []);
    console.log(
      "PASS filtered family in Chrome, both countries, exact SKU, both Excel downloads",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
