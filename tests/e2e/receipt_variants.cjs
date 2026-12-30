const qaUrl = require("./qa-url.cjs");
// Deliberately different totals, directions, widths and type sizes from the smoke fixtures.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const p = await browser.newPage(),
      base = qaUrl;
    await require("./sign-in.cjs")(p, qaUrl);
    await p.goto(base);
    const cases = [
      [7064, 40, 0, true, false, 255],
      [8652, 36, 0, true, true, 226],
      [5738, 42, 2.6, true, false, 255],
      [2691, 36, 0, false, true, 230],
      [7956, 33, 0, true, false, 255],
      [3417, 39, -1.5, true, false, 235],
      [6298, 35, 0, true, true, 255],
      [4953, 41, 1.2, false, false, 242],
      [8637, 38, 0, true, false, 211],
      [5169, 34, -2, true, true, 250],
    ];
    let rows = 0,
      codes = 0,
      complete = 0;
    for (const [i, params] of cases.entries()) {
      const items = [
        ["113U1", i + 2, 310.25 + i],
        ["T6000", i + 3, 182.5 + i],
      ];
      const sum = items.reduce((a, r) => a + r[1] * r[2], 0);
      const data = await p.evaluate(
        ({ params, items, sum }) => {
          const [num, size, slope, arabic, reverse, bg] = params;
          const c = document.createElement("canvas");
          c.width = 1800;
          c.height = 1000;
          const x = c.getContext("2d");
          x.fillStyle = "rgb(" + [bg, bg, bg].join(",") + ")";
          x.fillRect(0, 0, c.width, c.height);
          x.translate(900, 500);
          x.rotate((slope * Math.PI) / 180);
          x.translate(-900, -500);
          x.fillStyle = "#111";
          x.font = "bold " + size + "px Arial";
          const digits = (v) =>
            arabic
              ? String(v)
                  .replace(/\d/g, (n) => "٠١٢٣٤٥٦٧٨٩"[n])
                  .replaceAll(".", "٫")
              : String(v);
          x.fillText("رقم الفاتورة " + digits(num), 120, 130);
          x.fillText(digits("23-11-2026"), 850, 130);
          function row(y, values) {
            if (reverse) values.reverse();
            values.forEach((v, k) => x.fillText(v, 120 + k * 325, y));
          }
          row(265, ["الكود", "الصنف", "العدد", "السعر", "الإجمالي"]);
          items.forEach(([code, q, price], j) =>
            row(395 + j * 115, [
              code,
              j ? "فلتر" : "ماستر",
              digits(q),
              digits(price.toFixed(2)),
              digits((q * price).toFixed(2)),
            ]),
          );
          x.fillText("الإجمالي " + digits(sum.toFixed(2)), 120, 690);
          return c.toDataURL();
        },
        { params, items, sum },
      );
      if (process.env.QA32DIR)
        require("node:fs").writeFileSync(
          process.env.QA32DIR + "/variant" + i + ".png",
          Buffer.from(data.split(",")[1], "base64"),
        );
      const start = Date.now();
      const res = await p.request.post(base + "/api/invoice", {
        headers: { origin: base },
        data: { photo: data },
      });
      assert.equal(res.status(), 200);
      const d = await res.json();
      const valid = items.filter(([code, q, cost]) =>
        d.lines.some((r) => r.qty === q && r.cost === cost && r.code === code),
      );
      rows += items.filter(([, q, cost]) =>
        d.lines.some((r) => r.qty === q && r.cost === cost),
      ).length;
      codes += valid.length;
      complete += Number(
        d.lines.length === items.length &&
          valid.length === items.length &&
          +d.number === params[0] &&
          +d.total === sum &&
          d.date === "2026-11-23",
      );
      if (i === 4) {
        assert.equal(complete, 5);
        console.log("baseline", { rows, codes, complete });
        rows = codes = complete = 0;
      }
      console.log(
        i,
        Date.now() - start,
        d.number,
        d.date,
        d.total,
        sum,
        d.lines.map((r) => [r.code, r.qty, r.cost]),
      );
    }
    console.log("additional layouts", { rows, codes, complete });
    assert.equal(complete, 5);
  } finally {
    await browser.close();
  }
})();
