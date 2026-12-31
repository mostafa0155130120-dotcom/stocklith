// Use a disposable shop only. Commit on the server, drop the reply in the browser.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");
const base = require("./qa-url.cjs");
const signIn = require("./sign-in.cjs");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const errors = [];
    async function open() {
      const p = await browser.newPage({ serviceWorkers: "block" });
      p.setDefaultTimeout(12000);
      p.on("pageerror", (e) => errors.push(e.message));
      await p.addInitScript(() => {
        window.printouts = [];
        window.print = () => {
          const sheet = document.querySelector(".counterPaper");
          window.printouts.push({
            text: sheet.textContent,
            time: sheet.querySelector("time").dateTime,
          });
        };
      });
      await signIn(p, base);
      await p.goto(base);
      await p.locator("nav button").last().click();
      await p.getByRole("button", { name: "بيع سريع", exact: true }).click();
      return p;
    }
    const p = await open();
    const call = async (path, data, session = p, status = 200) => {
      const response = await session.request.post(base + "/api/" + path, {
        headers: { Origin: base },
        data,
      });
      assert.equal(response.status(), status, path);
      if (status === 200) return response.json();
    };
    const add = async (price) =>
      (
        await call("change", {
          op: "إضافة",
          item: {
            name: "قطع اختبار إيصالات",
            code: "RC-" + randomUUID().slice(0, 10),
            qty: 8,
            price,
          },
        })
      ).after;
    const item = await add(85.25);
    const lookup = async () =>
      (await call("search", { q: item.code })).items[0];
    let ticket,
      proof,
      commits = 0;
    await p.route("**/api/commit", async (route) => {
      commits++;
      ticket = route.request().postDataJSON().ticket;
      const response = await route.fetch();
      proof = await response.json();
      await route.abort("failed");
    });
    await p.keyboard.press("F2");
    await p.locator(".line input[placeholder]").fill(item.code);
    await p
      .locator(".choices button")
      .filter({ hasText: item.code })
      .first()
      .click();
    await p.locator('.line input[type="number"]').first().fill("2");
    await p.keyboard.press("F8");
    await p.getByRole("button", { name: "تأكيد وتحديث المخزون" }).click();
    const printButton = (page) =>
      page.getByRole("button", { name: "طباعة إيصال بيع" });
    async function print(page) {
      await printButton(page).click();
      await page.waitForFunction(() => window.printouts.length === 1);
      return page.evaluate(() => window.printouts[0]);
    }
    const copy = await print(p);
    assert.equal(copy.time, proof.time);
    assert(
      proof.group &&
        proof.time &&
        copy.text.includes(proof.group) &&
        copy.text.includes("85.25") &&
        copy.text.includes("170.5"),
    );
    assert.equal(commits, 1);
    const sold = await lookup();
    assert.equal(sold.qty, 6);
    await call("change", { op: "سعر", id: item.id, rev: sold.rev, price: 300 });
    const again = await open();
    const latest = again.getByRole("button", { name: "عرض آخر إيصال بيع" });
    await latest.click();
    assert.deepEqual(await print(again), copy);
    const other = await browser.newPage();
    for (const role of ["seller", "viewer"]) {
      const name = role + randomUUID().slice(0, 8),
        password = randomUUID();
      const users = await call("staff", { role, name, password });
      try {
        await call("login", { user: name, password }, other);
        for (const data of [{ ticket }, { latest: true }]) {
          if (role === "seller")
            assert.equal((await call("receipt", data, other)).count, 0);
          else await call("receipt", data, other, 403);
        }
      } finally {
        await call("staff", { remove: users.find((x) => x.name === name).id });
      }
    }
    const otherItem = await add(53);
    const next = await call("prepare", {
      kind: "بيع",
      lines: [{ id: otherItem.id, rev: otherItem.rev, qty: 1 }],
    });
    const sale = await call("commit", { ticket: next.ticket });
    // A newer receipt must never silently replace the one the customer selected.
    await printButton(again).evaluateAll((matches) => matches[0]?.click());
    await latest.waitFor();
    assert.equal(await again.evaluate(() => window.printouts.length), 1);
    await latest.click();
    await again.getByText(sale.group, { exact: true }).waitFor();
    await call("revert", { group: sale.group });
    assert.equal((await call("receipt", { ticket: next.ticket })).count, 0);
    await printButton(again).evaluateAll((matches) => matches[0]?.click());
    await latest.waitFor();
    assert.equal(await again.evaluate(() => window.printouts.length), 1);
    assert.equal((await lookup()).qty, 6);
    // A save that never reached the server leaves a draft and checks by ticket.
    // It cannot create a duplicate by retrying the previous commit on its own.
    await latest.click();
    await printButton(again).waitFor();
    let dropped = 0;
    await again.route("**/api/commit", (route) => {
      dropped++;
      return route.abort("failed");
    });
    await again.keyboard.press("F2");
    await again.locator(".line input[placeholder]").fill(item.code);
    await again
      .locator(".choices button")
      .filter({ hasText: item.code })
      .first()
      .click();
    await again.locator('.line input[type="number"]').first().fill("2");
    await again.keyboard.press("F8");
    await again.getByRole("button", { name: "تأكيد وتحديث المخزون" }).click();
    const check = again.getByRole("button", { name: "راجع حالة البيع" });
    await check.waitFor();
    assert.equal(await printButton(again).count(), 0);
    assert(await again.locator(".dock3 button.green").isDisabled());
    await check.click();
    await latest.waitFor();
    assert.equal(
      await again.locator('.line input[type="number"]').first().inputValue(),
      "2",
    );
    assert.equal(dropped, 1);
    assert.equal((await lookup()).qty, 6);
    assert.deepEqual(errors, []);
    console.log(
      "PASS dropped commit response, server proof, reprint after repricing, account boundaries and reversal",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
