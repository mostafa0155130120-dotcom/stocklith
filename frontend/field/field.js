"use strict";
const $ = (id) => document.getElementById(id),
  enc = new TextEncoder(),
  dec = new TextDecoder(),
  subtle = crypto.subtle;
let scope;
let db,
  secret,
  book,
  selected,
  busy = false;
const notice = (t) => ($("notice").textContent = t);
const run = async (fn) => {
  if (busy) return;
  busy = true;
  $("desk").inert = true;
  $("unlock").disabled = true;
  try {
    await fn();
  } catch (e) {
    notice(e.message || "راجع الاتصال والمساحة");
  } finally {
    busy = false;
    $("desk").inert = false;
    $("unlock").disabled = false;
  }
};
const sw =
  "serviceWorker" in navigator
    ? navigator.serviceWorker
        .register("/field-sw.js")
        .then(() => navigator.serviceWorker.ready)
        .catch(() => null)
    : Promise.resolve(null);
function local(value, slot = "v3", legacy = false) {
  if (!legacy) slot = scope + ":" + slot;
  return new Promise((ok, no) => {
    let tx = db.transaction("safe", value ? "readwrite" : "readonly"),
      store = tx.objectStore("safe"),
      req = value ? store.put(value, slot) : store.get(slot);
    tx.oncomplete = () => ok(req.result);
    tx.onabort = () => no(Error("التخزين فشل، راجع المساحة"));
  });
}
async function key(salt) {
  let seed = await subtle.importKey(
    "raw",
    enc.encode(secret),
    "PBKDF2",
    false,
    ["deriveKey"],
  );
  return subtle.deriveKey(
    { name: "PBKDF2", salt, iterations: 600000, hash: "SHA-256" },
    seed,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
}
async function pack(data) {
  let head = crypto.getRandomValues(new Uint8Array(28)),
    cipher = await subtle.encrypt(
      { name: "AES-GCM", iv: head.slice(16) },
      await key(head.slice(0, 16)),
      enc.encode(JSON.stringify(data)),
    );
  return new Blob([head, cipher]);
}
async function read(file) {
  try {
    let buf = new Uint8Array(await file.arrayBuffer());
    return JSON.parse(
      dec.decode(
        await subtle.decrypt(
          { name: "AES-GCM", iv: buf.slice(16, 28) },
          await key(buf.slice(0, 16)),
          buf.slice(28),
        ),
      ),
    );
  } catch {
    throw Error("العبارة غلط أو الملف تالف");
  }
}
async function commit(data) {
  if (
    book.stamp &&
    // Only event changes belong in the lightweight journal. All other state
    // (including receipts, permissions and transfers) must survive a restart.
    Object.keys({ ...book, ...data }).every(
      (k) => k === "events" || data[k] === book[k],
    )
  ) {
    await local(
      await pack({ stamp: book.stamp, events: data.events }),
      "pending",
    );
  } else {
    data.stamp = crypto.randomUUID();
    await local(await pack(data));
  }
  book = data;
  render();
}
function button(parent, text, action) {
  let b = document.createElement("button");
  b.type = "button";
  b.textContent = text;
  b.onclick = action;
  $(parent).append(b);
}
// One confirmed basket is one journal event. Drafts never change projected stock.
const amountOf = (lines) =>
  lines.reduce((sum, l) => sum + l.n * Math.round(l.unit * 100), 0) / 100;
const affectedLines = (event) => event.lines || [event];
function describe(lines) {
  return (
    lines
      .map((l) => [book.items[l.id]?.name, l.n, "×", l.unit, "ج"].join(" "))
      .join("\n") +
    "\nالإجمالي " +
    amountOf(lines) +
    " ج"
  );
}
async function queueOrder(op, lines, fields = {}) {
  if (
    !lines.length ||
    lines.some((l) => !Number.isInteger(l.n) || l.n < 1 || !(l.unit > 0))
  )
    throw Error("راجع الكمية والسعر لكل بند");
  if (!confirm(op + " • هيتسجل عند المزامنة\n" + describe(lines))) return;
  const order = {
    uuid: crypto.randomUUID(),
    op,
    lines,
    occurredAt: new Date().toISOString(),
    amount: amountOf(lines),
    confirmed: true,
    ...fields,
  };
  await commit({ ...book, basket: null, events: [...book.events, order] });
  notice("اتحفظ على الجهاز • " + order.uuid.slice(0, 8));
}
async function addLine(op, x, n) {
  const cart = book.basket || { op, lines: [] };
  if (cart.op !== op) throw Error("خلص المسودة المفتوحة الأول");
  const unit = op === "بيع" ? x.price : Number($("unit").value);
  if (!(unit > 0)) throw Error("سجل سعر الوحدة قبل الإضافة");
  const existing = cart.lines.find((l) => l.id === x.id);
  if (existing && (existing.unit !== unit || existing.rev !== x.rev))
    throw Error("السعر أو الرصيد اتغير، راجع البند القديم");
  const count = (existing?.n || 0) + n;
  if (
    !Number.isInteger(count) ||
    count < 1 ||
    x.qty == null ||
    (op === "بيع" && count > x.qty)
  )
    throw Error("راجع الكمية والرصيد");
  const lines = [
    ...cart.lines.filter((l) => l.id !== x.id),
    { id: x.id, rev: x.rev, n: count, unit, oldQty: x.qty },
  ];
  await commit({ ...book, basket: { op, lines } });
  $("form").hidden = true;
  $("basket").scrollIntoView();
}
function renderBasket() {
  const cart = book.basket;
  $("basket").replaceChildren();
  if (cart) {
    $("basket").textContent =
      "مسودة " + cart.op + " • " + amountOf(cart.lines) + " ج";
    for (const row of cart.lines)
      button(
        "basket",
        book.items[row.id]?.name +
          " • " +
          row.n +
          " × " +
          row.unit +
          " ج • إزالة",
        () =>
          run(async () => {
            const lines = cart.lines.filter((x) => x.id !== row.id);
            await commit({
              ...book,
              basket: lines.length ? { ...cart, lines } : null,
            });
          }),
      );
    button("basket", "مراجعة وتأكيد " + cart.op, () =>
      run(async () => {
        const fields = {};
        if (cart.op === "توريد") {
          fields.supplier = prompt("اسم المورد")?.trim();
          fields.number = prompt("المرجع أو رقم المستند")?.trim();
          fields.date = prompt("تاريخ المستند يوم/شهر/سنة")?.trim();
          if (!fields.supplier || !fields.number || !fields.date)
            throw Error("بيانات التوريد ناقصة، المسودة محفوظة");
        }
        await queueOrder(cart.op, cart.lines, fields);
      }),
    );
  }
  if (!cart && book.role === "manager")
    button("basket", "استرجاع بيع برقم الحركة", () =>
      run(async () => {
        const input = prompt(
          "رقم حركة البيع من السجل • محتاج اتصال بالكمبيوتر",
        );
        if (input === null) return;
        const sale = Number(
          input.replace(/[٠-٩]/g, (n) => "٠١٢٣٤٥٦٧٨٩".indexOf(n)),
        );
        if (!Number.isSafeInteger(sale) || sale <= 0)
          throw Error("اكتب رقم حركة صحيح");
        const response = await fetch("/api/sync3", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ findSale: sale, scope, shop: book.shop }),
          signal: AbortSignal.timeout(10000),
        }).catch(() => null);
        if (!response)
          throw Error(
            "اتصل بالكمبيوتر لاسترجاع البيع. الإيصالات المحفوظة لسه متاحة.",
          );
        const data = await response.json();
        if (!response.ok) throw Error(data.detail || "تعذر استرجاع البيع");
        if (data.shop !== book.shop || data.scope !== scope)
          throw Error("البيع تابع لدفتر مختلف");
        const receipt = data.sale;
        await commit({ ...book, lookup: receipt });
        notice("البيع اتحفظ. افتح المتبقي للمرتجع وراجع الكمية.");
      }),
    );
  const orders =
    book.lookup && book.role === "manager"
      ? [
          book.lookup,
          ...(book.receipts || []).filter(
            (x) => x.receipt !== book.lookup.receipt,
          ),
        ]
      : book.receipts || [];
  for (const order of orders) {
    const text =
      order === book.lookup
        ? "المتبقي للمرتجع • حركة " +
          order.receipt +
          " • " +
          amountOf(order.lines) +
          " ج"
        : order.op + " • حركة " + order.receipt + " • " + order.amount + " ج";
    button("basket", text, () => run(() => returnSale(order)));
  }
}

