import React, { useState, useEffect } from "react";
import { BrowserMultiFormatReader } from "@zxing/browser";
import {
  Camera,
  Plus,
  Trash2,
  ArrowLeftRight,
  Check,
  ShoppingCart,
  ScanBarcode,
} from "lucide-react";
const money = (n) =>
  Number(n || 0).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " ج";
const label = (x) =>
  [x.name, x.brand, x.code, "#" + x.id].filter(Boolean).join(" · ");
const empty = () => ({ qty: 1, name: "", cost: "", choices: [] });
export async function barcode(file, done) {
  if (!file) return;
  const url = URL.createObjectURL(file);
  try {
    const result = await new BrowserMultiFormatReader().decodeFromImageUrl(url);
    done(result.getText());
  } catch {
    alert("الكود مش واضح. صوّر الباركود لوحده في إضاءة كويسة.");
  } finally {
    URL.revokeObjectURL(url);
  }
}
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
    <div className="line stack">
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
            <label className="camera">
              <ScanBarcode />
              <input
                hidden
                type="file"
                accept="image/*"
                capture="environment"
                onChange={(e) => barcode(e.target.files[0], Q)}
              />
            </label>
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
                {a.similar ? "(مشابه)" : ""}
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
      {x && r.create && null}
      {r.warning ||
      (invoice && r.total && Math.abs(r.total - r.qty * r.cost) > 0.01) ? (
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
  const invoice = kind === "توريد";
  const [percent, percentSet] = useState(0);
  const total = rows.reduce(
    (a, r) => a + Number(r.qty) * (invoice ? r.cost : r.item?.price || 0),
    0,
  );
  function reset(k) {
    K(k);
    R([]);
    P("");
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
  function read(file) {
    if (!file) return;
    run(async () => {
      const raw = await createImageBitmap(file);
      const canvas = document.createElement("canvas"),
        scale = Math.min(1, 1850 / Math.max(raw.width, raw.height));
      canvas.width = raw.width * scale;
      canvas.height = raw.height * scale;
      canvas.getContext("2d").drawImage(raw, 0, 0, canvas.width, canvas.height);
      raw.close();
      const image = canvas.toDataURL("image/jpeg", 0.95);
      P(image);
      R([]);
      H({});
      const data = await api("invoice", { photo: image });
      H(data);
      R(data.lines);
      if (data.duplicate) E("الفاتورة دي اتسجلت قبل كده");
      else if (!data.lines.length)
        E("مفيش بنود واضحة. جرّب صورة أقرب أو أدخلها يدوي.");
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
        op: r.op,
      }));
      V(
        await api("prepare", {
          kind,
          lines,
          supplier: head.supplier,
          number: head.number,
          digest: head.digest,
        }),
      );
    });
  }
  function commit() {
    run(async () => {
      const result = await api("commit", { ticket: preview.ticket });
      notify("اتسجلت العملية • " + result.count + " بند");
      reset(kind);
      await refresh();
    });
  }
  return (
    <div className="stack">
      <div className="flex wrap">
        {["توريد", "بيع", "جرد", "أسعار"].map((k) => (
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
                  read(e.target.files[0]);
                  e.target.value = "";
                }}
              />
            </label>
            <label className="camera">
              اختيار صورة
              <input
                hidden
                type="file"
                accept="image/*"
                disabled={busy}
                onChange={(e) => {
                  read(e.target.files[0]);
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
              ["total", "الإجمالي بالصورة"],
            ].map(([k, t]) => (
              <label key={k}>
                {t}
                <input
                  value={head[k] || ""}
                  onChange={(e) => H({ ...head, [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
        </div>
      )}
      {busy && (
        <b>جاري التنفيذ… قراءة الصورة ومراجعة الأعمدة ممكن تاخد كام دقيقة.</b>
      )}
      {error && <p className="warn">{error}</p>}
      <div className={photo ? "review" : "stack"}>
        {photo && (
          <a className="sheet" href={photo} download="invoice.jpg">
            <img src={photo} />
          </a>
        )}
        <div className="stack">
          {preview ? (
            <div className="panel stack">
              <h2>
                تأكيد {kind} {head.number} {head.supplier}
              </h2>
              {rows.map((r, i) => (
                <p key={i}>
                  {label(r.item)} • {preview.lines[i].op}{" "}
                  {preview.lines[i].op === "سعر" ? money(r.price) : r.qty}{" "}
                  {invoice ? " × " + money(r.cost) : ""}
                </p>
              ))}
              {["توريد", "بيع"].includes(kind) && (
                <b>الإجمالي {money(preview.total)}</b>
              )}
              {invoice && Math.abs(Number(head.total) - total) > 0.01 && (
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
                  key={i}
                  pos={i}
                  r={r}
                  kind={kind}
                  api={api}
                  remove={() => R(rows.filter((_, j) => i !== j))}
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
              <button disabled={busy} onClick={() => R([...rows, empty()])}>
                <Plus />
                إضافة بند
              </button>
              {["توريد", "بيع"].includes(kind) && (
                <h3>إجمالي البنود {money(total)}</h3>
              )}
              <button
                disabled={busy || !rows.length || head.duplicate}
                className="green"
                onClick={prepare}
              >
                مراجعة {rows.length} بند
              </button>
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
                    item: { ...item, price: Number(item.price), qty: 0 },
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
                    required={k === "name" || k === "cat"}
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
