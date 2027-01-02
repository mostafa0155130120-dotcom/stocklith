import { Supply } from "./components/Supply";
import { RecoveryKit } from "./components/RecoveryKit";
import { PartCard } from "./components/PartCard";
import { api, photo } from "./services/client";
import { Order } from "./features/Order";
import { dateLabel, Admin, Alternatives } from "./features/Admin";
import { Importer, Health, Audit, ChatCards } from "./features/Panels";
import { Receipt, ShoppingCart, SunMoon, Type } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Crown,
  Search,
  ChevronLeft,
  House,
  Boxes,
  MessageCircle,
  History,
  Settings,
  TriangleAlert,
  Star,
  Plus,
  Minus,
  Camera,
  Send,
  ArrowRight,
  Disc,
  Lightbulb,
  Filter,
  Car,
  Wind,
  Zap,
  Cog,
  Wrench,
  Layers,
  Archive,
  Undo2,
  Heart,
  SquarePen,
  X,
  Clock,
  ChevronDown,
  Check,
  Lock,
  Trash2,
  Copy,
} from "lucide-react";
const mobile = !["18651", "18643", "18644", "18645"].includes(location.port);
const tabs = [
  "الرئيسية",
  "قطع الغيار",
  "المَلِك",
  "النواقص",
  "سجل التعديلات",
  "الإعدادات",
  "الفواتير والبيع",
];
const icons = [
  House,
  Boxes,
  MessageCircle,
  TriangleAlert,
  History,
  Settings,
  Receipt,
];
const categories = {
  الدبرياج: Disc,
  الإضاءة: Lightbulb,
  الفرامل: Disc,
  الفلاتر: Filter,
  العفشة: Wrench,
  الفتيس: Cog,
  "الصاج والهيكل": Car,
  الكهرباء: Zap,
  التبريد: Wind,
};
const money = (p) =>
  p ? Number(p).toLocaleString("en-US") + " ج" : "بدون سعر";
const name = (x) =>
  [x.name || "بدون اسم", x.brand, x.code].filter(Boolean).join(" • ");
