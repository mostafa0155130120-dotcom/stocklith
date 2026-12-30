import React, { useState, useEffect } from "react";
export function dateLabel(value) {
  if (!value) return "—";
  const match = /^(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d))?/.exec(value);
  if (!match) return value;
  const [, year, month, day, h, m] = match;
  return (
    day +
    "/" +
    month +
    "/" +
    year +
    (h ? "، " + (+h % 12 || 12) + ":" + m + " " + (+h >= 12 ? "م" : "ص") : "")
  );
}
export function Admin({ api, go, order, owner }) {
  const [users, U] = useState([]),
    [files, F] = useState([]),
    [err, E] = useState("");
  useEffect(() => {
    if (owner)
      api("staff")
        .then(U)
        .catch((e) => E(e.message));
    api("received")
      .then(F)
      .catch((e) => E(e.message));
  }, []);
  async function save(payload) {
    try {
      U(await api("staff", payload));
      E("");
    } catch (e) {
      E(e.message);
    }
  }
  return (
    <>
      <div className="panel stack">
        <b>إدارة المحل</b>
        <div className="flex wrap">
          <button onClick={() => go(1, { quality: "رصيد مجهول" })}>
            مراجعة الأرصدة
          </button>
          <button onClick={() => go(1, { quality: "سعر ناقص" })}>
            الأسعار الناقصة
          </button>
          <button onClick={() => go(1, { quality: "كود مكرر" })}>
            تكرار الكود
          </button>
        </div>
        <details hidden={!owner}>
          <summary>حسابات الموظفين</summary>
          {users.map((x) => (
            <p key={x.id}>
              {x.name} ·{" "}
              {x.role === "manager"
                ? "مدير"
                : x.role === "seller"
                  ? "بيع"
                  : "بحث"}{" "}
              <button
                onClick={() =>
                  confirm("تقفل الحساب؟") && save({ remove: x.id })
                }
              >
                إلغاء الصلاحية
              </button>
            </p>
          ))}
          <form
            className="grid"
            onSubmit={(e) => {
              e.preventDefault();
              save(Object.fromEntries(new FormData(e.target)));
              e.target.reset();
            }}
          >
            <input name="name" placeholder="اسم الموظف" required />
            <input
              type="password"
              name="password"
              required
              minLength={10}
              placeholder="كلمة مرور ١٠ حروف"
            />
            <select name="role">
              <option value="viewer">بحث</option>
              <option value="seller">بيع</option>
              <option value="manager">مدير عمليات</option>
            </select>
            <button className="green">إضافة موظف</button>
          </form>
          {err}
        </details>
      </div>
      {files.length > 0 && (
        <details className="panel" open>
          <summary>مراجعة فواتير الموبايل</summary>
          {files.map((f) => (
            <button
              key={f}
              onClick={() => order({ kind: "توريد", rows: [], received: f })}
            >
              مراجعة صورة {f.slice(0, 7)}
            </button>
          ))}
        </details>
      )}
    </>
  );
}
export function Alternatives({ api, refresh }) {
  const [groups, G] = useState([]),
    [chosen, S] = useState({});
  function load(more = false) {
    api("families?offset=" + (more ? groups.length : 0))
      .then((v) => G(more ? [...groups, ...v] : v))
      .catch((e) => alert(e.message));
  }
  useEffect(load, []);
  return (
    <details className="panel">
      <summary>بدائل محتملة • محتاجة تأكيد التوافق ({groups.length})</summary>
      <p>
        طابق العربية والموديل والمقاس بنفسك. الربط بيجمع حد النقص بس، وكل سعر
        ورصيد مستقل.
      </p>
      <button onClick={() => load(true)}>عرض مجموعات تانية</button>
      {groups.map((g) => (
        <details key={g[0].id}>
          <summary>
            {g[0].name} • {g.length} أنواع
          </summary>
          {g.map((x) => (
            <label key={x.id} style={{ display: "block" }}>
              <input
                type="checkbox"
                onChange={(e) => S({ ...chosen, [x.id]: e.target.checked })}
              />{" "}
              #{x.id} {x.code} {x.brand} {x.vehicle} {x.years} · الرصيد{" "}
              {x.qty ?? "؟"}
            </label>
          ))}
          <button
            onClick={async () => {
              const rows = g
                .filter((x) => chosen[x.id])
                .map(({ id, rev }) => ({ id, rev }));
              if (
                rows.length >= 2 &&
                confirm("اتأكدت إن " + rows.length + " أصناف بدائل لبعض؟")
              )
                try {
                  await api("families", { rows, confirm: true });
                  load();
                  refresh();
                } catch (e) {
                  alert(e.message);
                }
            }}
          >
            تأكيد البدائل المختارة
          </button>
        </details>
      ))}
    </details>
  );
}
// Queue saves per draft so a slower large encryption cannot overwrite a later edit.
const queues = new Map();
export function draftDB(key, value, material) {
  const job = (queues.get(key) || Promise.resolve())
    .catch(() => {})
    .then(async () => {
      if (value === null) return storedDraft(key, null);
      const raw = Uint8Array.from(material.match(/../g), (pair) =>
        parseInt(pair, 16),
      );
      const secret = await crypto.subtle.importKey(
        "raw",
        raw,
        "AES-GCM",
        false,
        ["encrypt", "decrypt"],
      );
      const additionalData = new TextEncoder().encode(key);
      async function seal(data) {
        const iv = crypto.getRandomValues(new Uint8Array(12));
        const ciphertext = await crypto.subtle.encrypt(
          { name: "AES-GCM", iv, additionalData },
          secret,
          new TextEncoder().encode(JSON.stringify(data)),
        );
        await storedDraft(key, { iv, ciphertext });
      }
      if (value !== undefined) return seal(value);
      const row = await storedDraft(key);
      if (!row) return;
      if (!row.ciphertext) {
        await seal(row);
        return row;
      }
      const bytes = await crypto.subtle.decrypt(
        { name: "AES-GCM", iv: row.iv, additionalData },
        secret,
        row.ciphertext,
      );
      return JSON.parse(new TextDecoder().decode(bytes));
    });
  queues.set(key, job);
  const release = () => {
    if (queues.get(key) === job) queues.delete(key);
  };
  job.then(release, release);
  return job;
}
function storedDraft(key, value) {
  return new Promise((ok, no) => {
    let r = indexedDB.open("malek-drafts", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("orders");
    r.onerror = no;
    r.onsuccess = () => {
      let db = r.result,
        t = db.transaction("orders", "readwrite"),
        s = t.objectStore("orders"),
        a =
          value === undefined
            ? s.get(key)
            : value === null
              ? s.delete(key)
              : s.put(value, key);
      t.oncomplete = () => {
        db.close();
        ok(a.result);
      };
      t.onabort = no;
    };
  });
}
