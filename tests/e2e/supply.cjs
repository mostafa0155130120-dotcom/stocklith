// Signed-in disposable QA shop only. Manual purchases, no attachments.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");
const base = require("./qa-url.cjs");

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage(),
      seller = await browser.newPage(),
      tag = randomUUID().slice(0, 8);
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await require("./sign-in.cjs")(page, base);
    const post = async (path, data, status = 200, session = page) => {
      const r = await session.request.post(base + "/api/" + path, {
        headers: { Origin: base },
        data,
      });
      assert.equal(r.status(), status, path);
      if (status === 200) return r.json();
    };
    const add = async (code) =>
      (
        await post("change", {
          op: "إضافة",
          item: {
            name: "طقم اختبار توريد " + tag,
            code: code + tag,
            qty: 0,
            minimum: 8,
            price: 200,
          },
        })
      ).after;
    const item = await add("SA"),
      decoy = await add("SB");
    const id = item.id;
    const lookup = async () =>
      (await post("search", { q: item.code })).items[0];
    await post("supply", { id }, 401, seller);
    const name = "Seller" + tag,
      password = randomUUID();
    const users = await post("staff", { name, password, role: "seller" });
    try {
      await post("login", { user: name, password }, 200, seller);
      await post("supply", { id }, 403, seller);
    } finally {
      await post("staff", { remove: users.find((u) => u.name === name).id });
    }
    await post("supply", { id: true }, 400);
    await post("supply", { id, pack: 2.5 }, 400);
    const line = (x, cost, qty) => ({
      id: x.id,
      rev: x.rev,
      cost,
      qty,
      reviewed: true,
    });
    const receive = async (number, supplier, lines) => {
      const p = await post("prepare", {
        kind: "توريد",
        number,
        supplier,
        lines,
        date: "2026-12-29",
      });
      return post("commit", { ticket: p.ticket });
    };
    await receive("A-" + tag, "مورد أول", [
      line(decoy, 13, 1),
      line(item, 42.75, 2),
    ]);
    const next = await receive("B-" + tag, "مورد ثان", [
      line(await lookup(), 54.5, 1),
    ]);
    const result = await post("supply", { id });
    assert.deepEqual(
      result.purchases.map((p) => [p.supplier, p.unit, p.qty]),
      [
        ["مورد ثان", 54.5, 1],
        ["مورد أول", 42.75, 2],
      ],
    );
    assert.equal(result.plan.packs, null);
    await post("revert", { group: next.group });
    const before = await lookup();
    const active = await post("supply", { id, pack: 3 });
    assert.equal(active.purchases.length, 1);
    assert.equal(active.purchases[0].unit, 42.75);
    assert.equal(active.plan.order, 7);
    assert.equal(active.plan.packs, 3);
    await page.goto(base);
    await page.locator("nav button").nth(1).click();
    await page.locator(".search input").fill(item.code);
    await page
      .locator(".product")
      .filter({ hasText: item.code })
      .first()
      .click();
    const panel = page.locator("details.supply");
    await panel.locator("summary").click();
    await panel.getByText(/مورد أول/).waitFor();
    const text = await panel.innerText();
    assert(
      text.includes("42.75") &&
        text.includes("A-" + tag) &&
        text.includes("29/12/2026") &&
        !text.includes("مورد ثان"),
    );
    await panel.getByRole("spinbutton").fill("3");
    await panel.getByRole("button", { name: "احسب العبوات" }).click();
    await panel.getByText("3 عبوة × 3 = 9 قطعة").waitFor();
    const after = await lookup();
    assert.equal(after.rev, before.rev);
    assert.equal(after.qty, before.qty);
    assert.equal(after.price, 200);
    assert.deepEqual(errors, []);
    console.log(
      "PASS manager-only supplier history, secondary line, reversal, pack rounding, no stock mutation",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