async function returnSale(order) {
  if (order.op !== "بيع" || book.role !== "manager" || book.basket) {
    alert(describe(order.lines));
    return;
  }
  if (book.events.some((event) => event.sale === order.receipt))
    throw Error("في مرتجع معلّق للحركة دي، زامنه الأول");
  if (!confirm(describe(order.lines) + "\nتسجيل مرتجع من البيع ده؟")) return;
  const lines = [];
  for (const line of order.lines) {
    const item = book.items[line.id];
    if (!item || item.archived)
      throw Error("راجع حالة الصنف وزامن الدفتر الأول");
    const x = expected(item);
    const value = prompt(
      "عدد المرتجع من " + x.name + " (صفر لتخطي البند)",
      "0",
    );
    if (value === null) return;
    const n = Number(value.replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d)));
    if (!Number.isInteger(n) || n < 0 || n > line.n || x.blocked)
      throw Error("راجع المرتجع والرصيد");
    if (n) lines.push({ ...line, n, rev: x.rev, oldQty: x.qty });
  }
  await queueOrder("مرتجع", lines, { sale: order.receipt });
}
async function reviewConflict(event) {
  const rows = [],
    messages = [];
  for (const line of event.lines) {
    const item = book.items[line.id];
    if (
      !item ||
      item.archived ||
      book.events.find((x) =>
        affectedLines(x).some((l) => l.id === line.id),
      ) !== event
    )
      throw Error("راجع الطلب الأقدم أو حالة الصنف الأول");
    const unit = event.op === "بيع" ? item.price : line.unit;
    messages.push(
      item.name +
        " • الرصيد " +
        line.oldQty +
        " ← " +
        item.qty +
        " • سعر الوحدة " +
        line.unit +
        " ← " +
        unit,
    );
    if (!unit || (event.op === "بيع" && item.qty < line.n))
      throw Error(messages.join("\n") + " • راجع البيانات");
    rows.push({ ...line, unit, rev: item.rev, oldQty: item.qty });
  }
  if (
    !confirm(
      messages.join("\n") + "\nاعتماد المراجعة الجديدة؟\n" + describe(rows),
    )
  )
    return;
  const next = {
    ...event,
    uuid: crypto.randomUUID(),
    lines: rows,
    amount: amountOf(rows),
    error: null,
  };
  await commit({
    ...book,
    events: book.events.map((e) => (e === event ? next : e)),
  });
  await sync();
}
function render() {
  renderBasket();
  $("status3").textContent =
    Object.keys(book.items).length +
    " صنف · " +
    book.events.length +
    " حركة معلقة · " +
    book.photos.length +
    " صورة";
  $("last").textContent = "آخر مزامنة " + (book.last || "لسه ما حصلتش");
  $("queue").textContent = "الحركات المعلقة";
  for (const e of book.events.filter((x) => x.error)) {
    if (e.lines) {
      button("queue", "راجع تعارض " + e.op + " • " + e.error, () =>
        run(() => reviewConflict(e)),
      );
      continue;
    }
    const now = book.items[e.id];
    if (!now || now.archived || book.events.find((x) => x.id === e.id) !== e)
      continue;
    button("queue", "راجع " + now.name + " وأعد الإرسال", () =>
      run(async () => {
        const msg = [
          "القديم",
          e.oldQty ?? "؟",
          "بسعر",
          e.oldPrice ?? "؟",
          "الحالي",
          now.qty ?? "؟",
          "بسعر",
          now.price ?? "؟",
          "الطلب",
          e.op,
          e.n ?? e.price,
        ].join(" ");
        if (confirm(msg + " • تعتمد الطلب على الرصيد الحالي؟")) {
          await commit({
            ...book,
            events: book.events.map((x) =>
              x.uuid === e.uuid
                ? {
                    ...x,
                    uuid: crypto.randomUUID(),
                    rev: now.rev,
                    oldQty: now.qty,
                    oldPrice: now.price,
                    error: null,
                  }
                : x,
            ),
          });
          await sync();
        }
      }),
    );
  }
  $("photos").hidden = book.role !== "manager";
  $("pics").replaceChildren();
  for (const e of book.events)
    button(
      "queue",
      e.lines
        ? e.op +
            " • " +
            e.lines.length +
            " بند • " +
            e.amount +
            " ج • " +
            e.uuid.slice(0, 8) +
            " • إزالة"
        : e.op +
            " " +
            (e.n ?? e.price) +
            " · " +
            (book.items[e.id]?.name || e.id) +
            (e.unit ? " شراء " + e.unit : "") +
            (e.error
              ? " • " +
                e.error +
                " • الحالي " +
                book.items[e.id]?.qty +
                " بسعر " +
                book.items[e.id]?.price
              : "") +
            " ×",
      () =>
        run(async () => {
          if (
            confirm(
              "إزالة الطلب المحلي؟ لو اتنفذ على الكمبيوتر الإزالة مش هتعكسه.",
            )
          )
            await commit({
              ...book,
              events: book.events.filter((x) => x.uuid !== e.uuid),
            });
        }),
    );
  book.photos.forEach((p, i) => {
    const a = document.createElement("a");
    a.href = p.data;
    a.download = p.uuid + ".jpg";
    a.textContent = "حفظ صورة " + (i + 1) + " • ";
    $("pics").append(a);
    const draft = document.createElement("textarea");
    draft.style.cssText = "width:95%;min-height:110px";
    draft.placeholder = "مسودة الفاتورة • راجع الأرقام قبل الاعتماد";
    draft.value = p.draft || "";
    $("pics").append(draft);
    const extracted = document.createElement("div");
    function inspectRows() {
      const lines = draft.value
        .replace(/[٠-٩]/g, (n) => "٠١٢٣٤٥٦٧٨٩".indexOf(n))
        .replace(/٫/g, ".")
        .replace(/٬|,(?=\d{3}\b)/g, "")
        .split(/\n/);
      extracted.replaceChildren();
      for (const line of lines) {
        const parts = line
          .trim()
          .match(/^(.+?)\s+(\d+)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)$/);
        if (!parts) continue;
        const row = document.createElement("p");
        row.textContent =
          parts[1] +
          " • عدد محتمل " +
          parts[2] +
          " × " +
          parts[3] +
          " = " +
          parts[4] +
          (Math.abs(parts[2] * parts[3] - parts[4]) < 0.005
            ? " • طابق الأعمدة"
            : " • الإجمالي مختلف");
        extracted.append(row);
      }
      if (!extracted.childElementCount)
        extracted.textContent =
          "لم أتحقق من البنود • راجع الصورة واكتب كل بند في سطر";
    }
    draft.oninput = inspectRows;
    inspectRows();
    $("pics").append(extracted);
    button("pics", "اقرأ على الجهاز", () =>
      run(async () => {
        notice("بقرأ من الجهاز • الصورة محفوظة");
        const worker = await Tesseract.createWorker(["eng", "ara"], 1, {
          workerPath: location.origin + "/reader/worker.min.js",
          workerBlobURL: false,
          corePath: location.origin + "/reader/core.js",
          langPath: location.origin + "/reader",
          cacheMethod: "none",
          logger: (m) => {
            if (m.status === "recognizing text")
              notice("قراءة " + Math.round(m.progress * 100) + "٪");
          },
        });
        try {
          await worker.setParameters({ tessedit_pageseg_mode: "6" });
          const { data } = await worker.recognize(p.data);
          if (!data.text.trim())
            throw Error("الصورة محفوظة. راجع الإضاءة أو اكتب البنود");
          const numeric = await printedDraft(
            p.data,
            data.text,
            book.items,
          ).catch(() => "");
          const value = [
            data.text.trim(),
            numeric &&
              "مقترح أرقام مطبوعة • راجع ترتيب الأعمدة والكود\n" + numeric,
          ]
            .filter(Boolean)
            .join("\n");
          if (
            draft.value.trim() &&
            draft.value.trim() !== value &&
            !confirm("استبدال المسودة بالقراءة الجديدة؟ إلغاء يحتفظ بتعديلاتك")
          )
            return;
          await commit({
            ...book,
            photos: book.photos.map((x) =>
              x.uuid === p.uuid ? { ...x, draft: value, sent: false } : x,
            ),
          });
          notice("مسودة فقط • راجع العدد وسعر الوحدة والإجمالي");
        } finally {
          await worker.terminate();
        }
      }),
    );
    button("pics", "حفظ تعديل المسودة", () =>
      run(async () => {
        await commit({
          ...book,
          photos: book.photos.map((x) =>
            x.uuid === p.uuid ? { ...x, draft: draft.value, sent: false } : x,
          ),
        });
        notice("اتحفظت المسودة");
      }),
    );
    button("pics", "إزالة بعد المراجعة", () =>
      run(async () => {
        if (confirm("اتأكدت إنك حفظت الفاتورة؟"))
          await commit({
            ...book,
            photos: book.photos.filter((z) => z.uuid !== p.uuid),
          });
      }),
    );
  });
  $("form").hidden = true;
  search();
}
let cap = 12,
  idx = [],
  origins = [];
