import { saleError } from "../services/validation";
import { money, label } from "../services/orderLabels";
import React, { useState, useEffect } from "react";
import { Trash2, ArrowLeftRight } from "lucide-react";
export function Line({ r, pos, set, remove, kind, api, origin }) {
  const [q, Q] = useState("");
  const [matches, M] = useState([]);
  const invoice = kind === "توريد";
  useEffect(() => {
    let active = true;
    const t = setTimeout(async () => {
      if (q.trim()) {
        const v = await api("search", { q, limit: 8, origin });
        if (active) M(v.items.concat((v.suggestions || []).slice(0, 3)));
      }
    }, 240);
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, [q, origin]);
  const x = r.item;
  const options = q
    ? matches
    : (r.choices || []).filter(
        (x) => !origin || !x.country || x.country === origin,
      );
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
      {kind === "بيع" && x && saleError(r) && (
        <b role="alert" className="warn">
          {saleError(r)}
        </b>
      )}
      {kind === "بيع" && x && (
        <strong>
          الوحدة {money(x.price)} • الإجمالي{" "}
          {r.qty && x.price ? money(r.qty * x.price) : "راجع العدد والسعر"}
        </strong>
      )}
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
                {a.duplicateCode
                  ? " • الكود مكرر، راجع الوصف والعربية "
                  : a.codeConflict && " • الكود مختلف "}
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
            {op === "جرد"
              ? "الفعلي • الفرق " +
                (x?.qty == null ? "؟" : Number(r.qty) - x.qty)
              : "الكمية • " + op}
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
        {x && !(kind === "بيع" && saleError(r)) && (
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
