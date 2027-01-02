"""Bounded CSV/XLSX staging. No implicit stock reconciliation."""

from io import BytesIO, StringIO
from zipfile import ZipFile
from uuid import UUID, uuid4
import csv, hashlib, json, re
from fastapi import Request, HTTPException
from psycopg.types.json import Jsonb
from openpyxl import load_workbook
from defusedxml.ElementTree import fromstring
from backend.inventory.classification import norm, classify
from backend.domain.contracts import DIGITS, canonical_code
from .domain import Product, require, cents, Strict
from .store import branch, lock, one, event, permit
from typing import Literal

names = {
    "name": "اسم الصنف|اسم القطعة|الاسم|الصنف|name|item|description|part name",
    "code": "الكود|كود|رقم القطعة|code|sku|part no",
    "brand": "النوع|الماركة|brand",
    "qty": "الكمية|كمية|الرصيد|عدد|qty|quantity|stock",
    "price": "السعر|سعر البيع|بيع|price|sale price",
    "cost": "الشراء|سعر الشراء|شراء|cost",
    "category": "القسم|التصنيف|category",
    "vehicle": "السيارة|العربية|car|vehicle",
    "origin": "المنشأ|بلد المنشأ|origin",
    "model": "الموديل|model",
    "years": "السنة|year|years",
}
headers = {norm(a): k for k, v in names.items() for a in v.split("|")}


def sheets(raw):
    if raw.startswith(b"PK"):
        with ZipFile(BytesIO(raw)) as z:
            require(
                len(z.infolist()) < 300 and sum(f.file_size for f in z.infolist()) <= 40000000,
                "ملف كبير",
            )
            for path in z.namelist():
                require(not path.endswith(".bin"), "ملف غير مدعوم")
                if path.endswith(".xml"):
                    root = fromstring(z.read(path))
                    if path.startswith("xl/worksheets/"):
                        for node in root.iter():
                            if node.tag.endswith("}row"):
                                require(int(node.get("r", 0)) <= 50001)
                            if node.tag.endswith("}c"):
                                require(
                                    bool(re.fullmatch("[A-Z]{1,2}[0-9]{1,5}", node.get("r", "")))
                                )
        wb = load_workbook(BytesIO(raw), read_only=True, keep_links=False)
        try:
            for sheet in wb:
                sheet.reset_dimensions()

                def rows():
                    for cells in sheet.iter_rows():
                        require(len(cells) <= 100)
                        row = []
                        for c in cells:
                            require(c.data_type != "f", "حوّل المعادلات لقيم")
                            v = c.value
                            if type(v) == int and re.fullmatch("0{2,20}", c.number_format or ""):
                                v = str(v).zfill(len(c.number_format))
                            row.append(v)
                        yield row

                yield sheet.title, rows()
        finally:
            wb.close()
    else:
        text = raw.decode("utf-8-sig")
        require(chr(0) not in text)
        yield (
            "CSV",
            csv.reader(StringIO(text), delimiter=max(",;\t", key=text.splitlines()[0].count)),
        )


def parse(raw, mapping=None):
    out = []
    seen = {}
    for title, rows in sheets(raw):
        labels = next(rows, [])
        require(len(labels) <= 100)
        keys = [(mapping or {}).get(str(h), headers.get(norm(h))) for h in labels]
        fields = [k for k in keys if k]
        require(
            "name" in keys and len(set(fields)) == len(fields) and set(fields) <= names.keys(),
            "حدد عمود اسم واحد وعناوين غير مكررة",
        )
        for n, row in enumerate(rows, 2):
            require(len(out) < 50000 and len(row) <= 100, "الحد ٥٠ ألف صف و١٠٠ عمود")
            if not any(v is not None and str(v).strip() for v in row):
                continue
            d = {
                k: str(v).strip()
                for k, v in zip(keys, row)
                if k and v is not None and str(v).strip()
            }
            entry = dict(source=f"{title} / {n}", status="ready", raw=d)
            out.append(entry)
            try:
                qty = d.get("qty", "").translate(DIGITS)
                if qty and not qty.isdigit():
                    raise ValueError()
                if any(len(v) > 180 for v in d.values()):
                    raise ValueError()
                p = Product(
                    **{
                        k: v
                        for k, v in d.items()
                        if k in ("code", "name", "brand", "category", "price", "cost")
                    },
                    qty=int(qty) if qty else None,
                    attrs={k: d[k] for k in ("origin", "vehicle", "model", "years") if k in d},
                )
                cents(p.price)
                cents(p.cost)
                if not p.category:
                    x = {"name": p.name}
                    classify(x)
                    p.category = x["cat"]
                    entry["suggested"] = True
                entry["item"] = p.model_dump()
                key = (
                    ("code", canonical_code(p.code))
                    if p.code
                    else ("name", norm(p.name), norm(p.brand))
                )
                if not key[1]:
                    raise ValueError()
                if key in seen:
                    prev = seen[key]
                    if prev["status"] != "conflict" and prev["item"] == entry["item"]:
                        entry["status"] = "duplicate"
                    else:
                        prev["status"] = entry["status"] = "conflict"
                else:
                    seen[key] = entry
            except (ValueError, HTTPException):
                entry["status"] = "invalid"
    require(out, "ملف فارغ")
    return out


class Approval(Strict):
    branch: UUID
    confirm: Literal[True]
    skip: list[int] = []
    include: list[int] = []
    categories: dict[int, str] = {}