const normalize = (x) =>
  String(x || "")
    .toLowerCase()
    .replace(/[أإآ]/g, "ا")
    .replace(/ـ/g, "")
    .replace(/ى/g, "ي")
    .replace(/ة/g, "ه")
    .replace(/[\u064b-\u065f]/g, "")
    .replace(/تيوتا|تويتا/g, "تويوتا")
    .replace(/هاي اس|هياس/g, "هايس")
    .replace(/هاي لوكس|هايلكس/g, "هايلوكس")
    .replace(/ديماكس/g, "ديمكس")
    .replace(/[٠-٩]/g, (n) => "٠١٢٣٤٥٦٧٨٩".indexOf(n))
    .replace(/(^| )(?:لل|بال)(?=[ء-ي]{3})/g, "$1")
    .replace(/(^| )ميه(?= |$)/g, "$1مياه")
    .replace(/(^| )(?:بره|برا|خارجيه)(?= |$)/g, "$1خارجي")
    .replace(/(^| )(?:جوه|داخليه)(?= |$)/g, "$1داخلي")
    .replace(/(^| )مرايات(?= |$)/g, "$1مرايه")
    .replace(
      /(^| )ال(?=ريو |سيراتو |لوجان |شارك |بومه |افيو |كورولا |لانسر |لانوس |فيرنا |ديمكس |صني |هايلوكس |تويوتا |هوندا |نيسان )/g,
      "$1",
    )
    .replace(/طلمبه/g, "طرمبه")
    .replace(/كلاتش/g, "دبرياج")
    .replace(/ديسك/g, "دسك")
    .replace(/[^a-z0-9ء-ي]+/g, " ")
    .trim();
