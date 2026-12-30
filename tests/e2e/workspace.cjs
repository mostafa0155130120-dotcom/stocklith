const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  base = require("./qa-url.cjs"),
  { randomUUID } = require("node:crypto");
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const p = await b.newPage(),
      staff = await b.newPage(),
      again = await b.newPage(),
      errors = [];
    for (const page of [p, staff, again]) {
      page.on("pageerror", (err) => errors.push(err.message));
      page.setDefaultTimeout(7000);
    }
    const api = async (page, path, data, status = 200) => {
      const res = await page.request.fetch(base + "/api/" + path, {
        method: data ? "POST" : "GET",
        headers: { Origin: base },
        data,
      });
      assert.equal(res.status(), status, path);
      if (status === 200) return res.json();
    };
    const tag = randomUUID().slice(0, 8),
      code = "FAV" + tag,
      thread = randomUUID();
    await require("./sign-in.cjs")(p, base);
    const x = (
      await api(p, "change", {
        op: "إضافة",
        item: { name: "طرمبة اختبار " + tag, code, price: 33, qty: 8 },
      })
    ).after;
    const toggle = { op: "مفضلة", id: x.id, rev: x.rev };
    assert.equal((await api(p, "change", toggle)).after.fav, true);
    const find = async (page) =>
      (await api(page, "search", { q: code })).items[0].fav;
    const has = async (page) =>
      (await api(page, "info")).chats.some((c) => c.thread === thread);
    await api(p, "chat", { text: "كود " + code, thread });
    assert(await has(p));
    await api(p, "logout", {});
    await require("./sign-in.cjs")(again, base);
    assert(await has(again));
    assert(await find(again));
    const name = "QA" + tag,
      password = randomUUID();
    const id = (
      await api(again, "staff", { name, password, role: "manager" })
    ).find((x) => x.name === name).id;
    try {
      await api(staff, "login", { user: name, password });
      assert(!(await has(staff)));
      assert(!(await find(staff)));
      await api(staff, "chat/delete", { thread, confirm: true }, 400);
      await api(staff, "recovery", { phrase: randomUUID() }, 403);
      await again.goto(base);
      await again.locator("nav button").nth(2).click();
      await again.getByLabel("المحادثات", { exact: true }).selectOption(thread);
      await again.locator(".mine").filter({ hasText: code }).first().waitFor();
      await api(again, "chat/delete", { thread, confirm: true });
      assert(!(await has(again)));
      assert.equal((await api(again, "change", toggle)).after.fav, false);
      assert(!(await find(again)));
      assert.deepEqual(errors, []);
      console.log(
        "PASS relogin, reopen, delete, per-account favourites, staff recovery denied",
      );
    } finally {
      await api(again, "staff", { remove: id });
    }
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
