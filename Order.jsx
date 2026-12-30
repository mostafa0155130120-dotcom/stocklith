import {draftDB,dateLabel} from './Tools31'
import React, { useState, useEffect } from "react";

import {
  Camera,
  Plus,
  Trash2,
  ArrowLeftRight,
  Check,
  ShoppingCart,
} from "lucide-react";
const money = (n) =>
  n==null||n===""?"غير مسجل":Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " ج";
const label = (x) =>
  [x.name, x.brand, x.code, "#" + x.id].filter(Boolean).join(" · ");
const empty = () => ({ qty: "", name: "", cost: "", choices: [] });

function Line({r,pos,set,remove,kind,api,origin}){
  const [q, Q] = useState("");
  const [matches, M] = useState([]);
  const invoice = kind === "توريد";
  useEffect(() => {
    let active = true;
    const t = setTimeout(async () => {
      if (q.trim()) {
const v=await api("search",{q,limit:8,origin});if(active)M(v.items.concat((v.suggestions||[]).slice(0,3)))
      }
    }, 240);
    return () => {
      active = false;
      clearTimeout(t);
    };
},[q,origin]);
  const x = r.item;
const options=q?matches:(r.choices||[]).filter(x=>!origin||!x.country||x.country===origin)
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
      {kind==="بيع"&&x&&<strong>الوحدة {money(x.price)} • الإجمالي {r.qty&&x.price?money(r.qty*x.price):"راجع العدد والسعر"}</strong>}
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
{a.duplicateCode?" • الكود مكرر، راجع الوصف والعربية ":a.codeConflict&&" • الكود مختلف "}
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
{op==="جرد"?"الفعلي • الفرق "+(x?.qty==null?"؟":Number(r.qty)-x.qty):"الكمية • "+op}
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
  const [pages, setPages] = useState([]),
    [archive, setArchive] = useState(null),
    [progress, setProgress] = useState(""),
    [zoom, Z] = useState(false);
  const invoice = kind === "توريد";
const [phoneNote,note]=useState("");const [origin,setOrigin]=useState(""),[failed,setFailed]=useState([])
const control=React.useRef(null),dk='transaction32:'+info.draftId
useEffect(()=>{if(rows.length||pages.length)draftDB(dk,{kind,rows,head,pages,failed}).catch(()=>E("مساحة المسودة مش كفاية"))},[rows,kind,head,pages,failed])
useEffect(()=>{
let active=true
;(async()=>{
 const v=await draftDB(dk)
 if(!active)return
 if(initial.received){const draft=await api("draft/"+initial.received);note(draft.notes);const f=await fetch('/api/received/'+initial.received);if(!f.ok)throw Error('الصورة مش متاحة');const blob=await f.blob();read([new File([blob],'supplier.jpg',{type:'image/jpeg'})]);return}
 if(v&&!rows.length&&confirm('تكمل مسودة '+v.kind+' المحفوظة؟')){K(v.kind);R(v.rows);H(v.head);setPages(v.pages);P(v.pages[0]||'');setFailed(v.failed||[])}
})().catch(e=>E(e.message));return()=>{active=false;control.current?.abort()}
},[])
async function analyze(images,indices,deep=false,fresh=false){
 const next=fresh?[]:[...rows],problems=[],meta=fresh?{}:{...head},bad=fresh?[]:failed.filter(i=>!indices.includes(i))
 control.current=new AbortController()
 for(const i of indices){
  if(control.current.signal.aborted){bad.push(i);continue}
  setProgress('صفحة '+(i+1)+' من '+images.length+' • '+(deep?'مراجعة الرؤية':'قراءة الأعمدة والمطابقة'))
  try{
    const res=await fetch('/api/invoice',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({photo:images[i],deep}),signal:control.current.signal})
    const d=await res.json()
    if(!res.ok)throw Error(d.detail)
    if(d.duplicate)meta.duplicate=true
    if(d.number&&meta.number&&d.number!==meta.number)problems.push('رقم الفاتورة مختلف بين الصفحات')
    for(const k of ['number','date','discount','supplier','tax','total'])if(d[k]&&!meta[k])meta[k]=d[k]
    problems.push(...(d.issues||[]))
    if(!d.lines.length){if(!next.some(r=>r.page===i))bad.push(i);continue}
    if(next.some(r=>r.page===i)){
      if(!confirm('قراءة جديدة للصفحة '+(i+1)+' هتستبدل بنودها وتعديلاتها. تستبدلها؟'))continue
      for(let j=next.length-1;j>=0;j--)if(next[j].page===i)next.splice(j,1)
    }
    for(const row of d.lines)next.push({...row,page:i})
    R([...next]);H({...meta})
  }catch(err){if(!next.some(r=>r.page===i))bad.push(i);problems.push('صفحة '+(i+1)+' • '+(err.name==='AbortError'?'وقفت القراءة':err.message))}
 }
 setFailed(bad);E(problems.join(' • '));setProgress('')
}

  const [findBill, find] = useState(""),
    [delta, deltaSet] = useState(0);
  const [percent, percentSet] = useState(0);
  const total = rows.reduce(
    (a, r) => a + Number(r.qty) * (invoice ? r.cost : r.item?.price || 0),
    0,
  );
  useEffect(() => {
    function add(ev) {
      if (ev.key === "F2" && !preview && !busy && !archive) {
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
  }, [preview, busy, archive]);
  function reset(k) {
draftDB(dk,null);setFailed([]);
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
      const photos=[]
      for(let file of chosen){
        setProgress('بجهز الصورة '+(photos.length+1))
        if(!file.name.toLowerCase().endsWith('.pdf')&&(file.size>3500000||/hei[cf]/i.test(file.type+file.name))){
          try{const img=await createImageBitmap(file),ratio=Math.min(1,2450/Math.max(img.width,img.height)),c=document.createElement('canvas');c.width=img.width*ratio;c.height=img.height*ratio;c.getContext('2d').drawImage(img,0,0,c.width,c.height);img.close();file=await new Promise(ok=>c.toBlob(ok,'image/jpeg',.94))}catch{}
        }
        const response=await fetch('/api/pages',{method:'POST',body:file})
        const rendered=await response.json();if(!response.ok)throw Error(rendered.detail)
        photos.push(...rendered)
        if(photos.length>12)throw Error('الحد ١٢ صفحة')
        setPages([...photos]);P(photos[0]);setFailed(photos.map((_,i)=>i))
      }
      if(!photos.length)return
      R([]);H({})
      await analyze(photos,photos.map((_,i)=>i),false,true);});

  }
  const unresolved=pages.map((_,i)=>i).filter(i=>!head.excluded?.[i]&&(failed.includes(i)||!rows.some(r=>r.page===i)))
  function prepare() {
    if(invoice&&unresolved.length)return E("راجع كل الصفحات قبل التأكيد")
    run(async () => {
      const lines = rows.map((r) => ({
        id: r.item?.id,
        rev: r.item?.rev,
        qty: r.qty === "" ? null : Number(r.qty),
        price: Number(r.price),
        cost: Number(r.cost),
        reviewed: r.reviewed,page:r.page,
        supplierText: r.code || r.name,
        op: r.op,
      }));
      V(
        await api("prepare", {
          kind,
          lines,
sale:head.sale,reason:head.reason,tax:head.tax,
          supplier: head.supplier,
          number: head.number,
          date: head.date,
          discount: head.discount,
          digest: head.digest,
          pages,pageReviews:pages.map((_,i)=>head.excluded?.[i]?{state:"empty",reason:head.excluded[i]}:{state:"reviewed",count:rows.filter(r=>r.page===i).length}),
          declared: head.total,
          adjustment: head.adjustment,
        }),
      );
    });
  }
  function commit() {
    run(async () => {
      const payload={ticket:preview.ticket}
      let result
      try {result=await api("commit",payload)}
      catch(err){
        result=await api("receipt",payload)
        if(!result.count)throw err
      }
      reset(kind);
      await refresh();
      notify("اتسجلت العملية • " + result.count + " بند");
    });
  }
  return (
    <div className="stack">
<div className="switch31"><select aria-label="فلتر بلد المنشأ" value={origin} onChange={e=>setOrigin(e.target.value)}><option value="">كل المناشئ</option>{info.origin.map(x=><option key={x}>{x}</option>)}</select>
{(info.role==="seller"?["بيع"]:["توريد","بيع","مرتجع","جرد","أسعار"]).map((k)=>(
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
["discount","الخصم للمراجعة"],["tax","الضريبة للمراجعة"],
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
{progress||'جاري التنفيذ'} {control.current&&<button onClick={()=>control.current.abort()}>إيقاف القراءة</button>}
        </b>
      )}
{kind==='مرتجع'&&<div className="panel flex wrap"><input type="number" placeholder="رقم حركة البيع من السجل" value={head.sale||''} onChange={e=>H({...head,sale:e.target.value})}/><input placeholder="أو سبب استثنائي واضح" value={head.reason||''} onChange={e=>H({...head,reason:e.target.value})}/></div>}
{invoice&&!preview&&<div className="flex wrap"><b>{rows.length?'تمت مراجعة '+rows.filter(x=>x.reviewed).length+' من '+rows.length+' • المتبقي '+rows.filter(x=>!x.reviewed).length:'صوّر الفاتورة أو ضيف البنود يدوي'}</b>{unresolved.map(i=><button key={i} disabled={busy} onClick={()=>{P(pages[i]);if(rows.some(r=>r.page===i))return;const reason=prompt("استبعاد صفحة "+(i+1)+" بدون بنود بعد مراجعتها • اكتب السبب");if(reason?.trim().length>=8){H({...head,excluded:{...head.excluded,[i]:reason}});setFailed(failed.filter(n=>n!==i))}}}>صفحة {i+1} غير محسومة • راجعها</button>)}{failed.length>0&&<button disabled={busy} onClick={()=>run(()=>analyze(pages,failed))}>إعادة الصفحات المتوقفة ({failed.length})</button>}{pages.length>0&&<button disabled={busy} onClick={()=>confirm('استبدال قراءة الصفحة الحالية بمراجعة أبطأ؟')&&run(()=>analyze(pages,[pages.indexOf(photo)],true))}>مراجعة الصفحة بالرؤية</button>}</div>}
      {invoice&&phoneNote&&<p style={{whiteSpace:"pre-wrap"}}>مسودة الموبايل • {phoneNote}</p>}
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
        <div className="stack">
          {preview ? (
            <div className="panel stack">
              <h2>
                تأكيد {kind} {head.number} {head.supplier}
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
                </p>
              ))}
              {["توريد", "بيع","مرتجع"].includes(kind) && (<>
                {preview.future&&<strong>تنبيه • تاريخ المستند في المستقبل</strong>}
                {preview.pageReviews?.map((x,i)=><p key={i}>صفحة {i+1} • {x.reason||x.count+" بند تمت مراجعتهم"}</p>)}
                <b>الإجمالي {money(preview.total)}</b></>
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
                    if (rows.length === 1)
draftDB(dk,null);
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
                <button disabled={busy} onClick={() => R([...rows, {...empty(),page:pages.indexOf(photo)}])}>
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
                    head.duplicate ||
                    (invoice && (unresolved.length>0 || rows.some((r) => !r.reviewed)))
                  }
                  className="green"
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
