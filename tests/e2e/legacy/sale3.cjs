const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } });
  const base = "http://127.0.0.1:18643";
  p.on("pageerror", (e) => console.log("ERROR", e.message));
  p.on("dialog", (d) => d.accept());
  p.setDefaultTimeout(6000);
  const click = (t) => p.getByText(t, { exact: true }).first().click();
  try {
    await p.goto(base);
    await p.waitForSelector("article");
    await click("إضافة قطعة");
    const form = p.locator("form").filter({ hasText: "حفظ الصنف" });
    const label = "تجربة طرمبة " + Date.now();
    await form.locator("[name=name]").fill(label);
    await form.locator("[name=qty]").fill("3");
    await click("حفظ الصنف");
    await p.locator("nav button").nth(1).click();
    await p.fill(".search input", label);
    await p.locator("article").filter({ hasText: label }).waitFor();
    console.log("PASS minimal add, instantly visible");
    await p.locator("nav button").nth(6).click();
    await click("بيع سريع");
    for (let code of ["QA-7", "QA-8"]) {
      await p.keyboard.press("F2");
      await p.getByPlaceholder("اختار الصنف بالاسم أو الكود").last().fill(code);
      await p
        .locator(".line .choices button")
        .filter({ hasText: code })
        .first()
        .click();
    }
    await p.locator(".dock3 button.green").click();
    await p
      .locator(".view6 .panel button.green")
      .filter({ hasText: "تأكيد" })
      .last()
      .click();
    await p.waitForTimeout(550);
    for (let q of ["QA-7", "QA-8"]) {
      let r = await p.request.post(base + "/api/search", {
        headers: { origin: base },
        data: { q },
      });
      assert.equal((await r.json()).items[0].qty, 6);
    }
    console.log("PASS two lines UI + F2 + preview + commit");
  } catch (e) {
    console.log((await p.locator("main").innerText()).slice(-470));
    throw e;
  } finally {
    await b.close();
  }
})();