function expected(item) {
  let x = { ...item };
  for (const event of book.events) {
    const line = affectedLines(event).find((l) => l.id === x.id);
    if (!line) continue;
    const e = event.lines
      ? {
          ...line,
          error: event.error,
          op: event.op === "بيع" ? "خصم" : "زيادة",
        }
      : event;
    if (e.error || e.rev !== x.rev) {
      x.blocked = true;
      break;
    }
    if (e.op === "سعر") x.price = e.price;
    else if (e.op === "جرد") x.qty = e.n;
    else x.qty = x.qty == null ? null : x.qty + (e.op === "زيادة" ? e.n : -e.n);
    x.rev++;
  }
  return x;
}
function closeWord(a, b) {
  if (a.length < 5 || Math.abs(a.length - b.length) > 1 || /\d/.test(a))
    return false;
  let i = 0,
    j = 0,
    d = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      i++;
      j++;
    } else {
      d++;
      if (a.length >= b.length) i++;
      if (a.length <= b.length) j++;
      if (d > 1) return false;
    }
  }
  return d + a.length - i + b.length - j <= 1;
}
function search() {
  const q = normalize($("query").value),
    tokens = q.split(" ").filter((w) => w && !["موديل", "سنه"].includes(w));
  if (idx.source !== book.items) {
    idx = Object.values(book.items)
      .filter((x) => !x.archived)
      .map((x) => ({
        x,
        text: normalize(
          [
            [x.name, x.years, x.fits]
              .join(" ")
              .replace(
                /\b((?:19|20)\d\d)\s*[-–—/]\s*((?:19|20)\d\d)\b/g,
                (m, a, b) =>
                  b >= a && b - a < 50
                    ? Array.from(
                        { length: b - a + 1 },
                        (_, i) => Number(a) + i,
                      ).join(" ")
                    : m,
              ),
            normalize(x.code).replaceAll(" ", ""),
            x.code,
            x.vehicle,
            x.brand,
            x.origin,
            x.country,
            x.model,
            x.years,
            x.alias,
          ].join(" "),
        ),
      }));
    idx.source = book.items;
    const saved = $("country").value;
    origins = [...new Set(idx.map((r) => r.x.country).filter(Boolean))].sort();
    $("country").replaceChildren(
      new Option("كل المناشئ", ""),
      ...origins.map((x) => new Option(x, x)),
    );
    $("country").value = origins.includes(saved) ? saved : "";
  }
  const selectedOrigin = $("country").value;
  const found = [];
  for (const { x, text } of idx) {
    if (selectedOrigin && x.country !== selectedOrigin) continue;
    const words = text.split(" ");
    const isCode =
      q && normalize(x.code).replaceAll(" ", "") === q.replaceAll(" ", "");
    const exact = isCode || tokens.every((w) => words.includes(w));
    if (
      !exact &&
      !tokens.every(
        (w) =>
          words.includes(w) ||
          (!/\d/.test(w) &&
            !/^(يمين|شمال|خلفي|امامي|خارجي|داخلي)$/.test(w) &&
            words.some((v) => closeWord(w, v))),
      )
    )
      continue;
    found.push({
      x,
      rank:
        q && normalize(x.code).replaceAll(" ", "") === q.replaceAll(" ", "")
          ? 0
          : exact
            ? 1
            : 2,
    });
  }
  found.sort(
    (a, b) =>
      a.rank - b.rank ||
      Number(expected(b.x).qty > 0) - Number(expected(a.x).qty > 0),
  );
  $("list").replaceChildren();
  $("more").hidden = found.length <= cap;
  $("more").textContent = "عرض المزيد • " + found.length;
  for (const result of found.slice(0, cap)) {
    const x = expected(result.x);
    button(
      "list",
      [
        result.rank === 2 ? "اسم قريب •" : "",
        x.name,
        x.code,
        x.brand,
        "•",
        x.price ?? "؟",
        "ج • رصيد",
        x.qty ?? "؟",
      ].join(" "),
      () => {
        if (book.role === "viewer") return;
        if (result.rank === 2) {
          notice(
            "اسم قريب، التوافق مش مؤكد. ابحث بالكود أو الاسم الكامل قبل التسجيل",
          );
          return;
        }
        selected = x;
        $("form").hidden = false;
        $("title").textContent = x.name + " " + x.brand;
        $("op").replaceChildren(
          ...(book.role === "manager"
            ? ["خصم", "بيع", "توريد", "زيادة", "سعر", "جرد"]
            : ["خصم", "بيع"]
          ).map(
            (x) =>
              new Option(
                x === "خصم"
                  ? "خصم مخزون فقط"
                  : x === "زيادة"
                    ? "زيادة مخزون فقط"
                    : x,
                x,
              ),
          ),
        );
        $("op").onchange();
        $("num").focus();
      },
    );
  }
}
$("op").onchange = () => {
  const op = $("op").value;
  $("form").querySelector("button").textContent = ["بيع", "توريد"].includes(op)
    ? "أضف للمسودة"
    : "مراجعة وحفظ في الطابور";
  $("unit").hidden = !["توريد", "زيادة"].includes(op);
  $("unit").placeholder =
    op === "توريد" ? "تكلفة الوحدة" : "سعر الشراء اختياري";
  $("unit").value = "";
  $("num").value = "";
  $("num").step = $("op").value === "سعر" ? ".01" : "1";
};
$("query").oninput = $("country").onchange = () => {
  cap = 12;
  search();
};
$("more").onclick = () => {
  cap += 20;
  search();
};

