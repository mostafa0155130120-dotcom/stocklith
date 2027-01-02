import React, { useState as state, useEffect as effect } from "react";
import { createRoot } from "react-dom/client";
import {
  Boxes,
  LayoutDashboard,
  Package,
  Upload,
  History,
  Sparkles,
  Settings,
  LogOut,
  Plus,
  Search,
  ChartNoAxesCombined,
  TriangleAlert,
  Wallet,
  Printer,
  RefreshCw,
  X,
  Truck,
  ScanBarcode,
} from "lucide-react";
const pages = [
  ["نظرة عامة", LayoutDashboard],
  ["المخزون", Package],
  ["استيراد البيانات", Upload],
  ["سجل الحركات", History],
  ["المساعد", Sparkles],
  ["الفريق والأجهزة", Settings],
];
const labels = {
  sale: "بيع",
  return: "مرتجع",
  purchase: "توريد",
  count: "جرد",
  price: "سعر البيع",
  add: "إضافة صنف",
  transfer: "تحويل",
  import: "استيراد",
  alias: "اسم بديل",
  category: "تعديل القسم",
  branch: "فتح فرع",
};
const money = (n) =>
  n == null
    ? "غير مسجل"
    : (n / 100).toLocaleString("en-US", { minimumFractionDigits: 2 }) + " ج.م";
const fmt = (d) =>
  new Date(d).toLocaleString("ar-EG", {
    timeZone: "Africa/Cairo",
    dateStyle: "medium",
    timeStyle: "short",
  });
const id = () => crypto.randomUUID();
let account,
  uploadLimit = 4000000;
