const { chromium } = require("playwright-core");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");
const base = require("./qa-url.cjs");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage({ acceptDownloads: true });
    page.setDefaultTimeout(10000);
    await require("./sign-in.cjs")(page, base);
    await page.goto(base);
    await page.locator("nav button").nth(5).click();
    await page
      .getByText("استرداد المحل على جهاز جديد", { exact: true })
      .click();
    const form = page
      .locator("form")
      .filter({ has: page.locator("input[name=phrase]") });
    const phrase = randomUUID();
    await form.locator("[name=phrase]").fill(phrase);
    await form.locator("[name=repeat]").fill(randomUUID());
    await form.locator("button").click();
    await form.getByText(/وكررها/).waitFor();
    await form.locator("[name=repeat]").fill(phrase);
    const done = page.waitForEvent("download");
    await form.locator("button").click();
    const file = await done;
    assert(file.suggestedFilename().endsWith(".stocklith"));
    const chunks = [];
    for await (const block of await file.createReadStream()) chunks.push(block);
    const bytes = Buffer.concat(chunks);
    assert(bytes.subarray(0, 21).toString() === "Stocklith-recovery-1\0");
    assert(!bytes.includes(Buffer.from(phrase)));
    assert.equal(await form.locator("[name=phrase]").inputValue(), "");
    console.log(
      "PASS owner settings, mismatched phrase, encrypted download and form clearing",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
