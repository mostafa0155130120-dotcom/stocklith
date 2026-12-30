// The oracle uses newly inserted identities, never the assistant's own search.
const base = require("./qa-url.cjs"),
  { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  { randomUUID } = require("node:crypto");

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 768 },
    });
    const errors = [],
      elapsed = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.setDefaultTimeout(9000);
    await require("./sign-in.cjs")(page, base);
    const api = async (path, data) => {
      const r = await page.request.post(base + "/api/" + path, {
        headers: { Origin: base },
        data,
      });
      assert.equal(r.status(), 200, path);
      return r.json();
    };
    const marker = "w" + Number.parseInt(randomUUID().slice(0, 7), 16);
    const insert = async (generation, side, year, price, qty) => {
      const row = (
        await api("change", {
          op: "إضافة",
          item: {
            name: [
              "كشاف خلفي ميتسوبيشي لانسر",
              generation,
              side,
              year,
              marker,
            ].join(" "),
            code: "BR" + randomUUID().slice(0, 8),
            qty,
            price,
          },
        })
      ).after;
      assert(!row.model);
      return row;
    };
    const first = await insert("بومة", "شمال", 2010, 142, 6),
      correct = await insert("شارك", "شمال", 2010, 217.75, 5),
      decoy = await insert("شارك", "شمال", 2013, 111, 9),
      wrong = await insert("بومة", "يمين", 2011, 102, 8);

    await page.goto(base);
    await page.locator("nav button").nth(2).click();
    await page.getByText("محادثة جديدة", { exact: true }).click();
    const ask = async (query, rows, answer) => {
      const start = Date.now(),
        input = page.getByPlaceholder(/اكتب سؤالك/);
      await input.fill(query);
      const pending = page.waitForResponse(
        (r) => r.url() === base + "/api/chat",
      );
      await input.press("Enter");
      const response = await pending;
      assert.equal(response.status(), 200);
      const result = await response.json();
      assert(!result.token && !result.changed && !result.batch, query);
      const identity = (x) => [x.id, x.qty, x.price];
      assert.deepEqual(result.items.map(identity), rows.map(identity), query);
      const pane = page
        .locator(".scroll > div")
        .filter({ has: page.locator(".mine").filter({ hasText: query }) })
        .last()
        .locator(".answer");
      await pane.filter({ hasText: answer }).waitFor();
      assert((await pane.innerText()).includes(answer));
      assert.equal(await pane.locator("button.green").count(), 0);
      elapsed.push(Date.now() - start);
    };
    await ask("كشاف خلفي لانسر بومة 2010 يمين " + marker, [], "مفيش تطابق");
    await ask("ممكن الجانب التاني؟", [first], first.name);
    await ask("قصدي الشارك مش البومة", [correct], correct.name);
    await ask("ثمن ٣ منهم كام؟", [correct], "653.25");
    await ask("لو خدت اتنين منه هيفضل كام", [correct], "هيفضل 3");
    await ask("ينفع للاتنين؟", [], "توافق");
    for (const row of [first, correct, decoy, wrong]) {
      const found = (await api("search", { q: row.code })).items;
      assert.deepEqual(
        found.map((x) => [x.id, x.qty, x.rev]),
        [[row.id, row.qty, row.rev]],
      );
    }
    assert.deepEqual(errors, []);
    console.log(
      "PASS grounded chat, rendered prices, no writes",
      elapsed,
      "ms",
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
