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

// A reviewed quote is never a receipt. Only server-confirmed ledger lines can be printed as a sale.
export function confirmedSale(proof) {
  if (
    proof.kind !== "بيع" ||
    !proof.group ||
    !proof.time ||
    !proof.count ||
    !Array.isArray(proof.lines) ||
    proof.lines.length !== proof.count ||
    !Number.isFinite(proof.total) ||
    proof.lines.some(
      (line) => !Number.isInteger(line.n) || line.n < 1 || !(line.unit > 0),
    )
  ) {
    throw new Error("بيانات الإيصال مش كاملة. راجع السجل قبل أي عملية جديدة.");
  }
  return { ...proof, sold: true };
}

function businessTime(value) {
  // Leave legacy wall clocks unchanged when their source timezone is unknown.
  if (typeof value === "string" && !/(Z|[+-]\d\d:\d\d)$/.test(value))
    return value.replace("T", " ");
  return (
    new Date(value).toLocaleString("ar-EG", {
      timeZone: "Africa/Cairo",
      dateStyle: "medium",
      timeStyle: "medium",
    }) + " • توقيت القاهرة"
  );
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
export function CounterSlip({ shop, slip, disabled, verify }) {
  const [printing, setPrinting] = useState(false);
  const [checking, setChecking] = useState(false);
  const printButton = React.useRef(null);
  const title = slip.sold ? "إيصال بيع" : "عرض سعر";
  async function print() {
    if (slip.sold) {
      setChecking(true);
      try {
        if (!(await verify(slip.group)) || !printButton.current?.isConnected)
          return;
      } finally {
        setChecking(false);
      }
    }
    flushSync(() => setPrinting(true));
    try {
      window.print();
    } finally {
      setPrinting(false);
    }
  }
  return (
    <>
      <button
        ref={printButton}
        type="button"
        disabled={disabled || checking}
        onClick={print}
      >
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
                <time
                  dateTime={
                    typeof slip.time === "string"
                      ? slip.time
                      : slip.time.toISOString()
                  }
                >
                  {businessTime(slip.time)}
                </time>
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
