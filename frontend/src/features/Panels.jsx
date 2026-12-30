import React, { useState, useEffect } from "react";
import { MatchEvidence } from "../components/MatchEvidence";
export function ChatCards({ items = [], choose }) {
  const [limit, L] = useState(4),
    [q, Q] = useState("");
  if (!items.length) return null;
  let list = items.filter((x) =>
    [x.name, x.code, x.brand, x.origin].join(" ").includes(q),
  );
  return (
    <div>
      <small>{list.length} نتيجة في الرسالة</small>
      {items.length > 4 && (
        <input
          placeholder="فلتر النتائج"
          value={q}
          onChange={(e) => Q(e.target.value)}
        />
      )}
      <div className="choices3">
        {list.slice(0, limit).map((x) => (
          <button key={x.id} onClick={() => choose(x)}>
            <b>{x.name}</b>
            <small>
              {x.brand} {x.origin} · {x.code}
            </small>
            <span>
              {x.price ?? "؟"} ج · الرصيد {x.qty ?? "؟"}{" "}
              <MatchEvidence item={x} />
            </span>
          </button>
        ))}
      </div>
      {list.length > limit && (
        <button onClick={() => L(limit + 6)}>عرض المزيد</button>
      )}
    </div>
  );
}
export function Health({ api }) {
  const [h, H] = useState(null),
    [err, E] = useState("");
  const [files, F] = useState([]);
  function load() {
    api("received")
      .then(F)
      .catch(() => {});
    api("health3")
      .then(H)
      .catch((e) => E(e.message));
  }
  useEffect(load, []);
  return (
    <details className="panel" open>
      <summary>حالة النظام · الإصدار ٣</summary>
      {err}
      {h && (
        <>
          <a href="/field.html">دفتر الموبايل ونقل ملف مشفّر</a>
          <details>
            <summary>صور فواتير الموبايل ({files.length})</summary>
            {files.map((f, i) => (
              <p key={f}>
                <a download={f + ".jpg"} href={"/api/received/" + f}>
                  حفظ فاتورة {i + 1} للمراجعة
                </a>
              </p>
            ))}
          </details>
          <p>
            قاعدة البيانات متصلة · {h.indexed} صنف في الفهرس · البحث الدلالي{" "}
            {h.semantic ? "جاهز" : "متوقف"} · الموديل {h.ai ? "جاهز" : "متوقف"}
          </p>
          <p>
            المتاح {h.free} جيجا · آخر نسخة {h.backup}
          </p>
          <p>
            رصيد مجهول {h.unknown} · أسعار للمراجعة {h.prices} · أكواد مكررة{" "}
            {h.duplicates}
          </p>
          <div className="flex wrap">
            <a download="catalog.xlsx" href="/api/template">
              قالب إكسيل
            </a>
            <button
              onClick={() =>
                api("reindex", {})
                  .then(load)
                  .catch((e) => E(e.message))
              }
            >
              تحديث الفهرس
            </button>
          </div>
        </>
      )}
    </details>
  );
}
const businessDate = new Intl.DateTimeFormat("en-CA", {
  timeZone: "Africa/Cairo",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});
