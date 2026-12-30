// Disposable catalogue only. Oracle is the manual inventory endpoint, never chat.
const base = require("./qa-url.cjs"),
  { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "chrome" }),
    p = await b.newPage();
  try {
    await require("./sign-in.cjs")(p, base);
    const lookup = async (data) =>
      (
        await p.request.post(base + "/api/search", {
          headers: { Origin: base },
          data: { limit: 20000, ...data },
        })
      ).json();
    await p.goto(base);
    await p.locator("nav button").nth(2).click();
    const input = p.getByPlaceholder(/اكتب سؤالك/),
      times = [],
      errors = [];
    async function ask(text) {
      const t = Date.now();
      await input.fill(text);
      const result = p.waitForResponse((r) => r.url() === base + "/api/chat");
      await input.press("Enter");
      const r = await result;
      const x = await r.json();
      assert.equal(r.status(), 200);
      assert(!x.changed && !x.token && !x.batch);
      await p.waitForFunction(
        () =>
          !document
            .querySelector("form input[placeholder*='سؤالك']")
            ?.form.querySelector("button")?.disabled,
      );
      times.push(Date.now() - t);
      return x;
    }
    const phrases = ["عندك", "محتاج أعرف سعر", "ممكن أشوف", "بكام", "عاوز"],
      parts = ["فانوس", "طلمبة مياه", "ماستر دبرياج", "دسك", "فلتر زيت"],
      cars = [
        "تويوتا",
        "نيسان",
        "فيجو",
        "هايس",
        "دبابة",
        "لانوس",
        "مازدا",
        "سوزوكي",
        "ديمكس",
        "هوندا",
      ];
    let n = 0;
    for (const part of parts)
      for (const car of cars) {
        const q = part + " " + car;
        const all = (await lookup({ q })).items;
        const visible = all.filter((x) => x.qty > 0);
        const actions = [
          [phrases[n++ % phrases.length] + " " + q + "؟", all],
          ["هات المتاح بس", visible],
          [
            "أقل من 900 ومعاك منه قطعتين؟",
            visible.filter((x) => x.price > 0 && x.price < 900 && x.qty >= 2),
          ],
        ];
        for (const [t, expected] of actions) {
          const x = await ask(t),
            map = new Map(expected.map((r) => [r.id, r]));
          if (
            x.count !== map.size ||
            x.items.length !== Math.min(12, map.size) ||
            x.items.some(
              (r) =>
                r.qty !== map.get(r.id)?.qty ||
                r.price !== map.get(r.id)?.price,
            )
          )
            errors.push([t, q, map.size, x.count]);
        }
        const amount = (n % 7) + 1,
          price = 215 + n;
        const calc = await ask(
          "لو الزبون خد " + amount + " بسعر " + price + " هيدفع كام؟",
        );
        if (calc.op !== "حساب" || !calc.answer.includes(String(amount * price)))
          errors.push(["calculation", n]);
      }
    await p.getByText("محادثة جديدة", { exact: false }).first().click();
    for (const origin of ["ياباني", "كوري", "صيني", "تايلاندي", "تايواني"]) {
      const rows = (await lookup({ q: "", origin })).items;
      const r = await ask("ممكن تقولي عندي كم قطعة من النوع ال" + origin + "؟");
      assert.deepEqual(r.summary, {
        matched: rows.length,
        units: rows.reduce((a, x) => a + (x.qty ?? 0), 0),
        available: rows.filter((x) => x.qty > 0).length,
        unknown: rows.filter((x) => x.qty === null).length,
      });
    }
    times.sort((x, y) => x - y);
    console.log({
      turns: times.length,
      errors: errors.length,
      p50: times[Math.floor(times.length * 0.5)],
      p95: times[Math.floor(times.length * 0.95)],
      examples: errors.slice(0, 5),
    });
    assert.equal(errors.length, 0);
  } finally {
    await b.close();
  }
})();
