import React, { useState, useEffect } from "react";

import {
  Camera,
  Plus,
  Trash2,
  ArrowLeftRight,
  Check,
  ShoppingCart,
} from "lucide-react";
const money = (n) =>
  Number(n || 0).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " ج";
const label = (x) =>
  [x.name, x.brand, x.code, "#" + x.id].filter(Boolean).join(" · ");
const empty = () => ({ qty: 1, name: "", cost: "", choices: [] });

function Line({ r, pos, set, remove, kind, api }) {
  const [q, Q] = useState("");
  const [matches, M] = useState([]);
  const invoice = kind === "توريد";
  useEffect(() => {
    let active = true;
    const t = setTimeout(async () => {
      if (q.trim()) {
        const v = await api("search", { q, limit: 8 });
        if (active) M(v.items);
      }
    }, 240);
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, [q]);
  const x = r.item;
  const options = q ? matches : r.choices || [];
  const op =
    kind === "بيع"
      ? "خصم"
      : kind === "أسعار"
        ? "سعر"
        : kind === "جرد"
          ? "جرد"
          : r.op || "زيادة";
  return (
    <div className={invoice ? "line stack" : "line stack smallLine"}>
      <div className="flex wrap">
        <strong>
          {pos + 1}. {r.name || op} {r.code}{" "}
        </strong>
        <button className="plain" onClick={remove}>
          <Trash2 />
          حذف
        </button>
      </div>
      {invoice && (
        <div className="flex wrap">
          <label>
            الوصف المقروء
            <input
              value={r.name}
              onChange={(e) => set({ name: e.target.value, item: null })}
            />
          </label>
          <label>
            الكود
            <input
              value={r.code || ""}
              onChange={(e) => set({ code: e.target.value, item: null })}
            />
          </label>
        </div>
      )}
      {x ? (
        <button className="picked" onClick={() => set({ item: null })}>
          {label(x)} • الرصيد {x.qty ?? "؟"} • تغيير
        </button>
      ) : (
        <>
          <div className="flex">
            <input
              style={{ flex: 1, minWidth: 0 }}
              placeholder="اختار الصنف بالاسم أو الكود"
              value={q}
              onChange={(e) => Q(e.target.value)}
            />
          </div>
          <div className="choices">
            {options.map((a) => (
              <button
                key={a.id}
                onClick={() =>
                  set({
                    item: a,
                    price: r.delta ? Number(a.price) + r.delta : r.price,
                  })
                }
              >
                {label(a)} • رصيد {a.qty ?? "؟"} • {money(a.price)}{" "}
                {a.remembered
                  ? " • اخترته قبل كده لنفس المورد"
                  : a.similar
                    ? "(مشابه)"
                    : ""}
              </button>
            ))}
          </div>
          {invoice && (
            <button onClick={() => set({ create: true })}>
              ＋ إضافة صنف جديد برصيد صفر
            </button>
          )}
        </>
      )}
      {invoice && r.proof && (
        <div className="proof">
          <strong>صفحة {r.page + 1} · السطر من الأصل</strong>
          <img src={r.proof.crop} alt="سطر الفاتورة" />
          <p>
            قراءة الأعمدة • {r.proof.qty} × {money(r.proof.cost)} ={" "}
            {money(r.proof.total)}
          </p>
          {(r.qty != r.proof.qty || r.cost != r.proof.cost) && (
            <button
              onClick={() => set({ qty: r.proof.qty, cost: r.proof.cost })}
            >
              استخدم قراءة الأعمدة
            </button>
          )}
        </div>
      )}
      {invoice && x && (x.lastCost || x.cost) && (
        <p>
          آخر شراء {money(x.lastCost || x.cost)} • فرق الوحدة{" "}
          {money(r.cost - (x.lastCost || x.cost))}
        </p>
      )}
      {invoice &&
      (r.warning ||
        (invoice && r.total && Math.abs(r.total - r.qty * r.cost) > 0.01)) ? (
        <p className="warn">
          راجع الأعمدة من الصورة • الكمية بالقراءة الثانية{" "}
          {r.check ?? "غير واضحة"} • إجمالي السطر المقروء {money(r.total)}
        </p>
      ) : null}
      <div className="flex wrap">
        {op !== "سعر" && (
          <label>
            {op === "جرد" ? "الرصيد الفعلي" : "الكمية • " + op}
            <input
              type="number"
              value={r.qty}
              onChange={(e) => set({ qty: e.target.value })}
            />
          </label>
        )}
        {invoice && (
          <>
            <button onClick={() => set({ qty: r.cost, cost: r.qty })}>
              <ArrowLeftRight />
              تبديل
            </button>
            <label>
              شراء الوحدة
              <input
                type="number"
                value={r.cost}
                onChange={(e) => set({ cost: e.target.value })}
              />
            </label>
          </>
        )}
        {op === "سعر" && (
          <label>
            السعر الجديد
            <input
              type="number"
              value={r.price ?? ""}
              onChange={(e) => set({ price: e.target.value })}
            />
          </label>
        )}
        {x && (
          <b>
            {op === "سعر"
              ? money(x.price) + " ← " + money(r.price)
              : "الرصيد بعد الحركة " +
                (op === "جرد"
                  ? r.qty
                  : x.qty == null
                    ? "؟"
                    : Number(x.qty) + (op === "خصم" ? -1 : 1) * Number(r.qty))}
          </b>
        )}
      </div>
      {invoice && (
        <label className="flex">
          <input
            type="checkbox"
            style={{ width: 22, height: 22 }}
            disabled={!x}
            checked={!!r.reviewed}
            onChange={(e) => set({ reviewed: e.target.checked })}
          />
          راجعت الصنف والعدد وسعر الشراء • {money(r.qty * r.cost)}
        </label>
      )}
    </div>
  );
}
export function Order({ api, saveNew, info, refresh, initial, notify }) {
  const [kind, K] = useState(initial.kind),
    [rows, R] = useState(initial.rows),
    [photo, P] = useState(""),
    [head, H] = useState({}),
    [busy, B] = useState(false),
    [preview, V] = useState(null),
    [error, E] = useState(""),
    [newAt, A] = useState(-1);
  const [pages, setPages] = useState([]),
    [archive, setArchive] = useState(null),
    [progress, setProgress] = useState(""),
    [zoom, Z] = useState(false);
  const invoice = kind === "توريد";
  useEffect(() => {
    const key = "draft3:" + info.shop.name;
    if (rows.length) {
      try {
        localStorage.setItem(key, JSON.stringify({ kind, rows, head }));
      } catch {
        E("المساحة مش كفاية لحفظ المسودة");
      }
    }
  }, [rows, kind, head]);
  useEffect(() => {
    const key = "draft3:" + info.shop.name;
    const d = localStorage.getItem(key);
    if (d && !rows.length && confirm("تكمل المسودة المحفوظة؟")) {
      const v = JSON.parse(d);
      K(v.kind);
      R(v.rows);
      H(v.head);
    }
  }, []);
  const [findBill, find] = useState(""),
    [delta, deltaSet] = useState(0);
  const [percent, percentSet] = useState(0);
  const total = rows.reduce(
    (a, r) => a + Number(r.qty) * (invoice ? r.cost : r.item?.price || 0),
    0,
  );
  useEffect(() => {
    function add(ev) {
      if (ev.key === "F2" && !preview && !busy && !archive) {
        ev.preventDefault();
        R((old) => [...old, empty()]);
        setTimeout(
          () =>
            [...document.querySelectorAll(".line input[placeholder]")]
              .at(-1)
              ?.focus(),
          80,
        );
      }
    }
    window.addEventListener("keydown", add);
    return () => window.removeEventListener("keydown", add);
  }, [preview, busy, archive]);
  function reset(k) {
    localStorage.removeItem("draft3:" + info.shop.name);
    K(k);
    R([]);
    P("");
    setPages([]);
    setArchive(null);
    setProgress("");
    H({});
    V(null);
    E("");
    A(-1);
  }
  async function run(task) {
    B(true);
    E("");
    try {
      await task();
    } catch (e) {
      E(e.message);
      notify(e.message);
    } finally {
      B(false);
    }
  }
  async function showArchive() {
    const entries = await api("archive");
    setArchive(entries);
  }
  function read(files) {
    const chosen = Array.from(files);
    if (!chosen.length || (rows.length && !confirm("استبدال المسودة الحالية؟")))
      return;
    run(async () => {
      reset("توريد");
      const photos = [];
      for (const file of chosen) {
        const response = await fetch("/api/pages", {
          method: "POST",
          body: file,
        });
        const rendered = await response.json();
        if (!response.ok) throw Error(rendered.detail);
        photos.push(...rendered);
      }
      if (photos.length > 12) throw Error("الحد ١٢ صفحة");
      setPages(photos);
      P(photos[0]);
      const lines = [],
        problems = [],
        meta = {};
      for (let i = 0; i < photos.length; i++) {
        setProgress("براجع صفحة " + (i + 1) + " من " + photos.length);
        const d = await api("invoice", { photo: photos[i] });
        if (d.duplicate) meta.duplicate = true;
        if (meta.number && d.number && meta.number !== d.number)
          problems.push("راجع رقم الفاتورة، فيه اختلاف بين الصفحات");
        meta.number ||= d.number;
        meta.date ||= d.date;
        meta.discount ||= d.discount;
        meta.supplier ||= d.supplier;
        meta.total = d.total || meta.total;
        problems.push(...(d.issues || []));
        for (const row of d.lines) lines.push({ ...row, page: i });
      }
      if (meta.duplicate) problems.push("فيه صفحة اتسجلت قبل كده");
      if (!lines.length) problems.push("مفيش سطور مقروءة. أضف البنود يدوي.");
      H(meta);
      R(lines);
      E(problems.join(" • "));
      setProgress("");
    });
  }
  function prepare() {
    run(async () => {
      const lines = rows.map((r) => ({
        id: r.item?.id,
        rev: r.item?.rev,
        qty: r.qty === "" ? null : Number(r.qty),
        price: Number(r.price),
        cost: Number(r.cost),
        reviewed: r.reviewed,
        supplierText: r.code || r.name,
        op: r.op,
      }));
      V(
        await api("prepare", {
          kind,
          lines,
          supplier: head.supplier,
          number: head.number,
          date: head.date,
          discount: head.discount,
          digest: head.digest,
          pages,
          declared: head.total,
          adjustment: head.adjustment,
        }),
      );
    });
  }
  function commit() {
    run(async () => {
      const result = await api("commit", { ticket: preview.ticket });
      reset(kind);
      await refresh();
      notify("اتسجلت العملية • " + result.count + " بند");
    });
  }
  return (
    <div className="stack">
      {invoice && (
        <div className="steps">
          <b className={!pages.length && !rows.length ? "now" : ""}>١ تصوير</b>
          <b className={rows.length && !preview ? "now" : ""}>
            ٢ مراجعة {rows.filter((r) => r.reviewed).length} / {rows.length}
          </b>
          <b className={preview ? "now" : ""}>٣ تأكيد</b>
        </div>
      )}
      <div className="flex wrap">
        {["توريد", "بيع", "مرتجع", "جرد", "أسعار"].map((k) => (
          <button
            key={k}
            disabled={busy}
            className={k === kind ? "green" : ""}
            onClick={() => {
              if (!rows.length || confirm("تبدأ عملية جديدة؟")) reset(k);
            }}
          >
            {k === "توريد" ? "فاتورة مشتريات" : k === "بيع" ? "بيع سريع" : k}
          </button>
        ))}
      </div>
      {invoice && !preview && (
        <button
          disabled={busy}
          onClick={() => (archive ? setArchive(null) : run(showArchive))}
        >
          {archive ? "إغلاق الأرشيف" : "أرشيف المشتريات"}
        </button>
      )}
      {archive && (
        <div className="panel stack">
          {!archive.length && "لسه مفيش فواتير"}
          <input
            placeholder="المورد أو رقم الفاتورة"
            value={findBill}
            onChange={(e) => find(e.target.value)}
          />
          {archive
            .filter((a) =>
              [a.supplier, a.number, a.time].join(" ").includes(findBill),
            )
            .map((a) => (
              <details key={a.id}>
                <summary>
                  {a.supplier} • {a.number} • {a.time} •{" "}
                  {money(a.declared || a.total)} {a.reversed ? "· ملغاة" : ""}
                </summary>
                {a.lines.map((l) => (
                  <p key={l.id}>
                    {l.name} {l.code} • {l.n} × {money(l.unit)}
                  </p>
                ))}
                <button
                  onClick={() =>
                    run(async () => {
                      const pics = await api("document/" + a.id);
                      pics.forEach((src, i) => {
                        const link = document.createElement("a");
                        link.href = src;
                        link.download = "page-" + (i + 1) + ".jpg";
                        link.click();
                      });
                    })
                  }
                >
                  تنزيل الصور
                </button>
                {!a.reversed && (
                  <button
                    onClick={() => {
                      if (
                        confirm(
                          "عكس الفاتورة بالكامل؟ بعدها تقدر تسجلها بالتصحيح",
                        )
                      )
                        run(async () => {
                          await api("revert", { group: a.group });
                          await showArchive();
                          await refresh();
                        });
                    }}
                  >
                    عكس الفاتورة
                  </button>
                )}
              </details>
            ))}
        </div>
      )}
      {invoice && !preview && (
        <div className="panel stack">
          <div className="flex wrap">
            <label className="camera green">
              <Camera />
              تصوير الفاتورة
              <input
                hidden
                type="file"
                accept="image/*"
                capture="environment"
                disabled={busy}
                onChange={(e) => {
                  read(e.target.files);
                  e.target.value = "";
                }}
              />
            </label>
            <label className="camera">
              صور أو PDF
              <input
                hidden
                type="file"
                multiple
                accept="image/*,application/pdf"
                disabled={busy}
                onChange={(e) => {
                  read(e.target.files);
                  e.target.value = "";
                }}
              />
            </label>
          </div>
          <small>
            صوّر الصفحة كاملة والمبالغ واضحة. التوريد بيزوّد الكمية ويحفظ سعر
            الشراء. سعر البيع مستقل.
          </small>
          <div className="flex wrap">
            {[
              ["supplier", "المورد"],
              ["number", "رقم الفاتورة"],
              ["date", "تاريخ المورد"],
              ["discount", "الخصم للمراجعة فقط"],
              ["total", "الإجمالي بالصورة"],
              ["adjustment", "ضريبة أو خصم بالسالب"],
            ].map(([k, t]) => (
              <label key={k}>
                {t}
                <input
                  disabled={busy}
                  value={head[k] || ""}
                  onChange={(e) => H({ ...head, [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
        </div>
      )}
      {busy && (
        <b>
          {progress} جاري التنفيذ… قراءة الصورة ومراجعة الأعمدة ممكن تاخد كام
          دقيقة.
        </b>
      )}
      {error && <p className="warn">{error}</p>}
      <div className={photo ? "review" : "stack"}>
        {photo && (
          <div className="sheet">
            <div className="flex wrap">
              {pages.map((pic, i) => (
                <button key={i} onClick={() => P(pic)}>
                  ص {i + 1}
                </button>
              ))}
              <button onClick={() => Z(!zoom)}>
                {zoom ? "تصغير" : "تكبير"}
              </button>
            </div>
            <img style={{ width: zoom ? "180%" : "100%" }} src={photo} />
          </div>
        )}
        <div className="stack">
          {preview ? (
            <div className="panel stack">
              <h2>
                تأكيد {kind} {head.number} {head.supplier}
              </h2>
              {rows.map((r, i) => (
                <p key={i}>
                  {label(r.item)} • الرصيد {r.item.qty ?? "؟"} ←{" "}
                  {preview.lines[i].op === "جرد"
                    ? r.qty
                    : preview.lines[i].op === "سعر" || r.item.qty == null
                      ? (r.item.qty ?? "؟")
                      : r.item.qty +
                        (preview.lines[i].op === "خصم" ? -1 : 1) *
                          Number(r.qty)}{" "}
                  • البيع {r.item.price ?? "؟"}{" "}
                  {invoice &&
                    " • الشراء " +
                      (r.item.cost ?? r.item.lastCost ?? "؟") +
                      " ← " +
                      r.cost}{" "}
                  • {preview.lines[i].op}{" "}
                  {preview.lines[i].op === "سعر" ? money(r.price) : r.qty}{" "}
                  {invoice ? " × " + money(r.cost) : ""}
                </p>
              ))}
              {["توريد", "بيع"].includes(kind) && (
                <b>الإجمالي {money(preview.total)}</b>
              )}
              {invoice &&
                Math.abs(
                  Number(head.total) - Number(head.adjustment || 0) - total,
                ) > 0.01 && (
                  <p className="warn">
                    الإجمالي مختلف عن الفاتورة. راجع الخصم والضريبة والبنود قبل
                    الاعتماد.
                  </p>
                )}
              <button disabled={busy} onClick={() => V(null)}>
                رجوع للتعديل
              </button>
              <button className="green" disabled={busy} onClick={commit}>
                تأكيد وتحديث المخزون
              </button>
            </div>
          ) : (
            <>
              {kind === "أسعار" && (
                <div className="flex wrap">
                  <input
                    placeholder="نسبة التغيير %"
                    type="number"
                    onChange={(e) => percentSet(+e.target.value)}
                  />
                  <input
                    type="number"
                    placeholder="فرق بالجنيه"
                    onChange={(e) => deltaSet(+e.target.value)}
                  />
                  <button
                    onClick={() =>
                      R(
                        rows.map((r) =>
                          r.item?.price
                            ? {
                                ...r,
                                price: +(
                                  r.item.price * (1 + percent / 100) +
                                  delta
                                ).toFixed(2),
                              }
                            : r,
                        ),
                      )
                    }
                  >
                    تطبيق على المختار
                  </button>
                  <select
                    defaultValue=""
                    onChange={(e) => {
                      const cat = e.target.value;
                      if (cat)
                        run(async () => {
                          const data = await api("search", { cat, limit: 501 });
                          if (data.count > 500)
                            throw Error("القسم كبير، اختار الأصناف يدوي");
                          R(
                            data.items
                              .filter((x) => x.price)
                              .map((item) => ({
                                item,
                                price: +(
                                  item.price *
                                  (1 + percent / 100)
                                ).toFixed(2),
                              })),
                          );
                        });
                    }}
                  >
                    <option value="">تطبيق النسبة على قسم</option>
                    {info.cat.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </div>
              )}
              {rows.map((r, i) => (
                <Line
                  key={i + "-" + rows.length}
                  pos={i}
                  r={r}
                  kind={kind}
                  api={api}
                  remove={() => {
                    if (rows.length === 1)
                      localStorage.removeItem("draft3:" + info.shop.name);
                    R(rows.filter((_, j) => i !== j));
                  }}
                  set={(patch) => {
                    if (patch.create) {
                      A(i);
                      return;
                    }
                    R(
                      rows.map((v, j) =>
                        j === i ? { ...v, reviewed: false, ...patch } : v,
                      ),
                    );
                  }}
                />
              ))}
              <div className="flex dock3">
                <button disabled={busy} onClick={() => R([...rows, empty()])}>
                  <Plus />
                  إضافة بند · F2
                </button>
                {["توريد", "بيع"].includes(kind) && (
                  <h3>
                    إجمالي البنود{" "}
                    {rows.some((r) =>
                      invoice ? !Number(r.cost) : !r.item?.price,
                    )
                      ? "راجع الأسعار"
                      : money(total)}
                  </h3>
                )}
                <button
                  disabled={
                    busy ||
                    !rows.length ||
                    head.duplicate ||
                    (invoice && rows.some((r) => !r.reviewed))
                  }
                  className="green"
                  onClick={prepare}
                >
                  مراجعة {rows.length} بند
                </button>
              </div>
            </>
          )}
        </div>
      </div>
      {newAt >= 0 && (
        <div className="overlay">
          <section>
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                const item = Object.fromEntries(new FormData(e.target));
                run(async () => {
                  const result = await api("change", {
                    op: "إضافة",
                    item: {
                      ...item,
                      price: item.price ? Number(item.price) : null,
                      qty: 0,
                    },
                  });
                  R(
                    rows.map((r, i) =>
                      i === newAt ? { ...r, item: result.after } : r,
                    ),
                  );
                  A(-1);
                  await refresh();
                });
              }}
            >
              <h3>إنشاء صنف مستقل برصيد صفر</h3>
              {["name", "code", "brand", "cat", "price"].map((k, i) => (
                <label key={k}>
                  {["الاسم", "الكود", "الماركة", "القسم", "سعر البيع"][i]}
                  <input
                    name={k}
                    defaultValue={rows[newAt][k]}
                    required={k === "name"}
                  />
                </label>
              ))}
              <button disabled={busy}>حفظ الصنف فقط</button>
              <button type="button" onClick={() => A(-1)}>
                إلغاء
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