function cairoDay() {
  const parts = Object.fromEntries(
    businessDate.formatToParts().map(({ type, value }) => [type, value]),
  );
  return [parts.year, parts.month, parts.day].join("-");
}
function Statement({ summary }) {
  return (
    <section aria-label="إجماليات الحركات" className="stack">
      <small>
        إجمالي النتائج المفلترة بالجنيه بتوقيت القاهرة • التراجع يُخصم في يومه
      </small>
      <div className="flex wrap">
        <b>بيع {summary.sales}</b>
        <b>مرتجع {summary.returns}</b>
        <b>صافي البيع {summary.netSales}</b>
        <b>مشتريات {summary.purchases}</b>
        {summary.adjustment !== 0 && (
          <b>تسوية أول بند بالمستند {summary.adjustment}</b>
        )}
        <b>صافي الشراء {summary.netPurchases}</b>
      </div>
      {summary.unknown > 0 && (
        <strong role="alert">
          الإجماليات ناقصة • {summary.unknown} بند بدون مبلغ مؤكد
        </strong>
      )}
    </section>
  );
}
export function Audit({ api, rows, children }) {
  const [day, setDay] = useState(cairoDay);
  useEffect(() => {
    const timer = setInterval(() => setDay(cairoDay()), 15000);
    return () => clearInterval(timer);
  }, []);
  const [start, A] = useState(""),
    [end, B] = useState(""),
    [kind, K] = useState(""),
    [q, Q] = useState("");
  const [page, P] = useState(0),
    [data, D] = useState({ items: [], count: null });
  useEffect(() => P(0), [start, end, kind, q]);
  useEffect(() => {
    let active = true;
    D({ items: [], count: null });
    const id = setTimeout(
      () =>
        api("history", { start, end, kind, q, offset: page * 40 })
          .then((d) => {
            if (active) D(d);
          })
          .catch((err) => alert(err.message)),
      180,
    );
    return () => {
      active = false;
      clearTimeout(id);
    };
  }, [start, end, kind, q, page, rows]);
  return (
    <>
      <div className="flex wrap">
        <input
          placeholder="بحث بالاسم أو الكود أو المسؤول"
          value={q}
          onChange={(e) => Q(e.target.value)}
        />
        <input type="date" value={start} onChange={(e) => A(e.target.value)} />
        <input type="date" value={end} onChange={(e) => B(e.target.value)} />
        <select value={kind} onChange={(e) => K(e.target.value)}>
          <option value="">كل العمليات</option>
          {[
            "بيع",
            "خصم",
            "زيادة",
            "توريد",
            "سعر",
            "أسعار",
            "مرتجع",
            "جرد",
            "استيراد",
            "تراجع",
          ].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <a
          download="today.xlsx"
          href={
            "/api/report?" +
            new URLSearchParams({ start: day, end: day, kind, q })
          }
        >
          تصدير اليوم
        </a>
        <a
          download="events.xlsx"
          href={"/api/report?" + new URLSearchParams({ start, end, kind, q })}
        >
          تصدير الفترة
        </a>
      </div>
      <div className="flex wrap">
        <button
          onClick={() => {
            const today = cairoDay();
            A(today);
            B(today);
          }}
        >
          النهارده
        </button>
        <button
          onClick={() => {
            const d = new Date(cairoDay() + "T00:00:00Z");
            d.setUTCDate(d.getUTCDate() - 1);
            const y = d.toISOString().slice(0, 10);
            A(y);
            B(y);
          }}
        >
          امبارح
        </button>
        <button disabled={!page} onClick={() => P(page - 1)}>
          السابق
        </button>
        <b>
          {data.count == null
            ? "جاري تحميل السجل…"
            : data.count + " حركة • صفحة " + (page + 1)}
        </b>
        <button
          disabled={(page + 1) * 40 >= data.count}
          onClick={() => P(page + 1)}
        >
          التالي
        </button>
      </div>
      {data.summary && <Statement summary={data.summary} />}
      {data.items.map(children)}
    </>
  );
}
const labels = {
  name: "الاسم",
  qty: "العدد",
  price: "بيع",
  cost: "شراء",
  code: "كود",
  origin: "المنشأ",
  brand: "الماركة",
  vehicle: "العربية",
  model: "موديل",
  years: "السنة",
  cat: "القسم",
  sub: "الفرعي",
};
export function Importer({ data, api, done }) {
  const [r, R] = useState(data),
    [busy, B] = useState(false),
    [dirty, D] = useState(false),
    [err, E] = useState("");
  async function run(map) {
    B(true);
    E("");
    try {
      const res = await api("import", {
        token: r.token,
        confirm: !map,
        mapping: map
          ? Object.fromEntries(r.meta.map((x) => [x.title, x]))
          : null,
      });
      if (map) {
        R(res);
        D(false);
      } else done();
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <div className="stack">
      <h2>{r.restore ? "مراجعة الاسترجاع" : "مراجعة الاستيراد"}</h2>
      {r.restore ? (
        <p>
          {r.legacy
            ? "نسخة قديمة بدون بصمة."
            : "تم التحقق من البصمة. بيانات المحل هتتحدث والحسابات والأجهزة هتفضل محلية."}{" "}
          {r.chats} محادثة و{r.bills} فاتورة. هتستبدل المخزون بـ {r.count} صنف و
          {r.logs} حركة
        </p>
      ) : (
        <>
          <p>
            إضافة {r.count - r.updates} · تحديث {r.updates} · مكرر أو بلا تغيير{" "}
            {r.skipped}
          </p>
          {r.meta.map((m) => (
            <details key={m.title}>
              <summary>{m.title} · ربط الأعمدة</summary>
              <label>
                رقم صف العنوان
                <input
                  type="number"
                  min="1"
                  defaultValue={m.row}
                  onChange={(e) => {
                    m.row = +e.target.value;
                    D(true);
                  }}
                />
              </label>
              <div className="grid">
                {Object.entries(labels).map(([k, v]) => (
                  <label key={k}>
                    {v}
                    <select
                      defaultValue={m.mapping[k] ?? ""}
                      onChange={(e) => {
                        if (e.target.value === "") delete m.mapping[k];
                        else m.mapping[k] = +e.target.value;
                        D(true);
                      }}
                    >
                      <option value="">تجاهل</option>
                      {m.columns.map((c, i) => (
                        <option key={i} value={i}>
                          {i + 1} · {c}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
            </details>
          ))}
          <button disabled={busy} onClick={() => run(true)}>
            تحديث المعاينة
          </button>
          <div style={{ maxHeight: 220, overflow: "auto" }}>
            {r.errors.map((v, i) => (
              <p key={i} className="warn">
                {v}
              </p>
            ))}
            {r.examples.map((x, i) => (
              <p key={i}>
                {x.source} · {x.name} {x.code}{" "}
                {Object.entries(x.previous || {})
                  .map(([k, v]) => labels[k] + " " + (v ?? "؟") + " ← " + x[k])
                  .join(" · ")}
              </p>
            ))}
          </div>
        </>
      )}
      {err && <p>{err}</p>}
      <button
        className="green"
        disabled={dirty || busy || !r.count}
        onClick={() => run(false)}
      >
        {busy
          ? "جاري الحفظ والفهرسة…"
          : r.restore
            ? "تأكيد الاستبدال"
            : "اعتماد الصفوف المقبولة فقط"}
      </button>
    </div>
  );
}
