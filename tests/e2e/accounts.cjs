const qaUrl = require("./qa-url.cjs");
// Isolated disposable QA DB only. Run last. Recreates a seller on same browser storage.
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  { randomUUID } = require("node:crypto");
(async () => {
  const b = await chromium.launch({ channel: "chrome" }),
    base = qaUrl;
  try {
    const manager = await b.newPage(),
      staff = await b.newPage();
    const call = async (p, path, data, code = 200) => {
      const r = await p.request.fetch(base + "/api/" + path, {
        headers: { Origin: base },
        method: data ? "POST" : "GET",
        data,
      });
      assert.equal(r.status(), code, path);
      return r.json();
    };
    const admin = process.env.QA_ADMIN || randomUUID(),
      name = "Staff" + randomUUID().slice(0, 6);
    await call(
      manager,
      "login",
      process.env.QA_ADMIN ? { password: admin } : { new: admin },
    );
    async function add() {
      const password = randomUUID();
      const users = await call(manager, "staff", {
        name,
        role: "seller",
        password,
      });
      await call(staff, "login", { user: name, password });
      return [
        users.find((x) => x.name === name).id,
        (await call(staff, "info")).draftId,
      ];
    }
    const [id, key] = await add();
    staff.setDefaultTimeout(9000);
    await staff.goto(base);
    await staff.locator("nav button").last().click();
    await staff.getByText(/إضافة بند/).click();
    await staff.locator("main .line input").first().fill("113U1");
    await staff.locator(".choices button").first().click();
    await staff.locator(".line input[type=number]").first().fill("2");
    await staff.waitForTimeout(450);
    const keys = () =>
      staff.evaluate(
        () =>
          new Promise((ok) => {
            const req = indexedDB.open("malek-drafts");
            req.onsuccess = () => {
              const r = req.result
                .transaction("orders")
                .objectStore("orders")
                .getAllKeys();
              r.onsuccess = () => ok(r.result);
            };
          }),
      );
    assert((await keys()).includes("transaction32:" + key));
    const sealed = await staff.evaluate(
      (key) =>
        new Promise((resolve) => {
          const db = indexedDB.open("malek-drafts");
          db.onsuccess = () => {
            const read = db.result
              .transaction("orders")
              .objectStore("orders")
              .get("transaction32:" + key);
            read.onsuccess = () =>
              resolve(
                Boolean(
                  read.result.ciphertext && read.result.iv && !read.result.rows,
                ),
              );
          };
        }),
      key,
    );
    assert(sealed, "Order is encrypted in IndexedDB");
    await call(manager, "staff", { remove: id });
    await call(staff, "info", undefined, 401);
    const [other, key2] = await add();
    assert.notEqual(key, key2);
    let dialogs = 0;
    staff.on("dialog", async (d) => {
      dialogs++;
      await d.dismiss();
    });
    await staff.reload();
    await staff.locator("nav button").last().click();
    await staff.waitForTimeout(500);
    assert.equal(dialogs, 0);
    assert.equal(await staff.locator("main .line").count(), 0);
    await call(manager, "staff", { remove: other });
    console.log("PASS replaced seller, different draft ID, no old sale shown");
  } finally {
    await b.close();
  }
})();
