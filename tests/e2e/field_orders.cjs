// Chrome field notebook with real offline interruption. Only disposable lab URLs.
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  base = require("./qa-url.cjs"),
  { randomUUID } = require("node:crypto");
(async () => {
  const browser = await chromium.launch(
    process.env.CHROME
      ? { executablePath: process.env.CHROME }
      : { channel: "chrome" },
  );
  try {
    const c = await browser.newContext({
        viewport: { width: 390, height: 844 },
      }),
      p = await c.newPage(),
      tag = randomUUID().slice(0, 7);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.setDefaultTimeout(10000);
    await require("./sign-in.cjs")(p, base);
    async function api(path, data) {
      const r = await p.request.post(base + "/api/" + path, {
        headers: { Origin: base },
        data,
      });
      assert.equal(r.status(), 200, path);
      return r.json();
    }
    async function add(code, years, price, alias = "") {
      return (
        await api("change", {
          op: "إضافة",
          item: {
            name: "قاعدة موتور " + tag,
            vehicle: "تويوتا",
            model: "كورولا",
            code: code + tag,
            years,
            price,
            qty: 9,
            alias,
          },
        })
      ).after;
    }
    const x = await add("HEAD", "2014–2018", 140.5, "كرسي محرك " + tag),
      y = await add("TAIL", "2020–2023", 70);
    for (const car of ["ريو", "سيراتو"]) {
      await api("change", {
        op: "إضافة",
        item: {
          name: "كوبلن خارجي كيا " + car + " 2016 " + tag,
          code: "CV" + car + tag,
          price: 25,
          qty: 2,
        },
      });
    }
    const find = async (part) =>
      (await api("search", { q: part.code })).items[0];
    const open = async () => {
      await p.goto(base + "/field.html");
      await p.fill("#pass", "qa " + tag + " field test");
      await p.click("#unlock");
      await p.waitForSelector("#list button");
      await p.waitForFunction(() => !document.querySelector("#desk").inert);
    };
    p.on("dialog", (d) => d.accept());
    await open();
    await p.waitForFunction(() => navigator.serviceWorker.controller);
    await c.setOffline(true);
    for (const [query, count] of [
      ["قاعدة موتور " + tag + " كورولا 2015", 1],
      ["كرسي محرك " + tag, 1],
      ["قاعدة موتور " + tag + " كورولا 2019", 0],
    ]) {
      await p.fill("#query", query);
      const list = await p.locator("#list button").allTextContents();
      assert.equal(list.length, count, JSON.stringify(list));
      if (count) assert(list[0].includes(x.code));
    }
    await p.fill("#query", "كوبلن بره للـريو موديل ٢٠١٦ " + tag);
    const joints = await p.locator("#list button").allTextContents();
    assert.equal(joints.length, 1);
    assert(joints[0].includes("ريو"));
    async function line(part, n) {
      await p.fill("#query", part.code);
      await p.locator("#list button").first().click();
      await p.selectOption("#op", "بيع");
      await p.fill("#num", String(n));
      await p.click("#form button");
      await p.waitForFunction(() => !document.querySelector("#desk").inert);
    }
    await line(x, 1);
    await line(x, 2);
    await line(y, 2);
    await open();
    assert.match(await p.innerText("#basket"), /561.5/);
    await p.getByText("مراجعة وتأكيد بيع").click();
    await p.waitForFunction(() =>
      document.querySelector("#queue").innerText.includes("بيع"),
    );
    await open();
    assert.match(await p.innerText("#queue"), /561.5/);
    await c.setOffline(false);
    await p.waitForFunction(() =>
      document.querySelector("#basket").innerText.includes("بيع • حركة"),
    );
    await p.click("#sync");
    await p.waitForFunction(() => !document.querySelector("#desk").inert);
    assert.equal((await find(x)).qty, 6);
    assert.equal((await find(y)).qty, 7);
    const log = (await api("history", { q: x.code })).items[0];
    assert.equal(log.kind, "بيع");
    assert.equal(log.lineTotal, 421.5);
    // A manager can retrieve a desktop receipt that never existed on this device.
    const item = await find(x);
    const preview = await api("prepare", {
      kind: "بيع",
      lines: [{ id: x.id, qty: 2, rev: item.rev }],
    });
    await api("commit", { ticket: preview.ticket });
    const original = (await api("history", { q: x.code })).items[0];
    await api("change", {
      id: x.id,
      op: "سعر",
      price: 205,
      rev: original.after.rev,
    });
    await p.click("#sync");
    await p.waitForFunction(() => !document.querySelector("#desk").inert);
    p.removeAllListeners("dialog");
    p.on("dialog", (d) =>
      d.accept(
        d.type() === "prompt"
          ? d.message().includes("رقم حركة")
            ? String(original.id)
            : "١"
          : undefined,
      ),
    );
    await p.getByText("استرجاع بيع برقم الحركة").click();
    const eligible = p.getByRole("button", { name: /المتبقي للمرتجع/ });
    await eligible.waitFor();
    await c.setOffline(true);
    await open();
    await eligible.click();
    await p.waitForFunction(() =>
      document.querySelector("#queue").innerText.includes("مرتجع"),
    );
    await c.setOffline(false);
    await p.waitForFunction(
      () => !document.querySelector("#queue").innerText.includes("مرتجع"),
    );
    const refund = (await api("history", { q: x.code })).items[0];
    assert.equal(refund.lineTotal, 140.5);
    assert.equal(refund.kind, "مرتجع");
    assert.equal(refund.after.qty, 5);
    await p.getByText("استرجاع بيع برقم الحركة").click();
    await eligible.waitFor();
    assert.match(await eligible.textContent(), /140.5/);
    assert.deepEqual(errors, []);
    console.log(
      "PASS Chrome offline fitment, alias, wrong-year exclusion, encrypted draft reload, repeated SKU, 2-line ledger, replay",
    );
  } finally {
    await browser.close();
  }
})();
