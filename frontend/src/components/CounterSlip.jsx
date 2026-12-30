import React, { useState } from "react";
import { createPortal, flushSync } from "react-dom";
import { Printer } from "lucide-react";
import { money } from "../services/orderLabels";

// Keep only the customer-facing fields. Unit prices come from the server's
// validated ticket, never a subsequent catalogue lookup.
export function saleSnapshot(rows, preview) {
  const lines = preview.lines.map(({ id, rev, unit, n }, i) => {
    const { item, qty } = rows[i];
    if (item.id !== id || item.rev !== rev || +qty !== n || item.price !== unit)
      throw new Error("البنود اتغيرت. راجع الاختيارات والأسعار من جديد.");
    return { id, name: item.name, brand: item.brand, code: item.code, unit, n };
  });
  return { lines, total: preview.total, time: new Date() };
}

const printStyles = `
@media print {
 body > :not(.counterPaper) { display:none !important }
 body,html {display:block!important;overflow:visible!important;height:auto!important;margin:0!important;background:#fff!important}
 body > .counterPaper, body > .counterPaper * {visibility:visible!important; color:#142423!important}
 .counterPaper {display:block!important; font:12pt/1.6 Arial,sans-serif}
 .counterPaper header {display:block;position:static;margin:0 0 1em;padding:0;border-bottom:3px solid}
 .counterPaper h1 {font:bold 19pt Arial;margin:0 0 .4em}
 .counterPaper table {width:100%;border-collapse:collapse}
 .counterPaper td,.counterPaper th {padding:6pt 3pt;text-align:right;border-bottom:1px solid #9aabaa;overflow-wrap:anywhere}
 .counterPaper tr {break-inside:avoid}
 .counterPaper p {margin:8pt 0}
 .counterPaper strong {font-size:14pt}
}
`;
export function CounterSlip({ shop, slip, disabled }) {
  const [printing, setPrinting] = useState(false);
  const title = slip.sold ? "إيصال بيع" : "عرض سعر";
  function print() {
    flushSync(() => setPrinting(true));
    try {
      window.print();
    } finally {
      setPrinting(false);
    }
  }
  return (
    <>
      <button type="button" disabled={disabled} onClick={print}>
        <Printer size={18} />
        طباعة {title}
      </button>
      {printing &&
        createPortal(
          <section
            className="counterPaper"
            dir="rtl"
            lang="ar"
            style={{ display: "none" }}
          >
            <style>{printStyles}</style>
            <header>
              <h1>
                {shop.name} · {title}
              </h1>
              <div>
                {shop.address} <bdi>{shop.phone}</bdi>
              </div>
              <div>
                {slip.time.toLocaleString("ar-EG", {
                  timeZone: "Africa/Cairo",
                  dateStyle: "medium",
                  timeStyle: "short",
                })}{" "}
                • توقيت القاهرة
              </div>
              {slip.group && (
                <div>
                  رقم العملية <bdi>{slip.group}</bdi>
                </div>
              )}
            </header>
            <table>
              <thead>
                <tr>
                  <th>الصنف والكود</th>
                  <th>العدد</th>
                  <th>سعر الوحدة</th>
                  <th>الإجمالي</th>
                </tr>
              </thead>
              <tbody>
                {slip.lines.map((line) => (
                  <tr key={line.id}>
                    <td>
                      {line.name} {line.brand}
                      <br />
                      <bdi>{line.code || "#" + line.id}</bdi>
                    </td>
                    <td>{line.n}</td>
                    <td>{money(line.unit)}</td>
                    <td>{money(line.unit * line.n)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p>
              <strong>الإجمالي {money(slip.total)}</strong>
            </p>
            <p>
              {slip.sold
                ? "إيصال داخلي لمراجعة عملية البيع"
                : "الأسعار والتوافر وقت العرض فقط. العرض لا يحجز بضاعة ولا يثبت الدفع."}
            </p>
          </section>,
          document.body,
        )}
    </>
  );
}