$("form").onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    const op = $("op").value,
      v = +$("num").value,
      x = selected;
    if (x.blocked || expected(book.items[x.id]).rev !== x.rev)
      throw Error("راجع تعارض القطعة أو اختارها من جديد");
    if (["بيع", "توريد"].includes(op)) return addLine(op, x, v);
    if ((op !== "جرد" && !v) || (op === "خصم" && (x.qty == null || x.qty < v)))
      throw Error("راجع القيمة والرصيد");
    const row = {
      uuid: crypto.randomUUID(),
      occurredAt: new Date().toISOString(),
      op,
      oldQty: x.qty,
      oldPrice: x.price,
      id: x.id,
      rev: x.rev,
      [op === "سعر" ? "price" : "n"]: v,
    };
    if (op === "زيادة" && $("unit").value) row.unit = +$("unit").value;
    if (!confirm([op, v, x.name, x.code, x.brand, "عند المزامنة؟"].join(" ")))
      return;
    await commit({ ...book, events: [...book.events, row] });
    notice("اتحفظ على الجهاز");
  });
};
async function sync() {
  if (!navigator.onLine) throw Error("مفيش شبكة. الحركات محفوظة محليًا.");
  const r = await fetch("/api/sync3", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      shop: book.shop,
      scope,
      since: book.matchSchema === 2 ? book.cursor : 0,
      events: book.events.slice(0, 100),
      grant: book.transfer || null,
    }),
    signal: AbortSignal.timeout(20000),
  }).catch(() => {
    throw Error("الكمبيوتر مش متصل. راجع الشبكة والربط");
  });
  if ([401, 403].includes(r.status)) {
    localStorage.removeItem("field-active");
    location.reload();
    return;
  }
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => ({}))).detail ||
        "الربط محتاج مراجعة من الكمبيوتر",
    );
  const d = await r.json();
  if (
    book.shop &&
    d.shop !== book.shop &&
    (book.photos.length || book.events.length)
  )
    throw Error("هوية المحل مختلفة. صدّر الدفتر قبل المتابعة");
  let items = d.full ? {} : d.items.length ? { ...book.items } : book.items;
  for (const x of d.items) items[x.id] = { ...x, country: d.origins?.[x.id] };
  let photos = book.photos.map((x) => ({ ...x }));
  for (let p of photos.filter((x) => !x.sent && d.role === "manager")) {
    const send = await fetch("/api/field-photo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...p, shop: book.shop, scope }),
    }).catch(() => null);
    if (send?.ok) p.sent = true;
  }
  await commit({
    ...book,
    role: d.role,
    lookup:
      d.role === "manager" &&
      !book.events.some(
        (e) =>
          e.sale === book.lookup?.receipt && e.sale && d.ack.includes(e.uuid),
      )
        ? book.lookup
        : null,
    receipts: [
      ...book.events
        .filter((e) => e.lines && d.receipts?.[e.uuid])
        .map((e) => ({ ...e, receipt: d.receipts[e.uuid] })),
      ...(book.receipts || []),
    ].slice(0, 12),
    grant: d.grant,
    transfer: book.events.length > d.ack.length ? book.transfer : null,
    shop: d.shop,
    cursor: d.cursor,
    matchSchema: 2,
    items,
    last: new Date().toLocaleString("ar-EG"),
    photos,
    events: book.events
      .filter((x) => !d.ack.includes(x.uuid))
      .map((x) => ({
        ...x,
        error: d.errors.find((y) => y.uuid === x.uuid)?.error,
      })),
  });
  notice(
    d.errors.length
      ? "في تعارض، راجع الرصيد والسعر واختار إعادة المراجعة قبل الإرسال"
      : book.photos.some((p) => !p.sent)
        ? "في صور مستنية الإرسال"
        : "المزامنة تمت",
  );
}
$("unlock").onclick = () =>
  run(async () => {
    secret = $("pass").value;
    if (!subtle || !indexedDB) throw Error("الاتصال محتاج شهادة موثوقة");
    if (secret.length < 12) throw Error("استخدم ١٢ حرف على الأقل");
    db = await new Promise((ok, no) => {
      let f = indexedDB.open("malek3", 1);
      f.onupgradeneeded = () => f.result.createObjectStore("safe");
      f.onsuccess = () => ok(f.result);
      f.onerror = () => no(Error("التخزين مش متاح"));
    });
    const response = await fetch("/api/field-scope", {
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    }).catch(() => null);
    if (response && !response.ok) {
      localStorage.removeItem("field-active");
      throw Error("سجّل دخولك أو راجع ربط الجهاز الأول");
    }
    scope = response
      ? (await response.json()).scope
      : localStorage.getItem("field-active");
    if (!scope) throw Error("اربط الجهاز أول مرة قبل الشغل من غير شبكة");
    let prev = await local();
    if (!prev && response) {
      const legacy = await local(undefined, "v3", true);
      if (legacy) {
        const old = await read(legacy).catch(() => null);
        if (
          old?.grant?.mobile &&
          old.grant.device &&
          confirm("تراجع ارتباط الدفتر القديم بنفس الجهاز قبل نقله؟")
        ) {
          const check = await fetch("/api/sync3", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ shop: old.shop, scope }),
          });
          if (
            check.ok &&
            (await check.json()).grant.device === old.grant.device
          ) {
            prev = legacy;
            const journal = await local(undefined, "pending", true);
            if (journal) await local(journal, "pending");
            await local(prev);
          }
        }
      }
    }
    book = prev
      ? await read(prev)
      : { items: {}, events: [], photos: [], cursor: 0, role: "viewer" };
    if (prev) {
      const journal = await local(undefined, "pending");
      if (journal) {
        try {
          const v = await read(journal);
          if (v.stamp && v.stamp === book.stamp) book.events = v.events;
        } catch {
          notice("تعذرت قراءة الحركات المعلقة");
        }
      }
    }
    localStorage.setItem("field-active", scope);
    $("pass").value = "";
    $("gate").hidden = true;
    $("desk").hidden = false;
    render();
    navigator.storage?.persist?.().catch(() => {});
    await sync();
    if (!(await sw)) notice("التخزين دون اتصال غير متاح. راجع الشهادة.");
  });
