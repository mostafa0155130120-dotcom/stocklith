// Disposable blank test roots only. Uses identical business identifiers across shops.
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  { randomUUID } = require("node:crypto");
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const tag = randomUUID().slice(0, 8),
      code = "TEST-" + tag;
    async function lab(id, port) {
      const base = "http://127.0.0.1:" + port,
        p = await b.newPage(),
        password = process.env["SHOP_" + id];
      assert(password);
      p.setDefaultTimeout(9000);
      p.on("pageerror", (e) => {
        console.error(e.message);
        process.exitCode = 1;
      });
      async function call(path, data, status = 200, page = p, headers = {}) {
        const r = await page.request.fetch(base + "/api/" + path, {
          headers: { Origin: base, ...headers },
          method: data === undefined ? "GET" : "POST",
          data,
        });
        assert.equal(
          r.status(),
          status,
          path + " " + r.status() + " expected " + status,
        );
        if (status !== 200) return;
        return ["backup", "excel"].includes(path) ? r.body() : r.json();
      }
      for (const path of ["info", "backup", "excel", "staff"])
        await call(path, undefined, 401);
      await call("search", { q: "" }, 401);
      const setup = (await call("license")).setup;
      await p.goto(base);
      if (setup) {
        await p.fill("[name=shopName]", "Demo");
        await p.fill("[name=new]", password);
        await p.fill("[name=repeat]", password);
      } else await p.fill("[name=password]", password);
      await p.locator("form button").first().click();
      await p.waitForSelector("nav");
      const first = await call("info");
      assert(first.owner && first.shop.name === "Demo");
      const part = (
        await call("change", {
          op: "إضافة",
          item: {
            name: "Synthetic " + id + tag,
            code,
            qty: id === "A" ? 4 : 8,
            price: port,
            cost: 5,
          },
        })
      ).after;
      const purchase = await call("prepare", {
        kind: "توريد",
        supplier: "Demo",
        number: tag,
        lines: [
          { id: part.id, rev: part.rev, qty: 1, cost: 9, reviewed: true },
        ],
      });
      await call("commit", { ticket: purchase.ticket });
      const staff = await b.newPage(),
        name = "Employee" + tag;
      const users = await call("staff", { name, password, role: "seller" });
      await call("login", { user: name, password }, 200, staff);
      await call("backup", undefined, 403, staff);
      await call("change", { op: "إضافة", item: part }, 400, staff);
      assert.notEqual(
        (await call("info", undefined, 200, staff)).draftId,
        first.draftId,
      );
      await call("staff", { remove: users.find((x) => x.name === name).id });
      await call("info", undefined, 401, staff);
      const found = (await call("search", { q: code })).items;
      assert.equal(found.length, 1);
      assert.equal(found[0].qty, id === "A" ? 5 : 9);
      assert.equal(found[0].price, port);
      const lookup = await call("chat", { text: "كود " + code, thread: tag });
      assert.equal(lookup.items.length, 1);
      assert.equal(lookup.items[0].price, port);
      const fixture =
        id === "A"
          ? "name,sku,price,qty\\nSynthetic A,IMP" + tag + ",123,8"
          : "qty,price,code,name\\n6,854,IMP" + tag + ",Synthetic B";
      const staged = await call(
        "upload/import",
        Buffer.from(fixture.replace("\\n", "\n")),
      );
      assert.equal(staged.count, 1);
      await call("import", { token: staged.token, confirm: true });
      const imported = await call("search", { q: "IMP" + tag });
      assert.equal(imported.items[0].price, id === "A" ? 123 : 854);
      const sync = await call("sync3", {});
      const backup = await call("backup");
      return { base, call, p, first, sync, backup, part: found[0], password };
    }
    const a = await lab("A", 18644),
      c = await lab("B", 18645);
    // Loopback transport uses the same approval/role middleware as paired LAN devices.
    async function pair(shop, role) {
      const page = await b.newPage();
      const link = await shop.call("mobile", {
        start: true,
        role,
        remember: true,
      });
      const origin = link.origin;
      assert(origin.startsWith("http://127.0.0.1:"));
      const send = async (route, data, expected = 200, as = page) => {
        const r = await as.request.fetch(origin + "/api/" + route, {
          headers: { Origin: origin },
          method: data ? "POST" : "GET",
          data,
        });
        assert.equal(r.status(), expected, route + " " + r.status());
        if (expected === 200) return r.json();
      };
      await send("info", null, 403);
      const challenge = await send("pair", {
        ticket: link.link.split("#pair=")[1],
      });
      await send("info", null, 403);
      const request = (await shop.call("pair-status")).requested;
      assert.equal(request.match, challenge.match);
      await shop.call("mobile", { decision: request.id, allow: true });
      const auth = await send("pair", { poll: challenge.poll });
      assert.equal(auth.role, role);
      await send("pair", { poll: challenge.poll }, 403);
      const sync = await send("sync3", {});
      assert.equal(sync.shop, shop.sync.shop);
      assert.equal(
        sync.items.find((x) => x.code === code).price,
        shop.part.price,
      );
      const scope = (await send("field-scope")).scope;
      assert.equal(scope, sync.grant.scope);
      await send("backup", null, 403);
      if (role === "viewer")
        await send("change", { op: "خصم", id: shop.part.id, n: 1 }, 403);
      return { page, send, scope, sync };
    }
    const left = await pair(a, "manager"),
      right = await pair(c, "manager");
    for (const [shop, device, foreign] of [
      [a, left, right],
      [c, right, left],
    ]) {
      const viewer = await pair(shop, "viewer");
      assert.notEqual(device.scope, viewer.scope);
      await device.send("info", null, 403, foreign.page);
      await viewer.send(
        "sync3",
        { shop: shop.sync.shop, scope: device.scope },
        400,
      );
      await device.send("sync3", { shop: foreign.sync.shop }, 400);
      await device.send("sync3", { grant: foreign.sync.grant }, 400);
      const status = await shop.call("pair-status");
      await shop.call("mobile", { revoke: status.devices.at(-1).id });
      await viewer.send("info", null, 403);
      await device.send("info");
      await shop.call("mobile", {});
    }
    console.log(
      "PASS four loopback devices, explicit approval, replay, isolation, viewer role and revocation",
    );
    assert.notEqual(a.first.draftId, c.first.draftId);
    assert.notEqual(a.sync.shop, c.sync.shop);
    for (const [x, y] of [
      [a, c],
      [c, a],
    ]) {
      await x.call("info", undefined, 401, y.p);
      await x.call("login", { password: y.password }, 400);
      await x.call("search", { q: code }, 409, x.p, {
        "X-Workspace": y.first.workspace,
      });
      await x.call("sync3", { shop: y.sync.shop }, 400);
      await x.call("sync3", { grant: y.sync.grant }, 400);
      await x.call("field-photo", { shop: y.sync.shop, data: "AAA" }, 400);
      await x.call("upload/restore", y.backup, 400);
      const preview = await x.call("upload/restore", x.backup);
      await y.call("import", { token: preview.token, confirm: true }, 400);
      const other = await b.newPage();
      await x.call("login", { password: x.password }, 200, other);
      await x.call(
        "import",
        { token: preview.token, confirm: true },
        400,
        other,
      );
      await x.call("logout", {}, 200, other);
      await x.call("info", undefined, 401, other);
      assert.equal(
        (await x.call("search", { q: code })).items[0].qty,
        x.part.qty,
      );
    }
    console.log(
      "PASS two independent shops, same SKU, staff, invoice and name, UI login, revocation, scoped backups, preview, sync and stale workspace",
    );
  } finally {
    await b.close();
  }
})();
