"""Read-only catalogue tools, local inference and Cairo reporting."""

import re, shutil, subprocess, io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from uuid import UUID
from fastapi import Request, HTTPException
from rapidfuzz import fuzz
from psycopg.types.json import Jsonb
from backend.inventory.classification import norm
from backend.domain.contracts import canonical_code
from .store import permit, branch, one
from .domain import Chat, require
from PIL import Image

from .models import local_query
from backend.ai.followups import COUNTS, available_only, split_exclusions, numbers


def part_word(w):
    w = w.removeprefix("ال") if len(w) > 4 else w
    return {"قدام": "امامي", "ورا": "خلفي", "خلف": "خلفي", "هوا": "هواء"}.get(w, w)


def match_word(w, terms):
    if part_word(w) in terms:
        return True
    # Egyptian speech often attaches a preposition to the vehicle.
    return any(
        w.startswith(prefix) and len(w) - len(prefix) >= 3 and part_word(w[len(prefix) :]) in terms
        for prefix in ("لل", "بال", "ل")
    )


def routes(api, user):
    @api.get("/v1/summary")
    def overview(r: Request, b: UUID):
        with user(r) as (c, u):
            permit(u, "manager", "owner")
            branch(c, b)
            rows = c.execute(
                "select p.id,p.name,p.price,a.qty from products p join balances a on (a.shop,a.product)=(p.shop,p.id) where a.branch=%s",
                (b,),
            ).fetchall()
            now = datetime.now(ZoneInfo("Africa/Cairo")).date()
            days = {str(now - timedelta(days=i)): 0 for i in range(6, -1, -1)}
            sold = {}
            recent = set()
            suppliers = {}
            sales = margin = 0
            missing = False
            for e in c.execute(
                "select kind,payload,coalesce(nullif(payload->>'occurred_at','')::timestamptz,posted) at time zone 'Africa/Cairo' as at from events where payload->>'branch'=%s and kind in ('sale','purchase','return')",
                (str(b),),
            ):
                p = e["payload"]
                age = (now - e["at"].date()).days
                if e["kind"] == "purchase":
                    suppliers[p["supplier"]] = suppliers.get(p["supplier"], 0) + p["total"]
                    continue
                sign = 1 if e["kind"] == "sale" else -1
                if not age:
                    sales += sign * p["total"]
                if sign == 1 and 0 <= age < 7:
                    days[str(e["at"].date())] += p["total"]
                for line in p["lines"]:
                    pid = line["product"]
                    if 0 <= age < 90 and sign == 1:
                        recent.add(pid)
                    if 0 <= age < 28:
                        sold[pid] = sold.get(pid, 0) + sign * line["qty"]
                    if not age:
                        if line["cost"] is None:
                            missing = True
                        else:
                            margin += sign * (line["price"] - line["cost"]) * line["qty"]
            reorder = []
            for x in rows:
                if x["qty"] is not None:
                    need = (sold.get(str(x["id"]), 0) + 3) // 4 - x["qty"]
                    if need > 0:
                        reorder.append(dict(id=x["id"], name=x["name"], need=need))
            return dict(
                count=len(rows),
                unknown=sum(x["qty"] is None for x in rows),
                empty=sum(x["qty"] == 0 for x in rows),
                unpriced=sum(not x["price"] for x in rows),
                inactive=sum(str(x["id"]) not in recent and bool(x["qty"]) for x in rows),
                sales=sales,
                margin=margin,
                missing=missing,
                days=[dict(day=k, sales=v) for k, v in days.items()],
                reorder=sorted(reorder, key=lambda x: -x["need"])[:20],
                suppliers=[dict(name=k, total=v) for k, v in suppliers.items()],
            )

    @api.post("/v1/ask")
    def ask(r: Request, x: Chat):
        with user(r) as (c, u):
            branch(c, x.branch)
            msg = norm(x.text)
            if re.search(
                r"\b(بيع|بيعلي|زود|اخصم|احذف|عدل|اشتري|خصم|رجع|رجعلي|ارجع|sell|delete)\b", msg
            ):
                return dict(answer="للتنفيذ افتح الصنف وراجع الحركة قبل التأكيد. لم يتغير المخزون.")
            prev = one(
                c,
                "select ids from memory where actor=%s and thread=%s and updated>now()-interval '30 minutes'",
                u["id"],
                x.thread,
            )
            last = (prev or {}).get("ids", {})
            ids = last.get("items", []) if last.get("branch") == str(x.branch) else []
            words = COUNTS
            count = numbers(msg)
            available = available_only(msg) or bool(
                re.search(r"\b(?:المتاح|المتوفر|available)\b", msg)
            )
            if available:
                msg = re.sub(
                    r"\b(?:شيل|سيب|بلاش|من غير|مش عايز|استبعد|ماعدا|متجيبليش) (?:اللي )?(?:خلص\w*|نفد|نافد|النافد|رصيده صفر|مش موجود)\b",
                    " ",
                    msg,
                )
            msg, excluded = split_exclusions(msg)
            price = bool(re.search("بكام|بكم|تكلف|سعر|اجمالي|تمن|حساب|يعملوا كام|price|total", msg))
            stop = "طب دلوقتي النهارده يعملوا يا معلم لو سمحت ممكن تقولي لسه فاضل صناعه هل عندك عندنا فيه في من اللي عايز محتاج بكام بكم سعر تمن سعره تمنه المتاح المتوفر هو هي ده دول منه منها من نفس القطعه لو اخدت الاجمالي هيتكلفوا كام شيل مش موجود سيب خلص خلصان بس الموجود كود القطع قطع فقط بلاش price of the total available stock".split()
            words_in_query = [w for w in msg.split() if w not in stop]
            literal = " ".join(words_in_query)
            tokens = [
                w
                for w in words_in_query
                if w.removeprefix("ال") not in words and not (price and w.isdigit() and len(w) < 4)
            ]
            q = " ".join(tokens)
            rows = c.execute(
                """select p.id,p.name,p.code,p.price,p.brand,p.category,p.attrs->>'alias' as alias,p.attrs->>'origin' as origin,p.attrs->>'vehicle' as vehicle,p.attrs->>'model' as model,p.attrs->>'years' as years,b.qty from products p join balances b on (b.shop,b.product)=(p.shop,p.id) where b.branch=%s""",
                (x.branch,),
            ).fetchall()

            def identity(p):
                return norm(
                    " ".join(
                        str(p[k] or "")
                        for k in (
                            "code",
                            "name",
                            "alias",
                            "brand",
                            "category",
                            "origin",
                            "vehicle",
                            "model",
                            "years",
                        )
                    )
                )

            if excluded:
                forbidden = {part_word(v) for v in excluded.split()}
                rows = [
                    p
                    for p in rows
                    if not forbidden.intersection(part_word(v) for v in identity(p).split())
                ]

            # A short numeric SKU or a hyphenated SKU must never become an order quantity.
            code = canonical_code(literal)
            exact = {p["id"] for p in rows if code and canonical_code(p["code"]) == code}
            if exact:
                count = []
                q = literal

            def score(p):
                if x.selected:
                    return 200 if p["id"] == x.selected else 0
                if exact:
                    return 200 if p["id"] in exact else 0
                if not q:
                    return 120 if str(p["id"]) in ids else 0
                if norm(p["code"]) == q:
                    return 200
                s = identity(p)
                terms = {part_word(w) for w in s.split()}
                if all(match_word(w, terms) for w in q.split()):
                    return 110
                return fuzz.WRatio(s, q) if not any(z.isdigit() for z in q) else 0

            hits = sorted(
                [(score(p), p) for p in rows if not available or (p["qty"] or 0) > 0],
                key=lambda a: -a[0],
            )
            assisted = False
            if (
                q
                and not (excluded or x.selected or exact or any(ch.isdigit() for ch in q))
                and (not hits or hits[0][0] < 110)
            ):
                extracted = norm(local_query(x.text))
                if extracted and extracted != q:
                    q = extracted
                    # Extraction may have dropped a vehicle or position. Never use these
                    # suggestions as confirmed context, a selection or a quantity quote.
                    suggestions = sorted(
                        [
                            (min(99, score(p)), p)
                            for p in rows
                            if not available or (p["qty"] or 0) > 0
                        ],
                        key=lambda a: -a[0],
                    )
                    if (
                        suggestions
                        and suggestions[0][0] >= 80
                        and (not hits or suggestions[0][0] > hits[0][0])
                    ):
                        hits = suggestions
                        assisted = True
            hits = [(v, p) for v, p in hits if v >= max(80, hits[0][0] - 5)][:10]
            reply = []
            for v, p in hits:
                stock = "رصيد مجهول" if p["qty"] is None else f"المتاح {p['qty']}"
                price_text = f"{p['price'] / 100:.2f} جنيه" if p["price"] else "السعر غير مسجل"
                if (
                    price
                    and len(count) == 1
                    and len(hits) == 1
                    and p["price"]
                    and v >= 110
                    and not re.search(r"\d[.,٫]\d", x.text)
                ):
                    price_text += f" × {count[0]} = {count[0] * p['price'] / 100:.2f} جنيه"
                reply.append(
                    ("اقتراح قريب • " if v < 110 else "")
                    + f"{p['name']} {p['code']} • {stock} • {price_text}"
                )
            memory = dict(branch=str(x.branch), items=[str(p["id"]) for v, p in hits if v >= 110])
            c.execute(
                "insert into memory(shop,actor,thread,ids) values(%s,%s,%s,%s) on conflict(shop,actor,thread) do update set ids=excluded.ids,updated=now()",
                (u["shop"], u["id"], x.thread, Jsonb(memory)),
            )
            return dict(
                answer="\n".join(reply) or "مفيش تطابق مؤكد. اكتب اسم القطعة أو الكود.",
                source="catalogue",
                route="local_suggestion" if assisted else "catalogue",
                ids=memory["items"],
            )

    @api.post("/v1/ocr")
    async def scan(r: Request):
        from starlette.concurrency import run_in_threadpool

        raw = await r.body()

        def work():
            with user(r) as (c, u):
                permit(u, "owner", "manager")
            require(shutil.which("tesseract"), "قارئ الصور غير متاح", 503)
            try:
                with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"]) as im:
                    require(im.width * im.height <= 12000000, "الصورة كبيرة")
                    im.verify()
                result = subprocess.run(
                    ["tesseract", "stdin", "stdout", "-l", "ara+eng", "--psm", "11"],
                    input=raw,
                    capture_output=True,
                    timeout=25,
                    check=True,
                )
                return dict(draft=result.stdout.decode()[:16000], review=True)
            except (OSError, subprocess.SubprocessError, ValueError, Image.DecompressionBombError):
                raise HTTPException(422, "تعذرت القراءة")

        return await run_in_threadpool(work)