$("lock").onclick = () => location.reload();
$("sync").onclick = () => run(sync);
$("file").onchange = () =>
  run(async () => {
    const f = $("file").files[0];
    if (!f) return;
    let imgfile = f;
    if (f.size > 1800000 || /hei[cf]/i.test(f.type + f.name)) {
      try {
        const img = await createImageBitmap(f),
          canvas = document.createElement("canvas"),
          scale = Math.min(1, 2400 / Math.max(img.width, img.height));
        canvas.width = img.width * scale;
        canvas.height = img.height * scale;
        canvas
          .getContext("2d")
          .drawImage(img, 0, 0, canvas.width, canvas.height);
        img.close();
        imgfile = await new Promise((ok) =>
          canvas.toBlob(ok, "image/jpeg", 0.94),
        );
      } catch {
        throw Error("اختار JPEG من كاميرا الموبايل");
      }
    }
    if (!imgfile || imgfile.size > 5500000)
      throw Error("الصورة كبيرة، قرّب من الورقة");
    let data = await new Promise((ok, no) => {
      let r = new FileReader();
      r.onload = () => ok(r.result);
      r.onerror = no;
      r.readAsDataURL(imgfile);
    });
    await commit({
      ...book,
      photos: [
        ...book.photos,
        { data, uuid: crypto.randomUUID(), draft: $("notes").value },
      ],
    });
    $("file").value = "";
    notice("الصورة محفوظة في انتظار المزامنة");
  });
$("save").onclick = () =>
  run(async () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await pack(book));
    a.download = "shop.malek";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  });
$("load").onchange = () =>
  run(async () => {
    let imp = await read($("load").files[0]);
    if (
      !imp.grant ||
      imp.shop !== book.shop ||
      book.basket ||
      book.events.length ||
      book.photos.length
    )
      throw Error("لازم نفس المحل ودفتر فاضي من الطلبات والصور");
    if (
      confirm(
        "استيراد الطلبات وإرسالها عند الاتصال؟\n" +
          imp.events
            .map((e) =>
              e.lines
                ? describe(e.lines)
                : [
                    e.op,
                    e.n ?? e.price,
                    book.items[e.id]?.name,
                    book.items[e.id]?.code,
                    e.unit || "",
                  ].join(" "),
            )
            .join("\n"),
      )
    )
      await commit({
        ...book,
        events: imp.events,
        photos: imp.photos,
        transfer: imp.transfer || imp.grant,
      });
  });
function retry() {
  if (book && !busy && !document.hidden && !book.events.some((e) => e.error))
    run(sync);
}
window.addEventListener("online", retry);
window.addEventListener("focus", retry);
setInterval(retry, 60000);
