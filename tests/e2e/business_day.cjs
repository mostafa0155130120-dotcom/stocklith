// Freeze only the browser clock. The offline posting carries its own timestamp.
const { chromium } = require("playwright-core");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");
const base = require("./qa-url.cjs");
const signIn = require("./sign-in.cjs");
async function api(page, path, data, wanted = 200) {
  const reply = await page.request.fetch(base + "/api/" + path, {
    method: data ? "POST" : "GET",
    headers: { Origin: base },
    data,
  });
  assert.equal(reply.status(), wanted, path);
  if (wanted === 200) return reply.json();
}
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const owner = await b.newPage();
    await signIn(owner, base);
    const code = "BDAY-" + randomUUID().slice(0, 8);
    const x = (
      await api(owner, "change", {
        op: "إضافة",
        item: { name: "بلية " + code, code, qty: 6, price: 24.75, cost: 11.5 },
      })
    ).after;
    const occurredAt = "2026-12-30T22:05:00Z";
    const order = {
      op: "بيع",
      uuid: randomUUID(),
      confirmed: true,
      occurredAt,
      amount: 49.5,
      lines: [{ id: x.id, rev: x.rev, n: 2, unit: 24.75 }],
    };
    const { shop } = await api(owner, "sync3", {});
    const receipt = (await api(owner, "sync3", { shop, events: [order] }))
      .receipts[order.uuid];
    assert.ok(receipt);
    for (const timezoneId of ["UTC", "Africa/Cairo"]) {
      const p = await b.newPage({ timezoneId }),
        errors = [];
      p.on("pageerror", (e) => errors.push(e.message));
      p.setDefaultTimeout(9000);
      await p.clock.setFixedTime(new Date(occurredAt));
      await signIn(p, base);
      await p.goto(base);
      await p.locator("nav button").nth(4).click();
      await p.getByRole("button", { name: "النهارده", exact: true }).click();
      await p.getByPlaceholder("بحث بالاسم أو الكود أو المسؤول").fill(code);
      await p
        .locator("main select")
        .filter({ has: p.locator("option", { hasText: "كل العمليات" }) })
        .selectOption({ label: "بيع" });
      await p
        .getByLabel("إجماليات الحركات")
        .getByText("صافي البيع 49.5", { exact: true })
        .waitFor();
      const dates = p.locator('main input[type="date"]');
      for (const input of await dates.all())
        assert.equal(await input.inputValue(), "2026-12-31");
      assert.equal(await dates.count(), 2);
      const rows = p.locator("main .event");
      assert.equal(await rows.count(), 1);
      assert.ok((await rows.first().innerText()).includes("#" + receipt));
      for (const name of ["تصدير اليوم", "تصدير الفترة"]) {
        const url = new URL(
          await p.getByRole("link", { name, exact: true }).getAttribute("href"),
          base,
        );
        assert.deepEqual(Object.fromEntries(url.searchParams), {
          q: code,
          kind: "بيع",
          start: "2026-12-31",
          end: "2026-12-31",
        });
        const report = await p.request.get(url.href);
        assert.ok(report.ok());
        assert.equal((await report.body()).subarray(0, 2).toString(), "PK");
      }
      await p.getByRole("button", { name: "امبارح", exact: true }).click();
      await p
        .getByLabel("إجماليات الحركات")
        .getByText("صافي البيع 0", { exact: true })
        .waitFor();
      assert.equal(await rows.count(), 0);
      assert.equal(await dates.first().inputValue(), "2026-12-30");
      assert.deepEqual(errors, []);
      await p.close();
    }
    const seller = await b.newPage(),
      name = "Till" + randomUUID().slice(0, 8),
      password = randomUUID();
    const staff = await api(owner, "staff", { name, password, role: "seller" });
    const id = staff.find((x) => x.name === name).id;
    try {
      await api(seller, "login", { user: name, password });
      await api(seller, "history", { q: code }, 403);
      await api(seller, "report", undefined, 403);
      assert.deepEqual((await api(seller, "info")).history, []);
      assert.ok(
        !("cost" in (await api(seller, "search", { q: code })).items[0]),
      );
    } finally {
      await api(owner, "staff", { remove: id });
    }
    console.log(
      "PASS browser UTC/Cairo midnight, matching exports, statement, seller restrictions",
    );
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
