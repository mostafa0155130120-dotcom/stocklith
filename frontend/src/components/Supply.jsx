import React, { useEffect, useState } from "react";
import { dateLabel } from "../features/Admin";
import { money } from "../services/orderLabels";

export function Supply({ api, item }) {
  const [open, setOpen] = useState(false);
  const [pack, setPack] = useState("");
  const [request, calculate] = useState(null);
  const [data, setData] = useState(null);
  const [error, fail] = useState("");
  useEffect(() => {
    if (!open) return;
    let active = true;
    setData(null);
    fail("");
    api("supply", { id: item.id, pack: request })
      .then((result) => {
        if (active) setData(result);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [open, item.id, item.rev, request, api]);
  const plan = data?.plan;
  return (
    <details className="supply" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>الموردين وتكلفة الشراء</summary>
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p>جاري المراجعة…</p>
      ) : (
        <div className="stack">
          <strong>
            {plan.members > 1 ? "رصيد المجموعة المؤكدة" : "رصيد النوع ده"}{" "}
            {plan.total ?? "غير مسجل"} • حد التنبيه {plan.threshold}
          </strong>
          {plan.order == null ? (
            <p>راجع الأرصدة الناقصة قبل طلب أي كمية</p>
          ) : plan.order === 0 ? (
            <p>الرصيد أعلى من حد التنبيه</p>
          ) : (
            <>
              <b>الاحتياج المقترح {plan.order} قطعة لتجاوز حد التنبيه</b>
              <form
                className="flex wrap"
                onSubmit={(e) => {
                  e.preventDefault();
                  calculate(Number(pack));
                }}
              >
                <label>
                  عدد القطع في العبوة
                  <input
                    type="number"
                    min={1}
                    max={1000000}
                    step={1}
                    required
                    value={pack}
                    onChange={(e) => setPack(e.target.value)}
                  />
                </label>
                <button type="submit">احسب العبوات</button>
              </form>
              {plan.packs != null && plan.pack === Number(pack) && (
                <b role="status">
                  {plan.packs} عبوة × {plan.pack} = {plan.packs * plan.pack}{" "}
                  قطعة
                </b>
              )}
              <small>
                تقدير للمراجعة فقط. مفيش طلب بيتبعت أو تغيير في المخزون.
              </small>
            </>
          )}
          <strong>آخر توريدات الصنف ده بس</strong>
          {!data.purchases.length && (
            <small>مفيش حركات توريد مسجلة للصنف</small>
          )}
          {data.purchases.map((p) => (
            <div
              key={p.id}
              style={{
                borderTop: "1px solid #8ca79a",
                paddingBlock: 6,
                overflowWrap: "anywhere",
              }}
            >
              <b>
                {p.supplier || "مورد غير مسجل"} · الوحدة {money(p.unit)}
              </b>
              <div>
                الكمية {p.qty ?? "غير مسجلة"} • مستند{" "}
                <bdi>{p.reference || "—"}</bdi> • {dateLabel(p.date)}
              </div>
              <small>
                الحركة #{p.id} • {dateLabel(p.occurredAt)}
              </small>
            </div>
          ))}
        </div>
      )}
    </details>
  );
}
