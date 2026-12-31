import { money, label } from "../services/orderLabels";
import { saleError } from "../services/validation";
import {
  confirmedSale,
  CounterSlip,
  saleSnapshot,
} from "../components/CounterSlip";
import { Line } from "../components/OrderLine";
import { draftDB, dateLabel } from "./Admin";
import React, { useState, useEffect } from "react";

import {
  Camera,
  Plus,
  Trash2,
  ArrowLeftRight,
  Check,
  ShoppingCart,
} from "lucide-react";
const empty = () => ({ qty: "", name: "", cost: "", choices: [] });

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
  const [phoneNote, note] = useState("");
  const [origin, setOrigin] = useState(""),
    [failed, setFailed] = useState([]);
  const control = React.useRef(null),
    dk = "transaction32:" + info.draftId;
  useEffect(() => {
    if (rows.length || pages.length)
      draftDB(dk, { kind, rows, head, pages, failed }, info.draftKey).catch(
        () => E("مساحة المسودة مش كفاية"),
      );
  }, [rows, kind, head, pages, failed]);
  useEffect(() => {
    let active = true;
    (async () => {
      const v = await draftDB(dk, undefined, info.draftKey);
      if (!active) return;
      if (initial.received) {
        const draft = await api("draft/" + initial.received);
        note(draft.notes);
        const f = await fetch("/api/received/" + initial.received);
        if (!f.ok) throw Error("الصورة مش متاحة");
        const blob = await f.blob();
        read([new File([blob], "supplier.jpg", { type: "image/jpeg" })]);
        return;
      }
      if (v && !rows.length && confirm("تكمل مسودة " + v.kind + " المحفوظة؟")) {
        K(v.kind);
        R(v.rows);
        H(v.head);
        setPages(v.pages);
        P(v.pages[0] || "");
        setFailed(v.failed || []);
      }
    })().catch((e) => E(e.message));
    return () => {
      active = false;
      control.current?.abort();
    };
  }, []);
  async function analyze(images, indices, deep = false, fresh = false) {
    const next = fresh ? [] : [...rows],
      problems = [],
      meta = fresh ? {} : { ...head },
      bad = fresh ? [] : failed.filter((i) => !indices.includes(i));
    control.current = new AbortController();
    for (const i of indices) {
      if (control.current.signal.aborted) {
        bad.push(i);
        continue;
      }
      setProgress(
        "صفحة " +
          (i + 1) +
          " من " +
          images.length +
          " • " +
          (deep ? "مراجعة الرؤية" : "قراءة الأعمدة والمطابقة"),
      );
      try {
        const res = await fetch("/api/invoice", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ photo: images[i], deep }),
          signal: deep
            ? AbortSignal.any([
                control.current.signal,
                AbortSignal.timeout(36000),
              ])
            : control.current.signal,
        });
        const d = await res.json();
        if (!res.ok) throw Error(d.detail);
        if (d.incomplete)
          problems.push(
            "صفحة " + (i + 1) + " • قراءة غير مكتملة، قارن البنود بالصورة",
          );
        if (d.duplicate) meta.duplicate = true;
        if (d.number && meta.number && d.number !== meta.number)
          problems.push("رقم الفاتورة مختلف بين الصفحات");
        for (const k of [
          "number",
          "date",
          "discount",
          "supplier",
          "tax",
          "total",
        ])
          if (d[k] && !meta[k]) meta[k] = d[k];
        problems.push(...(d.issues || []));
        if (!d.lines.length) {
          if (!next.some((r) => r.page === i)) bad.push(i);
          continue;
        }
        if (next.some((r) => r.page === i)) {
          if (
            !confirm(
              "قراءة جديدة للصفحة " +
                (i + 1) +
                " هتستبدل بنودها وتعديلاتها. تستبدلها؟",
            )
          )
            continue;
          for (let j = next.length - 1; j >= 0; j--)
            if (next[j].page === i) next.splice(j, 1);
        }
        for (const row of d.lines) next.push({ ...row, page: i });
        R([...next]);
        H({ ...meta });
        setFailed((old) => old.filter((n) => n !== i));
      } catch (err) {
        if (!next.some((r) => r.page === i)) bad.push(i);
        if (err.name === "TimeoutError")
          problems.push("انتهت مهلة الرؤية، البنود السابقة محفوظة");
        problems.push(
          "صفحة " +
            (i + 1) +
            " • " +
            (err.name === "AbortError" ? "وقفت القراءة" : err.message),
        );
      }
    }
    setFailed(bad);
    E(problems.join(" • "));
    setProgress("");
  }

  const [receipt, setReceipt] = useState(null);
  async function verifyReceipt(group) {
    try {
      const proof = await api("receipt", { latest: true });
      if (proof.group !== group)
        throw new Error(
          "الإيصال اتلغى أو فيه بيع أحدث. اعرض آخر إيصال من جديد.",
        );
      const confirmed = confirmedSale(proof);
      setReceipt((current) => (current?.group === group ? confirmed : current));
      return true;
    } catch (err) {
      setReceipt((current) => (current?.group === group ? null : current));
      E(err.message);
      return false;
    }
  }
  function lookupReceipt() {
    setReceipt(null);
    run(async () => {
      const ticket = head.saleCheck;
      const proof = await api(
        "receipt",
        ticket ? { ticket } : { latest: true },
      );
      if (!proof.count) {
        if (ticket) H({ ...head, saleCheck: null });
        throw new Error(
          ticket
            ? "ملقيناش إيصال للعملية دي. راجع السجل والكميات قبل أي بيع جديد."
            : "مفيش إيصال بيع مسجل للحساب ده.",
        );
      }
      const confirmed = confirmedSale(proof);
      if (ticket) reset(kind);
      setReceipt(confirmed);
    });
  }
  const lastEvent = info.history?.[0]?.id;
  const observed = React.useRef(lastEvent);
  useEffect(() => {
    const changed = observed.current !== lastEvent;
    observed.current = lastEvent;
    if (!receipt) return;
    const check = () => verifyReceipt(receipt.group);
    if (changed) check();
    window.addEventListener("focus", check);
    return () => window.removeEventListener("focus", check);
  }, [receipt?.group, lastEvent]);
  const salePending = React.useRef(false);
  const reviewButton = React.useRef(null);
  const [findBill, find] = useState(""),
    [delta, deltaSet] = useState(0);
  const [percent, percentSet] = useState(0);
  const total = rows.reduce(
    (a, r) => a + Number(r.qty) * (invoice ? r.cost : r.item?.price || 0),
    0,
  );
  useEffect(() => {
    function add(ev) {
      if (
        kind === "بيع" &&
        ev.key === "F8" &&
        !ev.repeat &&
        !preview &&
        !busy
      ) {
        ev.preventDefault();
        reviewButton.current?.click();
        return;
      }
      if (ev.key === "F2" && !preview && !busy && !archive && !head.saleCheck) {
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
  }, [preview, busy, archive, kind, head.saleCheck]);
  function reset(k) {
    draftDB(dk, null);
    setReceipt(null);
    setFailed([]);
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
      const photos = [];
      for (let file of chosen) {
        setProgress("بجهز الصورة " + (photos.length + 1));
        if (
          !file.name.toLowerCase().endsWith(".pdf") &&
          (file.size > 3500000 || /hei[cf]/i.test(file.type + file.name))
        ) {
          try {
            const img = await createImageBitmap(file),
              ratio = Math.min(1, 2450 / Math.max(img.width, img.height)),
              c = document.createElement("canvas");
            c.width = img.width * ratio;
            c.height = img.height * ratio;
            c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
            img.close();
            file = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.94));
          } catch {}
        }
        const response = await fetch("/api/pages", {
          method: "POST",
          body: file,
        });
        const rendered = await response.json();
        if (!response.ok) throw Error(rendered.detail);
        photos.push(...rendered);
        if (photos.length > 12) throw Error("الحد ١٢ صفحة");
        setPages([...photos]);
        P(photos[0]);
        setFailed(photos.map((_, i) => i));
      }
      if (!photos.length) return;
      R([]);
      H({});
      await analyze(
        photos,
        photos.map((_, i) => i),
        false,
        true,
      );
    });
  }
  const selected =
    kind === "بيع" ? rows.filter((r) => r.item).map((r) => r.item.id) : [];
  const repeated = new Set(selected).size !== selected.length;
  const invalidSale =
    kind === "بيع" &&
    (Boolean(head.saleCheck) || repeated || rows.some((r) => saleError(r)));

  function showPreview(prepared) {
    if (kind === "بيع") {
      setReceipt(null);
      prepared.slip = saleSnapshot(rows, prepared);
    }
    V(prepared);
  }
  const unresolved = pages
    .map((_, i) => i)
    .filter(
      (i) =>
        !head.excluded?.[i] &&
        (failed.includes(i) || !rows.some((r) => r.page === i)),
    );
  function prepare() {
    if (invoice && unresolved.length) return E("راجع كل الصفحات قبل التأكيد");
    run(async () => {
      const lines = rows.map((r) => ({
        id: r.item?.id,
        rev: r.item?.rev,
        qty: r.qty === "" ? null : Number(r.qty),
        price: Number(r.price),
        cost: Number(r.cost),
        reviewed: r.reviewed,
        page: r.page,
        supplierText: r.code || r.name,
        op: r.op,
      }));
      showPreview(
        await api("prepare", {
          kind,
          lines,
          sale: head.sale,
          reason: head.reason,
          tax: head.tax,
          supplier: head.supplier,
          number: head.number,
          date: head.date,
          discount: head.discount,
          digest: head.digest,
          pages,
          pageReviews: pages.map((_, i) =>
            head.excluded?.[i]
              ? { state: "empty", reason: head.excluded[i] }
              : {
                  state: "reviewed",
                  count: rows.filter((r) => r.page === i).length,
                },
          ),
          declared: head.total,
          adjustment: head.adjustment,
        }),
      );
    });
  }
  function commit() {
    if (kind === "بيع") {
      if (salePending.current) return;
      salePending.current = true;
    }
    run(async () => {
      const payload = { ticket: preview.ticket };
      if (kind === "بيع") {
        // Keep an encrypted recovery marker before submitting. Recovery only reads.
        const pending = { ...head, saleCheck: payload.ticket };
        await draftDB(
          dk,
          { kind, rows, head: pending, pages, failed },
          info.draftKey,
        ).catch(() => {
          throw new Error("تعذّر حفظ مسودة التأكيد. البيع ما اتبعتش.");
        });
        let result;
        try {
          try {
            result = await api("commit", payload);
          } catch (err) {
            result = await api("receipt", payload);
            if (!result.count) throw err;
          }
          const sale = confirmedSale(result);
          reset(kind);
          setReceipt(sale);
        } catch (err) {
          V(null);
          H(pending);
          throw new Error("راجع حالة البيع قبل ما تعيده. " + err.message);
        }
        await refresh();
        notify("اتسجلت العملية • " + result.count + " بند");
        return;
      }
      let result;
      try {
        result = await api("commit", payload);
      } catch (err) {
        result = await api("receipt", payload);
        if (!result.count) throw err;
      }
      reset(kind);
      await refresh();
      notify("اتسجلت العملية • " + result.count + " بند");
    }).finally(() => {
      salePending.current = false;
    });
  }
  return (
    <div className="stack">
      <div className="switch31">
        <select
          aria-label="فلتر بلد المنشأ"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
        >
          <option value="">كل المناشئ</option>
          {info.origin.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        {(info.role === "seller"
          ? ["بيع"]
          : ["توريد", "بيع", "مرتجع", "جرد", "أسعار"]
        ).map((k) => (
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
                  {a.supplier} • {a.number} • {dateLabel(a.time)} •{" "}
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
              ["discount", "الخصم للمراجعة"],
              ["tax", "الضريبة للمراجعة"],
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
          {progress || "جاري التنفيذ"}{" "}
          {control.current && (
            <button onClick={() => control.current.abort()}>
              إيقاف القراءة
            </button>
          )}
        </b>
      )}
      {kind === "مرتجع" && (
        <div className="panel flex wrap">
          <input
            type="number"
            placeholder="رقم حركة البيع من السجل"
            value={head.sale || ""}
            onChange={(e) => H({ ...head, sale: e.target.value })}
          />
          <input
            placeholder="أو سبب استثنائي واضح"
            value={head.reason || ""}
            onChange={(e) => H({ ...head, reason: e.target.value })}
          />
        </div>
      )}
      {invoice && !preview && (
        <div className="flex wrap">
          <b>
            {rows.length
              ? "تمت مراجعة " +
                rows.filter((x) => x.reviewed).length +
                " من " +
                rows.length +
                " • المتبقي " +
                rows.filter((x) => !x.reviewed).length
              : "صوّر الفاتورة أو ضيف البنود يدوي"}
          </b>
          {unresolved.map((i) => (
            <button
              key={i}
              disabled={busy}
              onClick={() => {
                P(pages[i]);
                if (rows.some((r) => r.page === i)) return;
                const reason = prompt(
                  "استبعاد صفحة " +
                    (i + 1) +
                    " بدون بنود بعد مراجعتها • اكتب السبب",
                );
                if (reason?.trim().length >= 8) {
                  H({ ...head, excluded: { ...head.excluded, [i]: reason } });
                  setFailed(failed.filter((n) => n !== i));
                }
              }}
            >
              صفحة {i + 1} غير محسومة • راجعها
            </button>
          ))}
          {failed.length > 0 && (
            <button
              disabled={busy}
              onClick={() => run(() => analyze(pages, failed))}
            >
              إعادة الصفحات المتوقفة ({failed.length})
            </button>
          )}
          {pages.length > 0 && (
            <button
              disabled={busy}
              onClick={() =>
                confirm("استبدال قراءة الصفحة الحالية بمراجعة أبطأ؟") &&
                run(() => analyze(pages, [pages.indexOf(photo)], true))
              }
            >
              مراجعة الصفحة بالرؤية
            </button>
          )}
        </div>
      )}
      {invoice && phoneNote && (
        <p style={{ whiteSpace: "pre-wrap" }}>مسودة الموبايل • {phoneNote}</p>
      )}
      {kind === "بيع" && !preview && (
        <>
          {!receipt && (
            <div className="flex wrap">
              <button disabled={busy} onClick={lookupReceipt}>
                {head.saleCheck ? "راجع حالة البيع" : "عرض آخر إيصال بيع"}
              </button>
              {head.saleCheck && (
                <b className="warn">
                  التأكيد غير محسوم. المراجعة بتفحص السجل من غير إعادة البيع.
                </b>
              )}
            </div>
          )}
          {receipt && (
            <div className="panel flex wrap">
              <strong>إيصال بيع • {money(receipt.total)}</strong>
              <small>
                {dateLabel(receipt.time)} • <bdi>{receipt.group}</bdi>
              </small>
              <CounterSlip
                shop={info.shop}
                slip={receipt}
                verify={verifyReceipt}
                disabled={busy}
              />
              <button className="plain" onClick={() => setReceipt(null)}>
                إغلاق الإيصال
              </button>
            </div>
          )}
          <small>
            F2 لبند جديد • F8 لمراجعة البيع وطباعة عرض سعر قبل التأكيد
          </small>
          {repeated && (
            <b className="warn" role="alert">
              الصنف مكرر. اجمع الكمية في بند واحد قبل المراجعة.
            </b>
          )}
        </>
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
        <div
          className="stack"
          inert={kind === "بيع" && (busy || Boolean(head.saleCheck))}
        >
          {preview ? (
            <div className="panel stack">
              <h2>
                {info.shop.name} • تأكيد {kind} {head.number} {head.supplier}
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
                  {kind === "بيع" && (
                    <b>
                      {" "}
                      × {money(preview.lines[i].unit)} ={" "}
                      {money(preview.lines[i].n * preview.lines[i].unit)}
                    </b>
                  )}
                </p>
              ))}
              {["توريد", "بيع", "مرتجع"].includes(kind) && (
                <>
                  {preview.future && (
                    <strong>تنبيه • تاريخ المستند في المستقبل</strong>
                  )}
                  {preview.pageReviews?.map((x, i) => (
                    <p key={i}>
                      صفحة {i + 1} • {x.reason || x.count + " بند تمت مراجعتهم"}
                    </p>
                  ))}
                  <b>الإجمالي {money(preview.total)}</b>
                </>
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
              {kind === "بيع" && (
                <div className="flex wrap">
                  <CounterSlip
                    shop={info.shop}
                    slip={preview.slip}
                    disabled={busy}
                  />
                  <small>
                    الطباعة مش هتخصم من الرصيد. البيع بيتسجل بعد التأكيد فقط.
                  </small>
                </div>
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
                  origin={origin}
                  key={i + "-" + rows.length}
                  pos={i}
                  r={r}
                  kind={kind}
                  api={api}
                  remove={() => {
                    if (rows.length === 1) draftDB(dk, null);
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
                <button
                  disabled={busy}
                  onClick={() =>
                    R([...rows, { ...empty(), page: pages.indexOf(photo) }])
                  }
                >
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
                    invalidSale ||
                    head.duplicate ||
                    (invoice &&
                      (unresolved.length > 0 || rows.some((r) => !r.reviewed)))
                  }
                  className="green"
                  ref={reviewButton}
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