def summary(i, rows, start=0):
    from collections import Counter

    return dict(
        id=i,
        counts=dict(Counter(x["status"] for x in rows)),
        total=len(rows),
        rows=rows[start : start + 100],
        offset=start,
    )


def routes(api, user):
    @api.get("/v1/imports")
    def pending(r: Request):
        with user(r) as (c, u):
            permit(u, "owner", "manager")
            return c.execute(
                "select id,created,jsonb_array_length(rows) as total from imports where actor=%s and approved is null order by created desc limit 10",
                (u["id"],),
            ).fetchall()

    @api.post("/v1/preview")
    async def preview(r: Request, mapping: str = "{}"):
        raw = await r.body()
        from starlette.concurrency import run_in_threadpool

        def work():
            with user(r) as (c, u):
                permit(u, "owner", "manager")
                h = hashlib.sha256(raw + mapping.encode()).hexdigest()
                existing = one(c, "select * from imports where actor=%s and hash=%s", u["id"], h)
                if existing:
                    require(not existing["approved"], "تم اعتماد الملف بالفعل", 409)
                    return summary(existing["id"], existing["rows"])
                try:
                    rows = parse(raw, json.loads(mapping))
                except HTTPException:
                    raise
                except Exception:
                    raise HTTPException(422, "تعذرت قراءة الملف")
                known = {
                    canonical_code(x["code"]) if x["code"] else (norm(x["name"]), norm(x["brand"]))
                    for x in c.execute("select code,name,brand from products")
                }
                for x in rows:
                    if x["status"] == "ready":
                        p = x["item"]
                        if (
                            canonical_code(p["code"])
                            if p["code"]
                            else (norm(p["name"]), norm(p["brand"]))
                        ) in known:
                            x["status"] = "existing"
                from .models import suggest

                learned = {
                    r["label"]: r["category"]
                    for r in c.execute("select label,category from category_feedback")
                }
                for row in rows:
                    if row.get("suggested"):
                        learned_category = learned.get(norm(row["item"]["name"]))
                        if learned_category:
                            row["item"]["category"] = learned_category
                            row["suggested"] = "shop"
                suggest(rows)
                i = uuid4()
                c.execute(
                    "insert into imports(shop,id,actor,hash,rows) values(%s,%s,%s,%s,%s)",
                    (u["shop"], i, u["id"], h, Jsonb(rows)),
                )
                return summary(i, rows)

        return await run_in_threadpool(work)

    @api.get("/v1/imports/{i}")
    def read(r: Request, i: UUID, start: int = 0):
        with user(r) as (c, u):
            permit(u, "owner", "manager")
            row = one(c, "select rows from imports where id=%s and actor=%s", i, u["id"])
            require(row and start >= 0, "المعاينة غير متاحة", 404)
            return summary(i, row["rows"], start)

    @api.post("/v1/imports/{i}")
    def approve(r: Request, i: UUID, x: Approval):
        with user(r) as (c, u):
            permit(u, "owner", "manager")
            lock(c, u)
            branch(c, x.branch)
            job = one(c, "select * from imports where id=%s and actor=%s", i, u["id"])
            require(job, "المعاينة غير متاحة", 404)
            if job["approved"]:
                old = one(c, "select * from events where command=%s", job["approved"])
                require(old["digest"] == x.model_dump_json(), "تغير الاعتماد", 409)
                return old
            skip, include = set(x.skip), set(x.include)
            chosen = [
                (j, a)
                for j, a in enumerate(job["rows"])
                if (a["status"] == "ready" and j not in skip)
                or (a["status"] == "conflict" and j in include)
            ]
            require(chosen, "مفيش صفوف صالحة")
            known = {
                canonical_code(a["code"]) if a["code"] else (norm(a["name"]), norm(a["brand"]))
                for a in c.execute("select code,name,brand from products")
            }
            products = []
            balances = []
            for j, a in chosen:
                p = Product(**a["item"])
                if j in x.categories:
                    p.category = x.categories[j].strip()
                    require(0 < len(p.category) <= 80, "راجع القسم")
                    if norm(p.name):
                        c.execute(
                            "insert into category_feedback(shop,label,category) values(%s,%s,%s) on conflict(shop,label) do update set category=excluded.category",
                            (u["shop"], norm(p.name), p.category),
                        )
                k = canonical_code(p.code) if p.code else (norm(p.name), norm(p.brand))
                require(k not in known, "تعارض مع صنف موجود أو اختيار متكرر", 409)
                known.add(k)
                pid = uuid4()
                products.append(
                    (
                        u["shop"],
                        pid,
                        p.code,
                        p.name,
                        p.category,
                        p.brand,
                        cents(p.price),
                        cents(p.cost),
                        Jsonb(dict(p.attrs, source=a["source"], job=str(i))),
                    )
                )
                balances.append((u["shop"], x.branch, pid, p.qty))
            with c.cursor() as cur:
                cur.executemany(
                    "insert into products(shop,id,code,name,category,brand,price,cost,attrs) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    products,
                )
                cur.executemany(
                    "insert into balances(shop,branch,product,qty) values (%s,%s,%s,%s)", balances
                )
            c.execute(
                "insert into balances(shop,branch,product,qty) select p.shop,b.id,p.id,0 from products p join branches b on p.shop=b.shop where p.attrs->>'job'=%s and b.id<>%s",
                (str(i), x.branch),
            )
            c.execute("update imports set approved=%s where id=%s", (i, i))
            return event(
                c,
                u,
                i,
                x.model_dump_json(),
                "import",
                dict(branch=str(x.branch), count=len(chosen), resnapshot=True),
            )