async function api(path, body) {
  const raw = body instanceof File;
  if (raw && body.size > uploadLimit)
    throw Error("أقصى حجم للملف " + uploadLimit / 1000000 + " ميجابايت");
  const headers = account ? { "X-Stock-Account": account } : {};
  let r = await fetch(
    "/v1/" + path,
    body === undefined
      ? { headers }
      : {
          method: "POST",
          headers: raw
            ? headers
            : { ...headers, "Content-Type": "application/json" },
          body: raw ? body : JSON.stringify(body),
        },
  );
  let d = await r.json();
  if (!r.ok) {
    if (r.status === 401 && path !== "login") location.reload();
    throw Error(
      typeof d.detail === "string" ? d.detail : "راجع المدخلات المطلوبة",
    );
  }
  return d;
}
function Brand() {
  return (
    <div className="brand">
      <Boxes />
      Stocklith
    </div>
  );
}
function Field({ label, name, type = "text", ...props }) {
  return (
    <label>
      {label}
      <input name={name} type={type} autoComplete="off" {...props} />
    </label>
  );
}
function form(e) {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget));
}
const statusNames = {
  waiting: "بانتظار الكاشير",
  executing: "قيد التنفيذ",
  confirmed: "تم الاعتماد",
  rejected: "مرفوض",
  cancelled: "ملغي",
};
function Requests({ run, refresh, reload, busy }) {
  const [info, status] = state({}),
    [rows, update] = state([]),
    [failed, fail] = state(false),
    [skip, more] = state(0);
  effect(() => {
    let closed = false,
      timer;
    async function fetchRequests() {
      try {
        if (!document.hidden) {
          const [items, latest] = await Promise.all([
            api("requests?offset=" + skip),
            api("counter"),
          ]);
          if (!closed) {
            status(latest);
            update(items);
            fail(false);
          }
        }
      } catch {
        if (!closed) fail(true);
      }
      if (!closed) timer = setTimeout(fetchRequests, 15000);
    }
    fetchRequests();
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [refresh, skip]);
  return (
    <section className="panel" aria-label="طلبات الكاشير">
      <b>طلبات الكاشير</b>
      <p>
        {info.enabled === false
          ? "الربط متوقف"
          : info.seen
            ? "آخر اتصال بالكاشير · " + fmt(info.seen)
            : "لم يتأكد اتصال الكاشير"}{" "}
        · طلبات معلّقة {info.pending ?? "…"}{" "}
      </p>
      {info.last_posted && (
        <small>آخر حركة مؤكدة · {fmt(info.last_posted)}</small>
      )}
      <p>الرصيد من آخر مزامنة. الطلب المعلّق لا يحجز الكمية ولا يصدر إيصالًا.</p>
      {failed && (
        <p role="alert">تعذّر تحديث الطلبات. راجع حالة الطلب قبل تكراره.</p>
      )}
      <div aria-live="polite">
        {rows.map((x) => (
          <div key={x.command} className="row">
            <small>
              {labels[x.kind]} · {x.command.slice(0, 8)} · {fmt(x.created)}
            </small>
            <b>{statusNames[x.status]}</b>
            {x.reason && <span>{x.reason}</span>}
            {x.seq && (
              <span>
                إيصال #{x.seq} {x.total != null && money(Number(x.total))}
              </span>
            )}
            {x.status === "waiting" && (
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await api("requests/" + x.command + "/cancel", {});
                    reload((v) => v + 1);
                  })
                }
              >
                إلغاء الطلب
              </button>
            )}
          </div>
        ))}
      </div>
      {skip > 0 && <button onClick={() => more(skip - 50)}>الأحدث</button>}
      {rows.length === 50 && (
        <button onClick={() => more(skip + 50)}>الأقدم</button>
      )}
    </section>
  );
}
function Login({ run, busy, config }) {
  let [signup, toggle] = state(false),
    [employee, staff] = state(false);
  return (
    <div className="login">
      <Brand />
      <h1>{signup ? "افتح مساحة لمحلك" : "تسجيل الدخول"}</h1>
      {config.signup === "invite" && (
        <p>معمل تجريبي خاص. استخدم بيانات وهمية فقط.</p>
      )}
      <form
        className="forms"
        onSubmit={(e) => {
          let data = form(e);
          run(async () => {
            await api(signup ? "signup" : "login", data);
            location.reload();
          });
        }}
      >
        {!signup && (
          <button type="button" onClick={() => staff(!employee)}>
            {employee ? "دخول المالك أو حساب قديم" : "دخول موظف برقم المحل"}
          </button>
        )}
        {!signup && employee && (
          <Field name="shop_id" label="رقم المحل" required />
        )}
        {signup && <Field label="اسم المحل" name="shop" required />}
        {signup && config.signup === "invite" && (
          <Field
            name="invitation"
            type="password"
            label="دعوة التجربة"
            autoComplete="off"
            required
          />
        )}
        <Field
          name="login"
          label={
            signup && config.signup === "invite"
              ? "بريد المالك التجريبي"
              : "اسم المستخدم أو البريد"
          }
          type={signup && config.signup === "invite" ? "email" : "text"}
          minLength="3"
          required
        />
        <Field
          name="password"
          type="password"
          label="كلمة المرور"
          minLength="10"
          placeholder="١٠ أحرف على الأقل"
          required
        />
        <button className="primary" disabled={busy}>
          {signup ? "إنشاء الحساب" : "دخول"}
        </button>
        {["invite", "open"].includes(config.signup) && (
          <button type="button" onClick={() => toggle(!signup)}>
            {signup ? "عندي حساب" : "إنشاء حساب لمحل جديد"}
          </button>
        )}
      </form>
    </div>
  );
}
function App() {
  const [categories, correct] = state({}),
    [mapping, map] = state({});
  let [me, set] = state(null),
    [page, go] = state(0),
    [b, branch] = state(""),
    [busy, wait] = state(false),
    [error, err] = state(""),
    [data, show] = state(null),
    [q, query] = state(""),
    [offset, move] = state(0),
    [modal, open] = state(null),
    [job, preview] = state(null),
    [choices, choose] = state({}),
    [chat, say] = state([]),
    [thread, topic] = state(id),
    [pair, token] = state(null),
    [refresh, reload] = state(0);
  const [ocr, readText] = state("");
  const [config, configure] = state({});
  effect(() => {
    api("config")
      .then((c) => {
        uploadLimit = c.max_mb * 1000000;
        configure(c);
      })
      .catch(() => err("تعذر تحميل إعدادات التسجيل"));
  }, []);
  const manager = ["manager", "owner"].includes(me?.role),
    owner = me?.role === "owner";
  async function run(fn) {
    if (busy) return;
    wait(true);
    err("");
    try {
      await fn();
    } catch (e) {
      err(e.message);
    } finally {
      wait(false);
    }
  }
  effect(() => {
    fetch("/v1/me")
      .then(async (r) => {
        if (r.status === 401) return set(false);
        if (!r.ok) throw Error("تعذر الاتصال");
        let m = await r.json();
        account = m.id;
        set(m);
        branch(m.branches[0].id);
        if (!["manager", "owner"].includes(m.role)) go(1);
      })
      .catch((e) => err(e.message));
  }, []);
  effect(() => {
    const recheck = () => {
      if (account && !document.hidden) api("me").catch((e) => err(e.message));
    };
    document.addEventListener("visibilitychange", recheck);
    return () => document.removeEventListener("visibilitychange", recheck);
  }, []);
  effect(() => {
    if (!b) return;
    let stale = false;
    show(null);
    const timer = setTimeout(
      async () => {
        try {
          let url = [
            "summary?b=" + b,
            "products?b=" +
              b +
              "&q=" +
              encodeURIComponent(q) +
              "&offset=" +
              offset,
            "imports",
            "events?b=" + b,
            null,
            "team",
          ][page];
          if (url) {
            let d = await api(url);
            if (!stale) show(d);
          }
        } catch (e) {
          if (!stale) err(e.message);
        }
      },
      page === 1 ? 180 : 0,
    );
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [page, b, q, offset, refresh]);
  const notice = error && (
    <div className="error" role="alert">
      {error}
      <button onClick={() => err("")}>
        <X />
      </button>
    </div>
  );
  if (!me)
    return (
      <>
        {notice}
        {me === false ? (
          <Login {...{ run, busy, config }} />
        ) : (
          <p>جاري الاتصال…</p>
        )}
      </>
    );
  function nav(i) {
    go(i);
    show(null);
    query("");
    move(0);
    token(null);
    readText("");
    reload((v) => v + 1);
    err("");
  }
  function operation(x, kind = "sale", original = null) {
    open({ x, kind, original, id: id() });
  }
  function submit(e) {
    let f = form(e),
      { x, kind, original } = modal;
    let cmd = { kind, branch: b, id: modal.id, confirm: true };
    if (kind === "add") {
      cmd.item = { ...f, qty: f.qty === "" ? null : Number(f.qty) };
    } else {
      cmd.lines = [
        {
          product: x.id,
          version: x.rev,
          price_version: x.version,
          qty: Number(f.qty || 0),
          cost: f.cost || null,
        },
      ];
      if (original) cmd.original = original;
      if (f.destination) cmd.destination = f.destination;
      if (f.supplier) cmd.supplier = f.supplier;
      if (f.reference) cmd.reference = f.reference;
    }
    run(async () => {
      const receipt = await api("commands", cmd);
      if (receipt.status) {
        set((m) => ({ ...m, counter: true }));
        open(null);
      } else open({ receipt });
      reload((v) => v + 1);
    });
  }
  const table = (rows) => (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>اسم القطعة</th>
            <th>الكود</th>
            <th>القسم</th>
            <th>الرصيد</th>
            <th>سعر البيع</th>
            <th>العملية</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((x) => (
            <tr key={x.id}>
              <td>
                {x.name} {x.brand}
              </td>
              <td>{x.code || "—"}</td>
              <td>{x.category}</td>
              <td>{x.qty ?? "مجهول"}</td>
              <td>{money(x.price)}</td>
              <td>
                <div className="tools">
                  {me.role !== "viewer" && (
                    <button onClick={() => operation(x)}>بيع</button>
                  )}
                  {manager && (
                    <button onClick={() => operation(x, "purchase")}>
                      إدارة
                    </button>
                  )}
                  <button
                    aria-label="اسأل عن الصنف"
                    onClick={() => {
                      nav(4);
                      ask("بكام", x.id);
                    }}
                  >
                    <Sparkles />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p>مفيش أصناف مطابقة.</p>}
    </div>
  );
  function ask(text, selected) {
    run(async () => {
      let d = await api("ask", { text, branch: b, thread, selected });
      say((c) => [...c, { text, ...d }]);
    });
  }
  function resume(d) {
    choose(d.review.choices || {});
    correct(d.review.categories || {});
    preview(d);
  }
  function reviewPage(start, focus) {
    run(async () => {
      const d = await api(
        "imports/" + job.id + "?start=" + start + "&focus=" + focus,
      );
      if (d.review.revision !== job.review.revision)
        throw Error("المعاينة اتغيرت، افتحها من جديد");
      preview(d);
    });
  }
  function saveReview() {
    run(async () => {
      const review = await api("imports/" + job.id + "/review", {
        choices,
        categories,
        revision: job.review.revision || 0,
      });
      preview({ ...job, review });
      choose(review.choices);
      correct(review.categories);
      reload((v) => v + 1);
    });
  }
  function approval() {
    run(async () => {
      let include = [],
        skip = [];
      for (let [i, v] of Object.entries(choices))
        (v ? include : skip).push(Number(i));
      const receipt = await api("imports/" + job.id, {
        confirm: true,
        branch: b,
        revision: job.review.revision || 0,
        include,
        skip,
        categories,
      });
      preview(null);
      choose({});
      nav(1);
      open({ receipt });
    });
  }
  const p = modal?.receipt?.payload;
  return (
    <div className="shell">
      <aside>
        <Brand />
        <nav>
          {pages.map(
            ([name, Icon], i) =>
              (i !== 5 || owner) &&
              (i !== 2 || !me.counter) &&
              (![0, 2, 3].includes(i) || manager) && (
                <button
                  key={i}
                  className={i === page ? "active" : ""}
                  onClick={() => nav(i)}
                >
                  <Icon />
                  {name}
                </button>
              ),
          )}
        </nav>
      </aside>
      <main>
        <header>
          <div className="tools">
            <b>{me.name}</b>
            <select
              aria-label="الفرع"
              disabled={busy}
              value={b}
              onChange={(e) => {
                branch(e.target.value);
                nav(page);
                say([]);
                topic(id());
                preview(null);
              }}
            >
              {me.branches.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </div>
          <div className="tools">
            <small>{me.login}</small>
            <button aria-label="تحديث" onClick={() => reload((v) => v + 1)}>
              <RefreshCw />
            </button>
            <button
              onClick={() =>
                run(async () => {
                  await api("logout", {});
                  location.reload();
                })
              }
            >
              <LogOut />
              خروج
            </button>
          </div>
        </header>
        {notice}
        {config.signup === "invite" && (
          <small>بيئة تجربة فقط · ممنوع إدخال بيانات حقيقية</small>
        )}
        {me.counter && <Requests {...{ run, refresh, reload, busy }} />}
        <div className="row">
          <h1>{pages[page][0]}</h1>
          {manager && !me.counter && page < 2 && (
            <div className="tools">
              <button onClick={() => nav(2)}>
                <Upload />
                استيراد
              </button>
              <button
                className="primary"
                onClick={() => operation(null, "add")}
              >
                <Plus />
                صنف جديد
              </button>
            </div>
          )}
        </div>
        {busy && <small>جارٍ تنفيذ الطلب…</small>}
        {page === 0 && data?.days && (
          <>
            <div className="metrics">
              {[
                ["صافي المبيعات اليوم", money(data.sales), Wallet],
                [
                  "مجمل الربح اليوم",
                  data.missing ? "التكلفة ناقصة" : money(data.margin),
                  ChartNoAxesCombined,
                ],
                ["عدد الأصناف", data.count, Boxes],
                ["أصناف نافدة", data.empty, TriangleAlert],
              ].map(([s, v, Icon]) => (
                <section className="metric" key={s}>
                  <div className="row">
                    <small>{s}</small>
                    <Icon />
                  </div>
                  <strong>{v}</strong>
                </section>
              ))}
            </div>
            <div className="grid">
              <section className="panel">
                <h2>المبيعات آخر ٧ أيام</h2>
                <small>بالجنيه قبل المرتجعات · توقيت القاهرة</small>
                <div className="bar">
                  {data.days.map((d) => (
                    <div key={d.day}>
                      <small>{d.sales / 100}</small>
                      <i
                        data-level={d.sales}
                        className={
                          "h" +
                          Math.round(
                            (10 * d.sales) /
                              Math.max(1, ...data.days.map((z) => z.sales)),
                          )
                        }
                      />
                      <small>{d.day.slice(5)}</small>
                    </div>
                  ))}
                </div>
              </section>
              <section className="panel">
                <h2>مراجعة المخزون</h2>
                <p>رصيد غير معروف · {data.unknown}</p>
                <p>سعر غير مسجل · {data.unpriced}</p>
                <p>بلا بيع مسجل خلال ٩٠ يومًا · {data.inactive}</p>
                <hr />
                <button onClick={() => nav(1)}>افتح المخزون</button>
              </section>
            </div>
            <section className="panel">
              <h2>اقتراحات إعادة الطلب</h2>
              <small>
                احتياج ٧ أيام بناء على مبيعات آخر ٢٨ يوم، بعد خصم المتاح
              </small>
              {data.reorder.map((x) => (
                <p key={x.id}>
                  {x.name} · {x.need} قطعة
                </p>
              ))}
              {!data.reorder.length && <p>لا توجد توصيات حاليًا.</p>}
            </section>
            <section className="panel">
              <h2>الموردون</h2>
              {data.suppliers.map((x) => (
                <p key={x.name}>
                  {x.name} · {money(x.total)}
                </p>
              ))}
              {!data.suppliers.length && <p>لم تسجّل أي توريد حتى الآن.</p>}
            </section>
          </>
        )}
        {page === 1 && (
          <section className="panel">
            <div className="tools">
              <Search />
              {"BarcodeDetector" in window && (
                <label>
                  <ScanBarcode /> مسح باركود
                  <input
                    type="file"
                    capture="environment"
                    accept="image/*"
                    hidden
                    onChange={(e) => {
                      let f = e.target.files[0];
                      if (f)
                        run(async () => {
                          let img = await createImageBitmap(f);
                          try {
                            let results =
                              await new window.BarcodeDetector().detect(img);
                            if (!results.length)
                              throw Error("تعذر قراءة الكود");
                            query(results[0].rawValue);
                            move(0);
                          } finally {
                            img.close();
                          }
                        });
                    }}
                  />
                </label>
              )}
              <input
                className="grow"
                aria-label="بحث"
                placeholder="ابحث بالاسم أو الكود أو الماركة"
                value={q}
                onChange={(e) => {
                  query(e.target.value);
                  move(0);
                }}
              />
            </div>
            <hr />
            {Array.isArray(data) && (
              <>
                {table(data)}
                <div className="row">
                  <button disabled={!offset} onClick={() => move(offset - 60)}>
                    السابق
                  </button>
                  <small>{data[0]?.matches || 0} نتيجة</small>
                  <button
                    disabled={offset + 60 >= (data[0]?.matches || 0)}
                    onClick={() => move(offset + 60)}
                  >
                    التالي
                  </button>
                </div>
              </>
            )}
          </section>
        )}
        {page === 2 && (
          <section className="panel">
            {config.ocr ? (
              <details>
                <summary>قراءة صورة فاتورة للمراجعة</summary>
                <input
                  type="file"
                  accept="image/png,image/jpeg"
                  onChange={(e) => {
                    let f = e.target.files[0];
                    readText("");
                    if (f)
                      run(async () =>
                        readText(
                          (await api("ocr", f)).draft || "لم نستخرج نصًا",
                        ),
                      );
                  }}
                />
                {ocr && (
                  <label>
                    مسودة قابلة للتصحيح. راجع الأسماء والأرقام قبل تسجيل التوريد
                    يدويًا.
                    <textarea
                      dir="auto"
                      rows={8}
                      value={ocr}
                      onChange={(e) => readText(e.target.value)}
                    />
                  </label>
                )}
              </details>
            ) : (
              <small>قراءة الصور غير متاحة هنا. استخدم CSV أو Excel.</small>
            )}
            <hr />
            {!job && Array.isArray(data) && data.length > 0 && (
              <details>
                <summary>استئناف معاينة محفوظة</summary>
                {data.map((d) => (
                  <button
                    key={d.id}
                    onClick={() =>
                      run(async () => {
                        resume(await api("imports/" + d.id));
                      })
                    }
                  >
                    {fmt(d.created)} · {d.total} صف
                  </button>
                ))}
              </details>
            )}
            <h2>ارفع ملف الأصناف</h2>
            <details>
              <summary>تخصيص أسماء الأعمدة</summary>
              <p>
                اكتب عنوان العمود في ملفك لو مختلف عن الاسم المعتاد، وبعدها
                اختار الملف.
              </p>
              <div className="forms">
                {Object.entries({
                  name: "الصنف",
                  code: "الكود",
                  qty: "الكمية",
                  price: "سعر البيع",
                  cost: "التكلفة",
                  category: "القسم",
                  brand: "الماركة",
                  origin: "المنشأ",
                  vehicle: "السيارة",
                  model: "الموديل",
                  years: "السنة",
                }).map(([k, label]) => (
                  <Field
                    key={k}
                    label={label}
                    name={k}
                    value={mapping[k] || ""}
                    onChange={(e) => map({ ...mapping, [k]: e.target.value })}
                  />
                ))}
              </div>
            </details>
            <p>
              Excel أو CSV بحد أقصى ٨ ميجا. راجع الأقسام المقترحة والأرصدة قبل
              الاعتماد.
            </p>
            <input
              aria-label="ملف الأصناف"
              type="file"
              accept=".xlsx,.csv"
              disabled={busy}
              onChange={(e) => {
                let f = e.target.files[0];
                preview(null);
                choose({});
                correct({});
                e.target.value = "";
                if (f)
                  run(async () => {
                    const values = Object.entries(mapping)
                      .filter(([k, v]) => v.trim())
                      .map(([k, v]) => [v.trim(), k]);
                    const names = Object.fromEntries(values);
                    if (Object.keys(names).length !== values.length)
                      throw Error("عناوين مكررة");
                    resume(
                      await api(
                        "preview?mapping=" +
                          encodeURIComponent(JSON.stringify(names)),
                        f,
                      ),
                    );
                  });
              }}
            />
            {job && (
              <>
                <p>
                  الصفوف {job.total} · جاهز {job.counts.ready || 0} · تعارض{" "}
                  {job.counts.conflict || 0} · مكرر {job.counts.duplicate || 0}{" "}
                  · مسجل {job.counts.existing || 0} · غير صالح{" "}
                  {job.counts.invalid || 0}
                </p>
                <details>
                  <summary>الأعمدة المقروءة</summary>
                  {job.mappings.map((m) => (
                    <p key={m.sheet}>
                      {m.sheet} ·{" "}
                      {Object.entries(m.columns)
                        .map(([key, label]) => label + " ← " + key)
                        .join("، ")}
                    </p>
                  ))}
                </details>
                <p>
                  اقتراحات الموديل والتعارضات محتاجة اختيار يدوي. الاعتماد يشمل
                  كل الصفحات حتى لو بتعرض المراجعة بس.
                </p>
                <div className="tools">
                  <button
                    disabled={busy}
                    onClick={() => reviewPage(0, !job.focus)}
                  >
                    {job.focus
                      ? "كل الصفوف"
                      : "مراجعة التصنيفات والتعارضات (" + job.flagged + ")"}
                  </button>
                  <button disabled={busy} onClick={saveReview}>
                    حفظ المراجعة
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => {
                      preview(null);
                      reload((v) => v + 1);
                    }}
                  >
                    إغلاق المعاينة
                  </button>
                </div>
                <small role="status">
                  {job.review.revision &&
                  JSON.stringify(choices) ===
                    JSON.stringify(job.review.choices) &&
                  JSON.stringify(categories) ===
                    JSON.stringify(job.review.categories)
                    ? "المراجعة محفوظة"
                    : "احفظ اختياراتك قبل إغلاق المعاينة"}
                </small>
                <div className="scroll">
                  <table>
                    <tbody>
                      {job.rows.map((row) => {
                        let n = row.index,
                          x = row.item || row.raw;
                        return (
                          <tr key={n}>
                            <td>
                              <input
                                type="checkbox"
                                disabled={
                                  !["ready", "conflict"].includes(row.status)
                                }
                                aria-label={"اختيار " + row.source}
                                checked={
                                  choices[n] ??
                                  (row.status === "ready" &&
                                    row.suggested !== "local_model")
                                }
                                onChange={(e) =>
                                  choose({ ...choices, [n]: e.target.checked })
                                }
                              />
                            </td>
                            <td>
                              {row.source}
                              <details>
                                <summary>المصدر</summary>
                                {Object.entries(row.raw).map(([k, v]) => (
                                  <div key={k}>
                                    {k} · {v}
                                  </div>
                                ))}
                              </details>
                            </td>
                            <td>
                              {x.code} {x.name}
                            </td>
                            <td>
                              {["ready", "conflict"].includes(row.status) ? (
                                <input
                                  aria-label={"قسم " + row.source}
                                  maxLength={80}
                                  value={categories[n] ?? x.category}
                                  onChange={(e) =>
                                    correct({
                                      ...categories,
                                      [n]: e.target.value,
                                    })
                                  }
                                />
                              ) : (
                                x.category
                              )}
                              {row.suggested === "shop"
                                ? " (من اختيارات المحل)"
                                : row.suggested === "local_model"
                                  ? " (اقتراح الموديل)"
                                  : row.suggested
                                    ? " (اقتراح)"
                                    : ""}
                            </td>
                            <td>{x.qty ?? "رصيد مجهول"}</td>
                            <td>بيع {x.price || "غير مسجل"}</td>
                            <td>تكلفة {x.cost || "غير مسجلة"}</td>
                            <td>
                              {
                                {
                                  ready: "جاهز",
                                  existing: "مسجل",
                                  conflict: "تعارض",
                                  invalid: "غير صالح",
                                  duplicate: "مكرر",
                                }[row.status]
                              }
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="tools">
                  {[-100, 100].map((n) => (
                    <button
                      key={n}
                      disabled={
                        busy ||
                        job.offset + n < 0 ||
                        job.offset + n >= job.filtered
                      }
                      onClick={() => reviewPage(job.offset + n, job.focus)}
                    >
                      {n < 0 ? "السابق" : "التالي"}
                    </button>
                  ))}
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => {
                      if (confirm("اعتماد كل الصفوف المحددة في جميع الصفحات؟"))
                        approval();
                    }}
                  >
                    اعتماد المحدد
                  </button>
                </div>
              </>
            )}
          </section>
        )}
        {page === 3 && Array.isArray(data) && (
          <section className="panel">
            <h2>آخر ١٠٠ حركة</h2>
            {data.map((d) => (
              <div key={d.seq}>
                <div className="row">
                  <div>
                    <b>
                      {labels[d.kind]} · {d.seq}#
                    </b>
                    <p>{fmt(d.posted)}</p>
                  </div>
                  <span>{money(d.payload.total)}</span>
                  <button onClick={() => open({ receipt: d })}>
                    تفاصيل الإيصال
                  </button>
                </div>
                <hr />
              </div>
            ))}
          </section>
        )}
        {page === 4 && (
          <section className="panel">
            <div className="row">
              <h2>اسأل عن المخزون والأسعار</h2>
              <button
                onClick={() => {
                  say([]);
                  topic(id());
                }}
              >
                موضوع جديد
              </button>
            </div>
            {chat.map((m, i) => (
              <div key={i}>
                <p>{m.text}</p>
                <div className="message">{m.answer}</div>
              </div>
            ))}
            <form
              className="tools"
              onSubmit={(e) => {
                let f = form(e);
                ask(f.text);
                e.currentTarget.reset();
              }}
            >
              {window.SpeechRecognition &&
                "processLocally" in window.SpeechRecognition.prototype && (
                  <button
                    type="button"
                    onClick={() => {
                      let s = new window.SpeechRecognition();
                      s.lang = "ar-EG";
                      s.processLocally = true;
                      s.onresult = (e) => ask(e.results[0][0].transcript);
                      s.onerror = () => err("التعرف الصوتي المحلي غير متاح");
                      s.start();
                    }}
                  >
                    صوت
                  </button>
                )}
              <input
                name="text"
                className="grow"
                required
                placeholder="اكتب اسم القطعة أو الكود"
              />
              <button disabled={busy} className="primary">
                إرسال
              </button>
            </form>
          </section>
        )}
        {page === 5 && owner && (
          <>
            <section className="panel">
              <h2>المستخدمون والأجهزة المرتبطة</h2>
              <small>
                الأجهزة للتجربة في بيئة اختبار فقط. الربط مع بيانات المحل
                الفعلية غير مفعّل.
              </small>
              {data?.conflicts?.length > 0 && (
                <details>
                  <summary>
                    حركات لم تتأكد مزامنتها ({data.conflicts[0].total})
                  </summary>
                  <p>
                    آخر ٢٥ تعارض. راجع سجل الجهاز والإيصال قبل أي تصحيح. ما
                    تعيدش تسجيل الحركة برقم جديد.
                  </p>
                  {data.conflicts.map((c, i) => (
                    <p key={i}>
                      {data.devices.find((d) => d.id === c.device)?.name} ·{" "}
                      {labels[c.kind]} · {fmt(c.seen)}
                      <br />
                      {c.reason} · <small dir="ltr">{c.command}</small>
                    </p>
                  ))}
                </details>
              )}
              {[...(data?.users || []), ...(data?.devices || [])].map((x) => (
                <div className="row" key={x.id}>
                  <p>
                    {x.login || x.name} · {x.role || "جهاز"}
                    {x.expires && (
                      <>
                        <br />
                        <small>
                          {me.branches.find((v) => v.id === x.branch)?.name} ·
                          ينتهي {fmt(x.expires)}
                          <br />
                          {x.seen
                            ? "آخر تواصل " + fmt(x.seen)
                            : "بانتظار أول مزامنة"}
                          {x.cursor != null && (
                            <>
                              <br />
                              آخر موضع أبلغ عنه الجهاز {x.cursor} من{" "}
                              {data.sequence} في سجل المحل
                            </>
                          )}
                          {!!x.last_conflicts && (
                            <>
                              <br />
                              تعارضات آخر دفعة مرسلة للمراجعة {x.last_conflicts}
                            </>
                          )}
                        </small>
                      </>
                    )}
                  </p>
                  {x.active && x.role !== "owner" ? (
                    <button
                      onClick={() =>
                        run(async () => {
                          if (confirm("إلغاء الصلاحية؟")) {
                            await api("revoke/" + x.id, {});
                            reload((v) => v + 1);
                          }
                        })
                      }
                    >
                      إلغاء الصلاحية
                    </button>
                  ) : (
                    <small>{x.active ? "مالك" : "غير نشط"}</small>
                  )}
                </div>
              ))}
              {(me.counter || config.signup === "invite") && (
                <p>
                  رقم المحل لدخول الموظفين الجدد <bdi dir="ltr">{me.shop}</bdi>
                </p>
              )}
              <form
                className="tools"
                onSubmit={(e) => {
                  let f = form(e);
                  e.currentTarget.reset();
                  run(async () => {
                    await api("staff", f);
                    reload((v) => v + 1);
                  });
                }}
              >
                <input name="login" placeholder="اسم المستخدم" required />
                <input
                  type="password"
                  name="password"
                  minLength="10"
                  placeholder="كلمة مرور"
                  required
                />
                <select name="role">
                  <option value="seller">بائع</option>
                  <option value="viewer">مشاهد</option>
                  <option value="manager">مدير</option>
                </select>
                <button>إضافة موظف</button>
              </form>
            </section>
            <section className="panel">
              <h2>إدارة الربط</h2>
              <div className="tools">
                {!me.counter && me.branches.length === 1 && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        if (
                          !confirm(
                            "ربط كاشير معمل فارغ فقط. هيتوقف إصدار الإيصالات من الويب للمحل ده، حتى لو الجهاز اتوقف. متأكد؟",
                          )
                        )
                          return;
                        let paired = await api(
                          "devices?counter=true&name=Lab&b=" + b,
                          {},
                        );
                        token(paired);
                        set((m) => ({ ...m, counter: true }));
                        reload((v) => v + 1);
                      })
                    }
                  >
                    تخصيص كاشير التجربة
                  </button>
                )}
                {!me.counter && config.signup === "open" && (
                  <>
                    <button
                      onClick={() =>
                        run(async () => {
                          let name = prompt("اسم الفرع");
                          if (name) {
                            await api(
                              "branches?name=" + encodeURIComponent(name),
                              {},
                            );
                            location.reload();
                          }
                        })
                      }
                    >
                      فرع جديد
                    </button>
                    <button
                      onClick={() =>
                        run(async () => {
                          let name = prompt(
                            "اسم الجهاز الموثوق. صلاحية الربط ٣٠ يومًا",
                          );
                          if (name)
                            token(
                              await api(
                                "devices?b=" +
                                  b +
                                  "&name=" +
                                  encodeURIComponent(name),
                                {},
                              ),
                            );
                          reload((v) => v + 1);
                        })
                      }
                    >
                      ربط جهاز بصلاحية الإدارة
                    </button>
                  </>
                )}
                <a href="/v1/export" download="stocklith-export.json">
                  تصدير بيانات النشاط
                </a>
              </div>
              {pair && (
                <div className="warning">
                  بيانات ربط حساسة تظهر مرة واحدة. احفظها في ملف خاص بالجهاز.
                  <p dir="ltr">
                    <code>{JSON.stringify(pair)}</code>
                  </p>
                  <button onClick={() => token(null)}>إخفاء</button>
                </div>
              )}
            </section>
          </>
        )}
        {modal && (
          <div className="shade">
            <section className="panel modal">
              <div className="row">
                <h2>
                  {labels[modal.kind || modal.receipt.kind]} {modal.x?.name}
                </h2>
                <button aria-label="إغلاق" onClick={() => open(null)}>
                  <X />
                </button>
              </div>
              {p ? (
                <>
                  <p>
                    {me.name} · #{modal.receipt.seq} ·{" "}
                    {fmt(modal.receipt.posted)}
                  </p>
                  {p.category && (
                    <p>
                      القسم السابق {p.old_category} · القسم الجديد {p.category}
                    </p>
                  )}
                  {p.lines?.map((l) => (
                    <div key={l.product}>
                      <p>
                        {l.name} × {l.qty ?? "؟"} ·{" "}
                        {money(
                          modal.receipt.kind === "purchase" ? l.cost : l.price,
                        )}
                      </p>
                      {modal.receipt.kind === "sale" && manager && (
                        <button
                          onClick={() =>
                            run(async () => {
                              const x = await api(
                                "products/" + l.product + "?b=" + b,
                              );
                              operation(x, "return", modal.receipt.command);
                            })
                          }
                        >
                          مرتجع
                        </button>
                      )}
                    </div>
                  ))}
                  <h2>{p.count ? p.count + " صنف" : money(p.total)}</h2>
                  <button onClick={() => window.print()}>
                    <Printer />
                    طباعة
                  </button>
                </>
              ) : (
                <form className="forms" onSubmit={submit}>
                  {modal.kind === "add" ? (
                    <>
                      <Field label="اسم الصنف" name="name" required />
                      <Field label="الكود" name="code" />
                      <Field label="القسم" name="category" />
                      <Field label="الماركة" name="brand" />
                      <Field label="سعر البيع" name="price" />
                      <Field label="التكلفة" name="cost" />
                      <Field
                        label="الرصيد الافتتاحي"
                        name="qty"
                        type="number"
                        min="0"
                      />
                    </>
                  ) : (
                    <>
                      <p>
                        المتاح {modal.x.qty ?? "غير معروف"} ·{" "}
                        {money(modal.x.price)}
                      </p>
                      {manager && !modal.original && (
                        <select
                          value={modal.kind}
                          onChange={(e) => operation(modal.x, e.target.value)}
                        >
                          {[
                            "sale",
                            "purchase",
                            "count",
                            "price",
                            "transfer",
                            "alias",
                            "category",
                          ]
                            .filter(
                              (k) =>
                                !me.counter ||
                                !["transfer", "alias", "category"].includes(k),
                            )
                            .map((k) => (
                              <option key={k} value={k}>
                                {labels[k]}
                              </option>
                            ))}
                        </select>
                      )}
                      {!["alias", "price", "category"].includes(modal.kind) && (
                        <Field
                          name="qty"
                          label={
                            modal.kind === "count" ? "الرصيد الفعلي" : "الكمية"
                          }
                          type="number"
                          min={modal.kind === "count" ? 0 : 1}
                          required
                        />
                      )}
                      {["purchase", "price"].includes(modal.kind) && (
                        <Field
                          name="cost"
                          label={
                            modal.kind === "price"
                              ? "السعر الجديد"
                              : "تكلفة الوحدة"
                          }
                          required
                        />
                      )}
                      {modal.kind === "purchase" && (
                        <>
                          <Field name="supplier" label="المورد" required />
                          <Field
                            name="reference"
                            label="رقم الفاتورة"
                            required
                          />
                        </>
                      )}
                      {modal.kind === "category" && (
                        <Field
                          label="القسم الجديد"
                          name="reference"
                          maxLength={80}
                          defaultValue={modal.x.category}
                          required
                        />
                      )}
                      {modal.kind === "alias" && (
                        <Field label="الاسم البديل" name="reference" required />
                      )}
                      {modal.kind === "transfer" && (
                        <select required name="destination">
                          {me.branches
                            .filter((x) => x.id !== b)
                            .map((x) => (
                              <option key={x.id} value={x.id}>
                                {x.name}
                              </option>
                            ))}
                        </select>
                      )}
                    </>
                  )}
                  <button className="primary" disabled={busy}>
                    {me.counter ? "إرسال طلب" : "تأكيد"} {labels[modal.kind]}
                  </button>
                </form>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