function App() {
  const [welcome, welcomeSet] = useState(!localStorage.malekIntro3);
  const [order, O] = useState({ kind: "بيع", rows: [] }),
    [related, Y] = useState([]),
    [table, tableMode] = useState(false);
  const [entitlement, license] = useState(null),
    [live, connected] = useState(false),
    [inbox, setInbox] = useState(""),
    [phoneRole, role] = useState("viewer"),
    [remember, trust] = useState(false);
  const [phoneCode, codeInput] = useState(""),
    [matching, matchCode] = useState(""),
    [pairError, pairProblem] = useState(""),
    [joining, joinBusy] = useState(false);
  const lastPhoto = useRef(0),
    pairSerial = useRef(0),
    lockSend = useRef(false);
  const [savedOrder, arrange] = useState([]);
  const [compact, group] = useState(false);
  function quick(kind = "توريد", rows = []) {
    O({ kind, rows });
    go(6);
  }
  function theme(key) {
    localStorage[key] = document.body.classList.toggle(key) ? "on" : "off";
  }
  const [link, setLink] = useState(""),
    [status, setStatus] = useState(null),
    [pairing, pairBusy] = useState(false);

  const approval = useRef(null);
  const [undoEvent, UE] = useState(null);
  const [tab, T] = useState(0),
    [info, I] = useState(null),
    [results, R] = useState({ items: [] }),
    [filters, F] = useState({}),
    [dialog, D] = useState(null),
    [notice, N] = useState(""),
    [line, L] = useState(""),
    [messages, M] = useState([]),
    [busy, B] = useState(false),
    [saving, S] = useState(false),
    [locked, K] = useState(false),
    [recent, U] = useState([]),
    [all, A] = useState(false);
  useEffect(() => {
    if (mobile || !info?.owner || locked) return;
    let active = true;
    async function check() {
      try {
        const data = await api("pair-status");
        if (!active) return;
        setStatus(data);
        if (!data.active) setLink("");
      } catch {}
    }
    check();
    const timer = setInterval(check, 2000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [link, info?.owner, locked]);
  const followChat = useRef(true),
    bottom = useRef(),
    timer = useRef(),
    context = useRef([]),
    selectedContext = useRef(null),
    seq = useRef(0);
  useEffect(() => {
    for (const key of ["darkMode", "largeMode"])
      document.body.classList.toggle(key, localStorage[key] === "on");
    const shortcuts = (e) => {
      if (e.key === "Escape") D(null);
      if (e.ctrlKey && e.key.toLowerCase() === "k") {
        e.preventDefault();
        go(1);
        setTimeout(() => document.querySelector(".search input")?.focus(), 100);
      }
    };
    window.addEventListener("keydown", shortcuts);
    return () => window.removeEventListener("keydown", shortcuts);
  }, []);
  useEffect(() => {
    if (!info || locked || live) return;
    const timer = setInterval(async () => {
      try {
        const [n, m] = await api("version");
        if (m !== (info.history[0]?.id || 0) || n !== info.embeddings)
          refresh();
      } catch {}
    }, 4500);
    return () => clearInterval(timer);
  }, [info, locked, live]);
  useEffect(() => {
    if (!info || locked) return;
    let ended = false,
      socket,
      timer;
    function connect() {
      socket = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/live",
      );
      socket.onopen = () => connected(true);
      socket.onmessage = async (e) => {
        const [n, v, count] = JSON.parse(e.data);
        if (v !== (info.history[0]?.id || 0) || n !== info.embeddings) {
          if (info.role === "manager") refresh();
          else if (socket.received) refresh();
        }
        socket.received = true;
        if (!mobile && count > lastPhoto.current) {
          lastPhoto.current = count;
          try {
            const box = await api("inbox");
            setInbox(box.photo || "");
          } catch {}
        }
      };
      socket.onclose = (event) => {
        if (!ended && mobile && event.code === 1008) {
          connected(false);
          context.current = [];
          approval.current = null;
          go(0);
          I(null);
          M([]);
          R({ items: [] });
          notify("الربط اتقفل. امسح كود جديد");
          return;
        }
        if (ended) return;
        connected(false);
        timer = setTimeout(connect, 2800);
      };
    }
    connect();
    return () => {
      ended = true;
      clearTimeout(timer);
      socket.close();
    };
  }, [info, locked]);
  function notify(text) {
    N(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => N(""), 5200);
  }
  const refreshSeq = useRef(0);
  async function refresh(first = false) {
    const version = ++refreshSeq.current;
    try {
      let i = await api("info");
      if (version !== refreshSeq.current) return;
      if (info && info.draftId !== i.draftId) {
        O({ kind: "بيع", rows: [] });
        M([]);
        D(null);
        context.current = [];
        approval.current = null;
        go(0);
      }
      if (!info || info.draftId !== i.draftId) {
        U(JSON.parse(localStorage["recent:" + i.draftId] || "[]"));
        arrange(JSON.parse(localStorage["categories:" + i.draftId] || "[]"));
      }
      I(i);
      document.title = i.shop.name;
      document.documentElement.style.setProperty("--shop", i.shop.color);
      K(false);
      if (first) {
        topic.current =
          sessionStorage.getItem("topic:" + i.draftId) ||
          i.chats.at(-1)?.thread ||
          crypto.randomUUID();
        sessionStorage.setItem("topic:" + i.draftId, topic.current);
        const saved = i.chats.filter((x) => x.thread === topic.current);
        M(saved);
        context.current = saved.at(-1)?.ids || [];
      }
    } catch (e) {
      if (mobile) pairProblem(e.message);
      else if (e.message === "اكتب كلمة المرور") K(true);
      else notify(e.message);
    }
  }
  useEffect(() => {
    async function start() {
      if (!mobile) {
        const state = await api("license");
        license(state);
        if (!state.active) return;
      }
      const ticket = location.hash.split("#pair=")[1];
      if (ticket) {
        await joinPair({ ticket });
        return;
      }
      await refresh(true);
    }
    start().catch((e) => notify(e.message));
  }, []);
  useEffect(() => {
    if (!info || tab === 2) return;
    const id = ++seq.current;
    R({ items: [], loading: true, count: 0 });
    const t = setTimeout(
      () =>
        api("search", { ...filters, limit: tab === 0 ? 6 : 25 })
          .then((res) => {
            if (id === seq.current) R(res);
          })
          .catch((e) => notify(e.message)),
      140,
    );
    return () => clearTimeout(t);
  }, [filters, info, tab]);
  useEffect(() => {
    if (tab === 2) {
      const box = document.querySelector(".chat .scroll");
      if (!box) return;
      if (busy) {
        followChat.current = true;
        box.scrollTop = box.scrollHeight;
      } else if (
        followChat.current &&
        messages.at(-1)?.answer &&
        box.lastElementChild?.previousElementSibling
      )
        box.lastElementChild.previousElementSibling.scrollIntoView({
          block: "nearest",
        });
    }
  }, [busy, tab]);
  function go(t, f = {}) {
    N("");
    UE(null);
    T(t);
    F(t === 3 ? { mode: "ناقص" } : f);
    D(null);
    window.scrollTo(0, 0);
  }
  function update(changes) {
    F({ ...filters, ...changes, offset: 0 });
  }
  function open(x) {
    Y([]);
    api("related", { id: x.id })
      .then(Y)
      .catch(() => Y([]));
    approval.current = null;
    selectedContext.current = context.current = [x.id];
    let arr = [x.id, ...recent.filter((id) => id !== x.id)].slice(0, 12);
    localStorage["recent:" + info.draftId] = JSON.stringify(arr);
    U(arr);
    D({ detail: x });
  }
  async function save(x, op, data = {}) {
    if (saving) return;
    S(true);
    try {
      let e = await api("change", { id: x?.id, rev: x?.rev, op, ...data });
      if (info.role === "manager") UE(op === "مفضلة" ? null : e);
      D(null);
      notify(
        op === "مفضلة"
          ? e.after.fav
            ? "اتضاف للمفضلة"
            : "اتشال من المفضلة"
          : "تم " +
              op +
              " • " +
              e.after.name +
              " • الرصيد " +
              (e.after.qty ?? "؟"),
      );
      selectedContext.current = context.current = [e.after.id];
      approval.current = null;
      M((prev) =>
        prev.map((m) => ({
          ...m,
          items: m.items?.map((p) => (p.id === e.after.id ? e.after : p)),
        })),
      );
      await refresh();
    } catch (e) {
      alert(e.message);
      refresh();
    } finally {
      S(false);
    }
  }
  function undo(e) {
    if (e?.group) {
      if (confirm("ترجع العملية بالكامل؟"))
        api("revert", { group: e.group })
          .then(() => refresh())
          .catch((err) => notify(err.message));
      return;
    }
    if (e && confirm("ترجع حركة " + e.op + " على " + name(e.after) + "؟"))
      save(e.after, "تراجع", { event: e.id });
  }
  const topic = useRef(
    sessionStorage.getItem("malekTopic") ||
      crypto.randomUUID?.() ||
      String(Math.random()),
  );
  async function ask(text) {
    if (lockSend.current) return;
    if (busy || !text.trim()) return;
    lockSend.current = true;
    L("");
    B(true);
    M((prev) => [...prev, { text }]);
    try {
      const m = await api("chat", {
        text,
        thread: topic.current,
        continue: true,
        context: context.current,
        contextIsSelection: selectedContext.current === context.current,
        token: approval.current,
      });
      approval.current = m.token || null;
      if (m.changed) await refresh();
      if (m.batch) quick(m.kind || "أوامر", m.batch);

      context.current = m.ids;
      M((prev) => [...prev.slice(0, -1), m]);
      if (m.op === "إضافة") D({ edit: m.draft });
    } catch (e) {
      notify(e.message);
    } finally {
      lockSend.current = false;
      B(false);
    }
  }

  function choose(x, m) {
    selectedContext.current = context.current = [x.id];
    approval.current = null;
    if (m.op === "اسم") {
      open(x);
      return;
    }
    if (["زيادة", "خصم", "سعر"].includes(m.op))
      D({ change: x, op: m.op, n: m.n, price: m.price });
    else open(x);
  }

  async function joinPair(credentials) {
    const current = ++pairSerial.current;
    joinBusy(true);
    pairProblem("");
    try {
      let v = await api("pair", credentials);
      const secret = v.poll;
      while (!v.paired) {
        matchCode(v.match);
        await new Promise((done) => setTimeout(done, 1100));
        if (current !== pairSerial.current) return;
        v = await api("pair", { poll: secret });
      }
      if (current !== pairSerial.current) return;
      history.replaceState(null, "", "/");
      matchCode("");
      codeInput("");
      go(0);
      await refresh(true);
    } catch (e) {
      matchCode("");
      pairProblem(e.message);
    } finally {
      if (current === pairSerial.current) joinBusy(false);
    }
  }
  async function pair(renew = false, add = false) {
    if (pairing) return;
    pairBusy(true);
    try {
      const data = await api("mobile", {
        start: add || renew || !link,
        role: phoneRole,
        remember,
        renew,
      });
      setStatus(data.link ? data : null);
      setLink(data.link || "");
    } catch (e) {
      notify(e.message);
    } finally {
      pairBusy(false);
    }
  }
  async function upload(file, mode) {
    if (!file) return;
    if (
      mode === "restore" &&
      !confirm("استبدال البيانات الحالية بالنسخة؟ هتتحفظ نسخة قبل الاسترجاع.")
    )
      return;
    try {
      notify("براجع الملف…");
      const r = await api("upload/" + mode, file);
      N("");
      D({ preview: r });
    } catch (e) {
      notify(e.message);
    }
  }
  async function login(e) {
    e.preventDefault();
    try {
      const values = Object.fromEntries(new FormData(e.target));
      if (creating) {
        if (values.new !== values.repeat) throw Error("كلمتين المرور مختلفين");
        values.profile = { name: values.shopName, phone: values.phone };
        if (values.image?.size)
          values.profile.logo = await new Promise((resolve) =>
            photo(values.image, resolve),
          );
        delete values.image;
      }
      await api("login", values);
      location.reload();
    } catch (e) {
      alert(e.message);
    }
  }
  const creating = locked && entitlement?.setup;
  const password = (
    <form onSubmit={login} className="panel stack">
      <Lock />
      <h2>Stocklith</h2>
      {creating && !entitlement.profileExists && (
        <>
          <label>
            اسم المحل
            <input name="shopName" maxLength={65} placeholder="اختياري" />
          </label>
          <label>
            تليفون المحل
            <input name="phone" type="tel" maxLength={65} />
          </label>
          <label>
            لوجو اختياري
            <input
              type="file"
              name="image"
              accept="image/jpeg,image/png,image/webp"
            />
          </label>
        </>
      )}
      {locked && !creating && (
        <input name="user" placeholder="اسم الموظف • سيبه فاضي للمدير" />
      )}
      {!creating && (
        <input
          required
          name="password"
          type="password"
          placeholder={locked ? "كلمة المرور" : "كلمة المرور الحالية لو موجودة"}
        />
      )}
      {(!locked || creating) && (
        <input
          autoComplete="new-password"
          name="new"
          type="password"
          placeholder="كلمة مرور جديدة"
          minLength={10}
          required
        />
      )}
      {creating && (
        <input
          name="repeat"
          type="password"
          autoComplete="new-password"
          placeholder="تأكيد كلمة المرور"
          required
        />
      )}
      <button className="green">
        {creating ? "إنشاء حساب المالك" : locked ? "دخول" : "حفظ كلمة المرور"}
      </button>
    </form>
  );
  if (entitlement && !entitlement.active)
    return (
      <div className="center">
        <div className="panel stack">
          <h2>تفعيل Stocklith</h2>
          <p>كود الجهاز</p>
          <code>{entitlement.machine}</code>
          <label>
            اختار ملف الرخصة
            <input
              type="file"
              accept=".json"
              onChange={async (e) => {
                try {
                  await api(
                    "activate",
                    JSON.parse(await e.target.files[0].text()),
                  );
                  location.reload();
                } catch (err) {
                  notify(err.message);
                }
              }}
            />
          </label>
          {notice}
        </div>
      </div>
    );
  if (locked)
    return (
      <div className="center">
        <section>
          <Crown />
          <h1>أهلاً بيك في المحل</h1>
          <p>
            {creating
              ? "اعمل كلمة مرور للمالك من ١٠ حروف على الأقل"
              : "اكتب كلمة المرور لفتح المخزون"}
          </p>
          {password}
          <p>{notice}</p>
        </section>
      </div>
    );
  if (!info && mobile)
    return (
      <main className="connectPage">
        <div className="joinCard">
          <Crown />
          <strong>Stocklith</strong>
          <h2>
            {matching ? "مستني موافقة الكمبيوتر" : "اربط الموبايل بالمحل"}
          </h2>
          {matching ? (
            <>
              <p>اتأكد إن نفس الرقم ظاهر على الكمبيوتر واضغط «موافقة» هناك.</p>
              <b className="pairNumber">{matching}</b>
              <button
                onClick={() => {
                  ++pairSerial.current;
                  joinBusy(false);
                  matchCode("");
                  history.replaceState(null, "", "/");
                }}
              >
                إلغاء
              </button>
            </>
          ) : (
            <>
              <p>
                من الكمبيوتر افتح ربط الموبايل. اكتب الست أرقام الظاهرة جنب
                المربع.
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  joinPair({ code: phoneCode });
                }}
              >
                <input
                  className="codeInput"
                  aria-label="كود الاتصال"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="------"
                  value={phoneCode}
                  onChange={(e) =>
                    codeInput(e.target.value.replace(/[^0-9٠-٩]/g, ""))
                  }
                />
                <button
                  className="green"
                  disabled={joining || phoneCode.length !== 6}
                >
                  طلب الاتصال
                </button>
              </form>
              <button onClick={() => refresh(true)}>
                إعادة الاتصال بجهاز موثوق
              </button>
            </>
          )}
          {(pairError || notice) && (
            <p className="voiceProblem">{pairError || notice}</p>
          )}
        </div>
      </main>
    );
  if (!info)
    return (
      <div className="center">
        {notice ||
          (mobile ? "امسح كود الربط من الإعدادات" : "بنجهز قطع الغيار…")}
      </div>
    );
  const card = (x) => (
    <PartCard
      key={x.id}
      x={x}
      info={info}
      saving={saving}
      open={open}
      save={save}
      onChange={D}
      money={money}
    />
  );
  const search = (
    <div className="search flex">
      <Search />
      <input
        value={filters.q || ""}
        onChange={(e) => update({ q: e.target.value })}
        placeholder="اكتب اسم القطعة أو الكود أو العربية…"
        onKeyDown={(e) => {
          if (e.key === "Enter" && tab !== 3) go(1, filters);
        }}
      />
      {filters.q && (
        <button className="plain" onClick={() => update({ q: "" })}>
          <X />
        </button>
      )}

      <button
        className="green"
        onClick={() => (tab === 3 ? update({ offset: 0 }) : go(1, filters))}
      >
        بحث
      </button>
    </div>
  );
  const fields = {
    name: "اسم القطعة",
    cat: "القسم",
    sub: "القسم الفرعي",
    code: "الكود",
    brand: "النوع والماركة",
    origin: "بلد المنشأ",
    vehicle: "العربية",
    price: "السعر بالجنيه",
    qty: "الرصيد",
    minimum: "حد التنبيه",
    place: "الرف",
    cost: "سعر الشراء",
    model: "الموديل",
    years: "السنوات",
    family: "مجموعة بدائل مؤكدة",
    fits: "عربيات متوافقة مؤكدة",
    alternatives: "أكواد بديلة بفواصل",
    alias: "أسماء تانية للبحث",
    note: "ملاحظات",
  };
  function editor(x) {
    const basic = ["name", "qty", "price", "cost", "origin"];
    function field(k) {
      const number = ["price", "qty", "minimum", "cost"].includes(k);
      return (
        <label key={k}>
          {fields[k]}
          <input
            name={k}
            type={number ? "number" : "text"}
            step={["price", "cost"].includes(k) ? ".01" : "1"}
            min={number ? 0 : undefined}
            list={
              k === "origin"
                ? "origins"
                : k === "cat"
                  ? "departments"
                  : undefined
            }
            required={k === "name"}
            defaultValue={x[k] ?? ""}
          />
        </label>
      );
    }
    return (
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const item = Object.fromEntries(new FormData(e.target));
          for (const k of ["price", "qty", "cost"])
            item[k] = item[k] === "" ? null : +item[k];
          item.specific = !!item.specific;
          if (x.id && !confirm("حفظ تعديلات " + item.name + "؟")) return;
          save(x, x.id ? "تعديل" : "إضافة", { item });
        }}
      >
        <div className="grid">{basic.map(field)}</div>
        <datalist id="origins">
          {["ياباني", "كوري", "صيني", "تايواني", "تايلاندي"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </datalist>
        <datalist id="departments">
          {info.cat.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </datalist>
        <details>
          <summary>تفاصيل إضافية</summary>
          <div className="grid">
            {Object.keys(fields)
              .filter((k) => !basic.includes(k))
              .map(field)}
          </div>
          <small>
            اكتب نفس اسم المجموعة بس للبدائل اللي اتأكدت إنها تنفع مكان بعض.
          </small>
          <label>
            <input
              type="checkbox"
              name="specific"
              defaultChecked={x.specific}
            />{" "}
            لازم النوع ده يكون متوفر
          </label>
        </details>
        <button className="green" disabled={saving}>
          حفظ الصنف
        </button>
      </form>
    );
  }
  function modal() {
    const { detail: x, edit, change, preview, op } = dialog;

    if (edit)
      return (
        <>
          <h2>{edit.id ? "تعديل القطعة" : "قطعة جديدة"}</h2>
          {editor(edit)}
        </>
      );
    if (preview)
      return (
        <Importer
          data={preview}
          api={api}
          done={() => {
            go(1);
            refresh(true);
            notify("تم الحفظ");
          }}
        />
      );
    if (change)
      return (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            save(change, op, {
              n: +e.target.elements.amount.value,
              price: +e.target.elements.cost.value,
            });
          }}
        >
          <h2>
            {op} • {name(change)}
          </h2>
          <p>
            الرصيد {change.qty ?? "؟"} • {money(change.price)}
          </p>
          <label hidden={op === "سعر"}>
            الكمية
            <input
              name="amount"
              type="number"
              required
              min="1"
              defaultValue={dialog.n || 1}
            />
          </label>
          <label>
            سعر جديد لو مطلوب
            <input
              name="cost"
              type="number"
              step=".01"
              min=".01"
              required={op === "سعر"}
              defaultValue={dialog.price || ""}
            />
          </label>
          <button className="green" disabled={saving}>
            تأكيد {op}
          </button>
        </form>
      );
    return (
      <div className="stack">
        <h2>{x.name || "اسم ناقص"}</h2>

        <p>
          {x.cat} / {x.sub} · #{x.id}{" "}
          {x.suggestedCategory && <b>راجع التصنيف • {x.suggestedCategory}</b>}
        </p>
        <h3>
          {money(x.price)} · الرصيد {x.qty ?? "غير محدد"}
        </h3>
        <p>
          {[x.code, x.brand, x.origin, x.vehicle, x.place, x.alias, x.note]
            .filter(Boolean)
            .join(" • ")}
        </p>
        <small>
          المصدر {x.source} · {x.method} {x.review}
        </small>
        <p>
          {x.fits && "توافق مسجل • " + x.fits}{" "}
          {x.alternatives && "بدائل • " + x.alternatives}
        </p>
        {info.role === "manager" && !x.archived && (
          <Supply key={x.id} api={api} item={x} />
        )}
        {related.length > 0 && (
          <details>
            <summary>أنواع وأكواد مرتبطة ({related.length})</summary>
            {related.map((v) => (
              <button key={v.id} onClick={() => open(v)}>
                {v.reason} • {name(v)} • {money(v.price)} • {v.qty ?? "؟"}
              </button>
            ))}
          </details>
        )}
        {info.role === "seller" && (
          <button onClick={() => D({ change: x, op: "خصم" })}>خصم كمية</button>
        )}
        {info.role === "manager" && (
          <>
            <button
              onClick={() =>
                D({
                  edit: {
                    name: x.name,
                    cat: x.cat,
                    sub: x.sub,
                    vehicle: x.vehicle,
                    model: x.model,
                    years: x.years,
                  },
                })
              }
            >
              نوع جديد
            </button>
            <button onClick={() => quick("بيع", [{ item: x, qty: 1 }])}>
              <ShoppingCart />
              بيع سريع
            </button>
            <div className="flex wrap">
              {["زيادة", "خصم", "سعر"].map((o) => (
                <button
                  key={o}
                  className="green"
                  onClick={() => D({ change: x, op: o })}
                >
                  {o}
                </button>
              ))}
              <button onClick={() => D({ edit: x })}>
                <SquarePen />
                تعديل
              </button>
              <button
                onClick={() =>
                  D({
                    edit: {
                      name: x.name,
                      cat: x.cat,
                      sub: x.sub,
                      vehicle: x.vehicle,
                    },
                  })
                }
              >
                <Copy />
                نوع جديد
              </button>
              <button
                onClick={() =>
                  go(1, { q: x.name.split(" ").slice(0, 3).join(" ") })
                }
              >
                الأنواع المشابهة
              </button>
              <button
                onClick={() => {
                  selectedContext.current = context.current = [x.id];
                  approval.current = null;
                  go(2);
                  L("");
                }}
              >
                اسأل المَلِك
              </button>
              <button
                onClick={() =>
                  confirm("تأكيد تغيير الأرشفة؟") && save(x, "أرشفة")
                }
              >
                <Archive />
                {x.archived ? "استرجاع" : "أرشفة"}
              </button>
            </div>
          </>
        )}
      </div>
    );
  }
  function select(k, title, options) {
    return (
      <select
        value={filters[k] || ""}
        onChange={(e) =>
          update({ [k]: e.target.value, ...(k === "cat" ? { sub: "" } : {}) })
        }
      >
        <option value="">{title}</option>
        {options.map((o) => (
          <option key={o}>{o}</option>
        ))}
      </select>
    );
  }
  return (
    <>
      <aside>
        <div className="logo">
          <Crown />
          {info.shop.logo && (
            <img
              style={{ width: 46, height: 46, borderRadius: 12 }}
              src={info.shop.logo}
            />
          )}
          <b>{info.shop.name}</b>
          {!mobile && (
            <button
              onClick={async () => {
                await api("logout", {});
                location.replace("/");
              }}
            >
              خروج
            </button>
          )}
        </div>
        <select
          className="mobileMenu32"
          aria-label="كل الأقسام"
          value={tab}
          onChange={(e) => go(Number(e.target.value))}
        >
          {tabs.map((t, i) =>
            (mobile && i === 5) ||
            (info.role !== "manager" &&
              ![0, 1, 3, ...(info.role === "seller" ? [6] : [])].includes(
                i,
              )) ? null : (
              <option key={i} value={i}>
                {t}
              </option>
            ),
          )}
        </select>
        <style>
          {
            ".mobileMenu32{display:none}@media(max-width:650px){aside .mobileMenu32{display:block;width:100%}aside nav{display:none!important}}"
          }
        </style>
        <nav>
          {tabs.map((t, i) => {
            if (
              (mobile && i === 5) ||
              (info.role !== "manager" &&
                ![0, 1, 3, ...(info.role === "seller" ? [6] : [])].includes(i))
            )
              return null;
            const Icon = icons[i];
            return (
              <button
                key={i}
                className={tab === i ? "on" : ""}
                onClick={() => go(i)}
              >
                <Icon />
                {t}
              </button>
            );
          })}
        </nav>
        <small className="status">
          ● {info.ai ? "المساعد متصل محليًا" : "وضع البحث المحلي"}
        </small>
      </aside>
      <main className={"view" + tab}>
        {tab !== 2 && info.role === "manager" && (
          <button className="king" onClick={() => go(2)}>
            <Crown /> اسأل المَلِك
          </button>
        )}
        <header className="flex">
          <h1>{tabs[tab]}</h1>
          <small className="net">
            {live ? "● متصل محليًا" : "بنعيد الاتصال…"}
          </small>
          <div className="flex">
            <button title="الوضع الليلي" onClick={() => theme("darkMode")}>
              <SunMoon />
            </button>
            <button title="تكبير" onClick={() => theme("largeMode")}>
              <Type />
            </button>
          </div>
          <button
            hidden={info.role !== "manager"}
            style={info.role !== "manager" ? { display: "none" } : {}}
            className="green"
            onClick={() => D({ edit: { cat: filters.cat, sub: filters.sub } })}
          >
            <Plus />
            إضافة قطعة
          </button>
        </header>
        {inbox && (
          <div className="panel transfer">
            <img src={inbox} />
            <a href={inbox} download="mobile.jpg">
              حفظ صورة الموبايل
            </a>
            <button onClick={() => setInbox("")}>إغلاق</button>
          </div>
        )}
        {mobile && tab === 0 && (
          <a href="/field.html" className="panel">
            دفتر الموبايل • شغل من غير شبكة
          </a>
        )}
        {mobile && info.role === "manager" && tab === 0 && (
          <label className="panel stack">
            إرسال صورة للكمبيوتر
            <input
              type="file"
              accept="image/*"
              capture="environment"
              onChange={(e) =>
                photo(e.target.files[0], async (pic) => {
                  try {
                    await api("handoff", { photo: pic });
                    notify("وصلت للكمبيوتر");
                  } catch (err) {
                    notify(err.message);
                  }
                })
              }
            />
          </label>
        )}
        {tab === 3 && !mobile && info.role === "manager" && (
          <div className="heading">
            <h2>طلبية المورد</h2>

            <a
              href={"/api/needs?" + new URLSearchParams(filters)}
              download="needs.xlsx"
            >
              تنزيل النواقص Excel
            </a>
          </div>
        )}
        {tab === 3 && !mobile && info.role === "manager" && (
          <Alternatives api={api} refresh={refresh} />
        )}
        {tab === 6 && (
          <Order
            key={info.draftId}
            api={api}
            notify={notify}
            info={info}
            refresh={refresh}
            initial={order}
          />
        )}
        {tab === 0 && (
          <>
            {!mobile && !info.embeddings && welcome && (
              <div className="welcome3">
                <b>أهلاً بيك • ابدأ تجهيز محلك</b>
                <p>
                  اكتب بيانات المحل وحدد كلمة مرور، أو ابدأ بإضافة أول قطعة. كل
                  بياناتك على الكمبيوتر.
                </p>
                <button onClick={() => go(5)}>الإعدادات والاستيراد</button>
                <button
                  onClick={() => {
                    localStorage.malekIntro3 = "1";
                    welcomeSet(false);
                  }}
                >
                  تخطي
                </button>
              </div>
            )}
            <div className="hero">
              <div className="heroTop">
                <div>
                  <small>
                    المخزون المحلي · {info.embeddings.toLocaleString("en-US")}{" "}
                    صنف
                  </small>
                  <h2>بتدوّر على إيه النهارده؟</h2>
                </div>
                {info.role === "manager" && (
                  <button onClick={() => go(2)}>
                    <Crown />
                    اسأل المَلِك
                  </button>
                )}
              </div>
              {search}
              <div className="flex wrap tools">
                {!mobile && <button onClick={() => go(5)}>ربط الموبايل</button>}
                {info.role === "manager" && (
                  <>
                    <button onClick={() => quick()}>
                      <Receipt />
                      تصوير فاتورة
                    </button>
                    <button onClick={() => quick("بيع")}>
                      <ShoppingCart />
                      بيع سريع
                    </button>
                  </>
                )}
              </div>
            </div>
            {!filters.q && (
              <>
                <div className="heading">
                  <h2>الأقسام</h2>
                  <button className="plain" onClick={() => A(!all)}>
                    {all ? "عرض أقل" : "كل الأقسام"}
                    <ChevronLeft />
                  </button>
                </div>
                <div className="cats">
                  {[...info.cat]
                    .sort(
                      (a, b) =>
                        Number(!!categories[b]) - Number(!!categories[a]) ||
                        info.counts[b] - info.counts[a],
                    )
                    .sort(
                      (a, b) =>
                        (savedOrder.includes(a) ? savedOrder.indexOf(a) : 999) -
                        (savedOrder.includes(b) ? savedOrder.indexOf(b) : 999),
                    )
                    .slice(0, all ? 100 : 8)
                    .map((c, i) => {
                      let Icon = categories[c] || Layers;
                      return (
                        <button
                          key={c}
                          draggable
                          onDragStart={(e) =>
                            e.dataTransfer.setData("text/plain", c)
                          }
                          onDragOver={(e) => e.preventDefault()}
                          onDrop={(e) => {
                            const src = e.dataTransfer.getData("text/plain");
                            if (!info.cat.includes(src)) return;
                            const list = [
                              ...document.querySelectorAll(".cats button"),
                            ]
                              .map((b) => b.dataset.cat)
                              .filter((v) => v !== src);
                            list.splice(i, 0, src);
                            arrange(list);
                            localStorage["categories:" + info.draftId] =
                              JSON.stringify(list);
                          }}
                          data-cat={c}
                          onClick={() => go(1, { cat: c })}
                        >
                          <span className={"tile c" + (i % 4)}>
                            <Icon />
                          </span>
                          <span>
                            {c}
                            <small>{info.counts[c]} سجل</small>
                          </span>
                        </button>
                      );
                    })}
                </div>
              </>
            )}
            <div className="heading">
              <h2>
                {filters.q ? "نتائج البحث" : filters.mode || "قطع الغيار"}
              </h2>
              <div className="flex wrap">
                <button
                  hidden={tab === 3}
                  onClick={() => update({ mode: filters.mode ? "" : "مفضلة" })}
                >
                  <Star />
                  المفضلة
                </button>
                <button onClick={() => go(1, filters)}>عرض الكل</button>
              </div>
            </div>
          </>
        )}
        {(tab === 1 || tab === 3) && (
          <>
            <div className="panel stack">
              {search}
              <div className="flex wrap">
                {select("cat", "كل الأقسام", info.cat)}
                {select("sub", "القسم الفرعي", info.subs[filters.cat] || [])}
                {select("origin", "المنشأ", info.origin)}
                {select("quality", "جودة البيانات", [
                  "رصيد مجهول",
                  "سعر ناقص",
                  "كود مكرر",
                  "متاح بلا سعر أو كود",
                  "كود ناقص",
                  "كود متشابه",
                  "منشأ للمراجعة",
                  "توافق غير موثق",
                ])}
                {select("vehicle", "العربية", info.vehicle)}
                {tab !== 3 &&
                  select("mode", "كل الحالات", [
                    "متاح",
                    "ناقص",
                    "نفد",
                    "مفضلة",
                    "مراجعة",
                    "تصنيف تقديري",
                    "أرشيف",
                  ])}
                <input
                  type="number"
                  placeholder="أقصى سعر"
                  value={filters.max || ""}
                  onChange={(e) => update({ max: e.target.value })}
                />
                <button onClick={() => go(tab)}>مسح الفلاتر</button>
                <button onClick={() => tableMode(!table)}>
                  {table ? "شبكة" : "جدول"}
                </button>
                {!mobile && info.role === "manager" && (
                  <a
                    href={
                      "/api/report?inventory=1&" + new URLSearchParams(filters)
                    }
                    download="inventory.xlsx"
                  >
                    تصدير النتائج
                  </a>
                )}
              </div>
            </div>
            <div className="heading">
              <h3>
                {results.loading ? "جاري البحث…" : results.count + " نتيجة"}
              </h3>
              <button onClick={() => group(!compact)}>
                {compact ? "قائمة" : "تجميع الأنواع"}
              </button>
              <button onClick={() => update({ sort: !filters.sort })}>
                {filters.sort ? "حسب التطابق" : "الأرخص أولاً"}
              </button>
            </div>
          </>
        )}
        {[0, 1, 3].includes(tab) && (
          <>
            <div className={"panel products " + (table ? "rows3" : "cards3")}>
              {compact
                ? Object.entries(
                    Object.groupBy(results.items, (x) => x.name),
                  ).map(([k, rows]) => (
                    <details key={k}>
                      <summary>
                        {k} • {rows.length} في الصفحة
                      </summary>
                      {rows.map(card)}
                    </details>
                  ))
                : results.items.map(card)}
              {!results.loading && !results.items.length && (
                <p>مفيش قطع مطابقة</p>
              )}
            </div>
            {!!results.suggestions?.length && (
              <details className="panel">
                <summary>اقتراحات قريبة للمراجعة • خارج عدد التطابقات</summary>
                <div className="products cards3">
                  {results.suggestions.map(card)}
                </div>
              </details>
            )}
            {tab === 0 && recent.length > 0 && (
              <div className="flex wrap">
                <Clock />
                آخر قطع فتحتها{" "}
                {recent.slice(0, 5).map((id) => (
                  <button key={id} onClick={() => go(1, { q: "#" + id })}>
                    #{id}
                  </button>
                ))}
              </div>
            )}
            {tab !== 0 && (
              <div className="flex">
                <button
                  disabled={!filters.offset}
                  onClick={() => {
                    F({ ...filters, offset: filters.offset - 25 });
                    window.scrollTo(0, 0);
                  }}
                >
                  السابق
                </button>
                <button
                  disabled={(filters.offset || 0) + 25 >= results.count}
                  onClick={() => {
                    F({ ...filters, offset: (filters.offset || 0) + 25 });
                    window.scrollTo(0, 0);
                  }}
                >
                  التالي
                </button>
              </div>
            )}
          </>
        )}
        {tab === 2 && (
          <div className="panel chat">
            <div className="flex chatHead">
              <Crown />
              <b>المَلِك</b>
              <select
                aria-label="المحادثات"
                style={{ maxWidth: 160 }}
                value={topic.current}
                onFocus={() => refresh()}
                onChange={(e) => {
                  topic.current = e.target.value;
                  sessionStorage.setItem(
                    "topic:" + info.draftId,
                    topic.current,
                  );
                  const saved = info.chats.filter(
                    (x) => x.thread === topic.current,
                  );
                  M(saved);
                  context.current = saved.at(-1)?.ids || [];
                  approval.current = null;
                }}
                disabled={busy}
              >
                <option value="" disabled>
                  المحادثات
                </option>
                {[
                  ...new Map(
                    info.chats.map((x) => [x.thread, x.text]),
                  ).entries(),
                ]
                  .reverse()
                  .map(([id, text]) => (
                    <option key={id} value={id}>
                      {text.slice(0, 36)}
                    </option>
                  ))}
              </select>
              {messages.length > 0 && !mobile && (
                <button
                  disabled={busy}
                  onClick={async () => {
                    if (!confirm("حذف المحادثة دي من الحساب؟")) return;
                    try {
                      await api("chat/delete", {
                        thread: topic.current,
                        confirm: true,
                      });
                      topic.current = crypto.randomUUID();
                      sessionStorage.setItem(
                        "topic:" + info.draftId,
                        topic.current,
                      );
                      M([]);
                      context.current = [];
                      approval.current = null;
                      await refresh();
                    } catch (e) {
                      notify(e.message);
                    }
                  }}
                >
                  حذف
                </button>
              )}
              <button
                onClick={() => {
                  M([]);
                  topic.current =
                    crypto.randomUUID?.() || String(Math.random());
                  sessionStorage.setItem(
                    "topic:" + info.draftId,
                    topic.current,
                  );
                  context.current = [];
                  approval.current = null;
                }}
              >
                محادثة جديدة
              </button>
            </div>
            <div
              className="scroll"
              onScroll={({ currentTarget: box }) => {
                if (busy)
                  followChat.current =
                    box.scrollHeight - box.clientHeight - box.scrollTop < 32;
              }}
            >
              {!messages.length && (
                <>
                  <h2>اسألني عن أي قطعة</h2>
                  {[
                    "عندي دسك لاف؟",
                    "بكام ISC506؟",
                    "إيه القطع اللي خلصت؟",
                  ].map((t) => (
                    <button key={t} onClick={() => ask(t)}>
                      {t}
                    </button>
                  ))}
                </>
              )}
              {messages.map((m, i) => (
                <div key={i}>
                  <p className="mine">{m.text}</p>
                  {m.answer && (
                    <div className="answer">
                      {m.answer}

                      <small>{m.ai ? "المَلِك · Qwen 3.5" : "المَلِك"}</small>
                      {m.token && approval.current === m.token && (
                        <div className="flex">
                          <button
                            className="green"
                            disabled={busy}
                            onClick={() => ask("أكد")}
                          >
                            تأكيد
                          </button>
                          <button disabled={busy} onClick={() => ask("إلغاء")}>
                            إلغاء
                          </button>
                        </div>
                      )}
                      {m.lookup && m.count > m.items?.length && (
                        <button onClick={() => go(1, m.lookup)}>
                          افتح كل النتائج
                        </button>
                      )}
                      {m.count > 0 && (
                        <small>
                          عرض {m.items?.length || 0} من {m.count}
                        </small>
                      )}
                      <ChatCards items={m.items} choose={(x) => choose(x, m)} />
                      {!!m.suggestions?.length && (
                        <details>
                          <summary>أسماء قريبة غير مؤكدة</summary>
                          <ChatCards items={m.suggestions} choose={open} />
                        </details>
                      )}
                    </div>
                  )}
                </div>
              ))}
              {busy && <p>ثانية واحدة…</p>}
              <div ref={bottom} />
            </div>
            <div className="flex wrap suggestions">
              {!approval.current &&
                messages.length > 0 &&
                context.current.length > 0 &&
                [
                  "قارن بينهم",
                  "أرخص واحد",
                  "نقص منه واحدة",
                  "رجع آخر تعديل",
                ].map((t) => (
                  <button key={t} disabled={busy} onClick={() => ask(t)}>
                    {t}
                  </button>
                ))}
            </div>

            <form
              className="flex"
              onSubmit={(e) => {
                e.preventDefault();
                ask(line);
              }}
            >
              <input
                value={line}
                onChange={(e) => L(e.target.value)}
                placeholder="اكتب سؤالك للملك…"
              />
              <button disabled={busy} className="green">
                <Send />
                إرسال
              </button>
            </form>
          </div>
        )}
        {tab === 4 && (
          <div className="panel stack">
            <Audit api={api} rows={info.history}>
              {(e) => (
                <div className="flex event" key={e.id}>
                  <div>
                    <b>
                      {e.device} {e.kind} {e.invoice} {e.op} · {name(e.after)}
                    </b>
                    <small>
                      #{e.id} · {e.clockWarning && "⚠ راجع ساعة الجهاز • "}
                      {dateLabel(e.occurredAt || (e.uuid ? null : e.time))}{" "}
                      {e.uuid && " • ترحيل " + dateLabel(e.syncedAt || e.time)}{" "}
                      {e.documentDate &&
                        " • مستند " + dateLabel(e.documentDate)}{" "}
                      · الرصيد {e.before?.qty ?? "؟"} ← {e.after.qty ?? "؟"} ·{" "}
                      {money(e.before?.price)} ← {money(e.after.price)}
                      {e.legacyRefundCost && (
                        <strong> • راجع تكلفة الشراء بعد المرتجع القديم</strong>
                      )}
                      {e.ledgerKind && (
                        <>
                          {" "}
                          · {e.ledgerKind} {e.undoOf ? "عكس" : ""} ·{" "}
                          {e.settledQty ?? "؟"} × {money(e.unit)} ={" "}
                          {money(e.lineTotal)} · {e.group || e.sourceGroup}
                        </>
                      )}
                    </small>
                  </div>
                  <button
                    hidden={Boolean(e.reversed || e.undoOf)}
                    onClick={() => undo(e)}
                  >
                    <Undo2 />
                    تراجع
                  </button>
                </div>
              )}
            </Audit>
          </div>
        )}
        {tab === 5 && (
          <div className="stack">
            <Admin
              owner={info.owner}
              api={api}
              go={go}
              order={(o) => {
                O(o);
                go(6);
              }}
            />
            <Health api={api} />
            <div className="panel stack">
              <h2>ربط الموبايل</h2>
              {status?.requested && (
                <div className="approval">
                  <h3>طلب ربط من {status.requested.name}</h3>
                  <p>
                    طابق الرقم ده مع شاشة الموبايل قبل الموافقة. الصلاحية{" "}
                    {
                      {
                        viewer: "بحث فقط",
                        seller: "بحث وخصم",
                        manager: "مدير المخزون",
                      }[status.role]
                    }
                  </p>
                  <b className="pairNumber">{status.requested.match}</b>
                  <div className="flex">
                    {[true, false].map((allow) => (
                      <button
                        key={String(allow)}
                        className={allow ? "green" : ""}
                        onClick={async () => {
                          try {
                            setStatus(
                              await api("mobile", {
                                decision: status.requested.id,
                                allow,
                              }),
                            );
                          } catch (e) {
                            notify(e.message);
                          }
                        }}
                      >
                        {allow ? "موافقة" : "رفض"}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="flex wrap">
                <select
                  aria-label="صلاحية الموبايل"
                  value={phoneRole}
                  onChange={(e) => role(e.target.value)}
                >
                  <option value="viewer">بحث فقط</option>
                  <option value="seller">بحث وخصم</option>
                  <option value="manager">مدير المخزون</option>
                </select>
                <label>
                  <input
                    type="checkbox"
                    checked={remember}
                    onChange={(e) => trust(e.target.checked)}
                  />{" "}
                  جهاز موثوق لمدة ٣٠ يوم
                </label>
              </div>
              <p>
                امسح الكود خلال ٣ دقايق على نفس الشبكة. الاتصال بشهادة محلية.
                طابق البصمة قبل الثقة فيها. افتح الربط من الكمبيوتر كل مرة تشغّل
                البرنامج. إيقاف الربط بيلغي الأجهزة المحفوظة.
              </p>
              <button
                className="green"
                disabled={pairing}
                onClick={() => pair()}
              >
                {link ? "إيقاف الربط" : "إظهار كود الربط"}
              </button>
              {!link && status?.active && (
                <button onClick={() => pair(true)}>
                  فصل الأجهزة وإعادة الربط
                </button>
              )}
              {link && (
                <div className="pairbox">
                  {status?.code ? (
                    <div className="qrPanel">
                      <QRCodeSVG
                        className="phonecode"
                        value={link}
                        size={310}
                        marginSize={5}
                        level="Q"
                        title="كود ربط موبايل واحد"
                      />
                      <div>
                        <h3>امسح الكود بالكاميرا</h3>
                        <p>
                          أو افتح العنوان ده في متصفح الموبايل واكتب الكود
                          المؤقت.
                        </p>
                        <strong dir="ltr">{new URL(link).origin}</strong>
                        <b className="pairNumber">{status.code}</b>
                        <small>
                          صالح لمدة {status.ticketSeconds} ثانية · وافق على
                          الطلب من هنا
                        </small>
                      </div>
                    </div>
                  ) : (
                    <b>
                      {status?.requested
                        ? "راجع طلب الجهاز فوق"
                        : status?.connected
                          ? "✓ الموبايل اتربط"
                          : "الكود انتهى أو اتستخدم، اضغط كود لجهاز إضافي"}
                    </b>
                  )}
                  <small>
                    لو غيرت الصلاحية اعمل كود جديد. لو مسحت الكود ومظهرش طلب،
                    جرّب الطريقة اليدوية.
                  </small>
                  {status?.fingerprint && (
                    <details>
                      <summary>شهادة المحل وبصمة الجذر</summary>
                      <p>
                        لو ظهر تحذير أمان توقّف. انقل الشهادة من الكمبيوتر بوسيلة
                        موثوقة وقارن بصمتها قبل تثبيتها بمساعدة المسؤول. تغيير
                        العنوان ممكن يتطلب شهادة جديدة.
                      </p>
                      <a href="/api/trust-root" download="Malek-LAN.cer">
                        حفظ شهادة المحل
                      </a>
                      <code
                        style={{
                          overflowWrap: "anywhere",
                          direction: "ltr",
                          display: "block",
                        }}
                      >
                        {status.fingerprint}
                      </code>
                    </details>
                  )}
                  {status?.devices?.map((d) => (
                    <div className="flex wrap" key={d.id}>
                      {d.name} •{" "}
                      {
                        { manager: "مدير", seller: "بيع", viewer: "بحث" }[
                          d.role
                        ]
                      }{" "}
                      {d.trusted ? "• موثوق" : ""}
                      <button
                        onClick={async () =>
                          setStatus(await api("mobile", { revoke: d.id }))
                        }
                      >
                        فصل الجهاز
                      </button>
                    </div>
                  ))}
                  <button disabled={pairing} onClick={() => pair(false, true)}>
                    كود لجهاز إضافي
                  </button>
                  <button disabled={pairing} onClick={() => pair(true)}>
                    كود جديد وإيقاف القديم
                  </button>
                </div>
              )}
            </div>
            <div className="panel stack">
              <h2>بيانات المحل</h2>
              <form
                hidden={!info.owner}
                className="shop"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  const data = Object.fromEntries(f);
                  const save = async (logo) => {
                    try {
                      await api("shop", { ...data, logo });
                      await refresh();
                      notify("اتحفظت بيانات المحل");
                    } catch (err) {
                      notify(err.message);
                    }
                  };
                  if (data.logo?.size) photo(data.logo, save);
                  else save(info.shop.logo);
                }}
              >
                <label>
                  اسم المحل
                  <input name="name" defaultValue={info.shop.name} />
                </label>
                <label>
                  التليفون
                  <input name="phone" defaultValue={info.shop.phone} />
                  <input
                    placeholder="العنوان"
                    name="address"
                    defaultValue={info.shop.address || ""}
                  />
                </label>
                <label>
                  النشاط
                  <input name="activity" defaultValue={info.shop.activity} />
                </label>
                <label>
                  اللون
                  <input
                    name="color"
                    type="color"
                    defaultValue={info.shop.color}
                  />
                </label>
                <label>
                  اللوجو
                  <input type="file" name="logo" accept="image/*" />
                </label>
                <button className="green">حفظ بيانات المحل</button>
              </form>
              <p>
                الذاكرة {info.ram} جيجا • الرخصة {info.licenseKind} • البحث
                المحلي {info.embeddings} صنف
              </p>
              <div className="flex wrap">
                <a href="/api/excel" download="Malek.xlsx">
                  تصدير Excel
                </a>
                <a hidden={!info.owner} href="/api/backup" download="Malek.gz">
                  نسخة محلية غير مشفّرة لنفس التثبيت
                </a>
              </div>
              <label>
                استيراد Excel أو CSV
                <input
                  type="file"
                  accept=".xlsx,.csv"
                  onChange={(e) => upload(e.target.files[0], "import")}
                />
              </label>
              <label hidden={!info.owner}>
                استرجاع نسخة
                <input
                  type="file"
                  accept=".gz"
                  onChange={(e) => upload(e.target.files[0], "restore")}
                />
              </label>
            </div>
            {info.owner && (
              <RecoveryKit
                verified={dateLabel(info.lastRecovery)}
                workspace={info.workspace}
              />
            )}
            {info.owner && password}
            {info.locked && (
              <button
                onClick={async () => {
                  await api("logout", {});
                  location.reload();
                }}
              >
                قفل البرنامج
              </button>
            )}
          </div>
        )}
      </main>
      {dialog && (
        <div className="overlay" onClick={() => D(null)}>
          <section onClick={(e) => e.stopPropagation()}>
            <button className="close" onClick={() => D(null)}>
              <X />
            </button>
            {modal()}
          </section>
        </div>
      )}
      {notice && (
        <div className="toast">
          {notice}{" "}
          {undoEvent && notice.startsWith("تم " + undoEvent.op + " •") && (
            <button
              style={{ color: "#103337" }}
              onClick={() => undo(undoEvent)}
            >
              تراجع
            </button>
          )}
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("app")).render(<App />);
