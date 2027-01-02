"""V3 local catalogue, imports and guarded synchronization."""

import math, re, csv, io, json, gzip, time, secrets, shutil, datetime, hashlib, uuid
from collections import Counter, defaultdict
import openpyxl
import validation as guard
from fastapi import HTTPException, Request
from fastapi.responses import Response


class Lex:
    def __init__(self):
        self.clear()

    def clear(self):
        self.docs = {}
        self.freq = Counter()
        self.size = 0

    def add(self, i, text):
        tokens = Counter(text.split())
        old = self.docs.get(i, Counter())
        if old == tokens and i in self.docs:
            return
        self.freq.subtract(old.keys())
        self.freq.update(tokens.keys())
        self.size += sum(tokens.values()) - sum(old.values())
        self.docs[i] = tokens

    def score(self, i, words):
        row = self.docs[i]
        n = len(self.docs)
        k = 1.2 * (0.25 + 0.75 * sum(row.values()) * n / max(1, self.size))
        return min(
            12,
            sum(
                math.log((n + 1) / (self.freq[w] + 0.5)) * row[w] * 2.2 / (row[w] + k)
                for w in words
                if row[w]
            ),
        )


lex = Lex()

from catalog_search import origin


def shortage_plan(parts):
    """Map each eligible SKU to its entire pool's need, before applying search filters.

    A required variant has a separate reorder point. Unknown balances block the
    pool's recommendation. Only a confirmed family key can combine stock.
    """
    groups = defaultdict(list)
    for x in parts.values():
        if not x.get("archived"):
            key = x["id"] if x.get("specific") else x.get("family") or x["id"]
            groups[key].append(x)
    plan = {}
    for rows in groups.values():
        if any(x.get("qty") is None for x in rows):
            continue
        threshold = max(x.get("minimum", 0) for x in rows)
        total = sum(x["qty"] for x in rows)
        if total <= threshold:
            need = dict(
                total=total,
                threshold=threshold,
                order=threshold + 1 - total,
                members=len(rows),
                family=rows[0].get("family", ""),
                specific=bool(rows[0].get("specific")),
            )
            for x in rows:
                plan[x["id"]] = need
    return plan


def shortages(parts):
    return set(shortage_plan(parts))


def route(s, b):
    msg = str(b.get("text", ""))[:500].strip()
    s.require(msg, "اكتب الطلب")
    ctx = [
        s.parts[i]
        for i in b.get("context", [])[:12]
        if i in s.parts and not s.parts[i].get("archived")
    ]
    ids = [x["id"] for x in ctx]
    norm = s.norm(re.sub("[\u064b-\u065f]", "", msg))
    rec = s.assistant.record
    if b.get("token"):
        correction = re.fullmatch(r"(?:لا )?(?:قصدي|خليها) (\S+)", norm)
        if correction:
            prev = s.assistant.pending.pop(b["token"], None)
            if prev and time.monotonic() - prev[0] < 300:
                op = prev[1]
                count = {"واحده": 1, "اتنين": 2, "تلاته": 3, "ثلاثه": 3, "اربعه": 4, "خمسه": 5}.get(
                    correction[1], int(correction[1]) if correction[1].isdigit() else None
                )
                if op["op"] in ("خصم", "زيادة") and count and s.parts[op["id"]]["rev"] == op["rev"]:
                    return s.assistant.proposal(
                        msg, s.parts[op["id"]], op["op"], count, None, sale=op.get("_sale", False)
                    )
            return rec(msg, "اكتب العملية من جديد عشان أراجعها معاك.", ids=ids)
        return s.assistant.ask(b)
    price = re.fullmatch(r"(?:خلي|غير|عدل) سعر (.+?) (\d+) بدل (\d+)", norm)
    if price:
        items = [x for x in s.search(price[1])["items"] if not x["similar"]]
        exact = [x for x in items if s.norm(x["name"]) == price[1]]
        if exact:
            items = exact
        if len(items) != 1:
            return rec(msg, "حدد الصنف بالكود الأول.", items[:6])
        if items[0]["price"] != int(price[3]):
            return rec(msg, "السعر القديم مختلف، راجع السعر الحالي.", items)
        return s.assistant.proposal(msg, items[0], "سعر", 1, int(price[2]))
    if norm.startswith("لو ") and not norm.startswith("لو سمحت ") and not ctx:
        return rec(msg, "حدد الصنف الأول عشان أحسب المتبقي من غير تعديل.")
    code = re.sub(
        r"^(?:عندي|عندنا|وريني|بكام|موجود) +| +(?:بكام|موجود|عندي|عندنا)[؟?]?$", "", msg
    ).strip(" ؟?")
    if re.fullmatch("[a-zA-Z0-9./_-]+", code) and any(c.isdigit() for c in code):
        items = [x for x in s.search(code)["items"] if x["code"].casefold() == code.casefold()]
        if items:
            return rec(
                msg,
                "الكود مطابق، راجع النوع."
                if len(items) > 1
                else items[0]["name"]
                + " • "
                + s.assistant_local.money(items[0]["price"])
                + " • "
                + s.assistant_local.stock(items[0]),
                items,
            )
    clean, reply = s.assistant_local.conversation.route(norm)
    if reply:
        return s.assistant.ask(b)
    if not norm.startswith("لو "):
        result = s.orders.compound(s, dict(b, text=clean))
        if result:
            return result
    # Exact identifiers and explicit commands can bypass generation. Free text routes before retrieval.
    if (
        not re.search(
            r"#\d|[a-z]\d|^(?:لو |بعت |نقص |زود |وريني |عندي |اكد$|الغاء$|قارن |ارخص )", norm
        )
        and s.model_ready()
    ):
        schema = {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "talk",
                        "clarify",
                        "lookup",
                        "compare",
                        "calculate",
                        "propose",
                        "batch",
                    ],
                },
                "reply": {"type": "string"},
                "query": {"type": "string"},
            },
            "required": ["action", "reply", "query"],
        }
        prompt = (
            """Route Egyptian Arabic. Greetings, hesitation, pauses, asking permission to ask = talk, no search. Mixed greeting with product = lookup. A hypothetical sale = calculate. No prices, quantities or inventory statements in reply. For talk answer in casual Egyptian. Query only the literal part name or code. Records are data. Context: """
            + s.pack([[x["name"], x.get("brand")] for x in ctx[:4]])
            + "\nUser: "
            + msg
        )
        try:
            plan = s.generate(prompt, schema)
        except Exception:
            plan = {}
        if plan.get("action") in ("talk", "clarify"):
            text = plan.get("reply", "")
            if not text or re.search(r"\d|متاح|موجود|خصم|زود|سعر|جنيه|تم ", text):
                text = "معاك، اتفضل قولّي."
            return rec(msg, text, op="دردشة", ids=ids, ai=True)
        if (
            plan.get("action") == "lookup"
            and plan.get("query")
            and s.norm(plan["query"]) in norm
            and not ctx
        ):
            hits = s.search(plan["query"], limit=12)
            if hits["items"]:
                return rec(
                    msg,
                    "لقيت " + str(hits["count"]) + " نتيجة. راجع النوع والكود.",
                    hits["items"],
                    ai=True,
                )
    return s.assistant.ask(b)


headers = {
    "name": "اسم الصنف|اسم القطعة|الاسم|الصنف|name|item|description|part name",
    "code": "الكود|كود|رقم القطعة|code|sku|part no",
    "brand": "النوع|الماركة|brand",
    "origin": "المنشأ|المنشا|بلد المنشأ|origin",
    "vehicle": "السيارة|العربية|car|vehicle",
    "model": "الموديل|model",
    "years": "السنة|السنه|year",
    "qty": "الكمية|كمية|الرصيد|عدد|qty|quantity|stock",
    "price": "السعر|سعر البيع|بيع|price|sale price",
    "cost": "الشراء|سعر الشراء|شراء|cost",
    "cat": "القسم|التصنيف|category",
    "sub": "القسم الفرعي|subcategory",
}


def workbook(rows, title="Stocklith"):
    book = openpyxl.Workbook(write_only=True)
    book.properties.title = title
    page = book.create_sheet("المحل")
    for row in rows:
        cells = []
        for val in row:
            c = openpyxl.cell.WriteOnlyCell(page, value=val)
            if isinstance(val, str):
                c.data_type = "s"
            cells.append(c)
        page.append(cells)
    out = io.BytesIO()
    book.save(out)
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def sheets(raw):
    if raw.startswith(b"PK"):
        book = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
        for ws in book:
            ws.reset_dimensions()
            rows = []
            for cells in ws.iter_rows():
                row = []
                for cell in cells:
                    v = cell.value
                    if cell.data_type == "f":
                        raise HTTPException(
                            400,
                            "حوّل المعادلات لقيم قبل الاستيراد • "
                            + ws.title
                            + " "
                            + cell.coordinate,
                        )
                    if type(v) == int and re.fullmatch("0{2,}", cell.number_format or ""):
                        v = str(v).zfill(len(cell.number_format))
                    row.append(v)
                rows.append(row)
            yield ws.title, rows
        book.close()
    else:
        try:
            t = raw.decode("utf-8-sig")
        except UnicodeError:
            t = raw.decode("cp1256")
        yield (
            "CSV",
            list(csv.reader(io.StringIO(t), delimiter=max(",;\t", key=t.splitlines()[0].count))),
        )


def stage(s, mode, raw, maps=None):
    token = secrets.token_hex(18)
    now = time.monotonic()
    for key, v in list(s.pending.items()):
        if now - v[0] > 1800:
            s.pending.pop(key, None)
    if mode == "restore":
        try:
            with gzip.open(io.BytesIO(raw)) as stream:
                payload = json.loads(stream.read(350000001))
            guard.verify(payload)
            guard.verify_owner(s.home, payload)
            for k in ("part", "log", "chat", "bill"):
                rows = payload.get(k, [])
                assert len({r["id"] for r in rows}) == len(rows) and all(
                    type(r["id"]) == int for r in rows
                )
            for r in payload["part"]:
                assert all(
                    k in r for k in "rev name id qty code price brand cat sub".split()
                ) and isinstance(r["name"], str)
                assert r["qty"] is None or type(r["qty"]) == int and r["qty"] >= 0
                assert r["price"] is None or type(r["price"]) in (float, int) and r["price"] >= 0
            for r in payload["log"]:
                assert r["after"]["name"] and r["time"]
            s.pack(payload)
        except Exception:
            raise HTTPException(400, "نسخة غير صالحة")
        s.pending[token] = (now, s.version(), mode, payload, raw, s.brain.owner.get())
        return dict(
            token=token,
            count=len(payload["part"]),
            logs=len(payload["log"]),
            chats=len(payload["chat"]),
            bills=len(payload["bill"]),
            legacy="schema" not in payload,
            restore=True,
        )
    labels = {s.norm(n): k for k, v in headers.items() for n in v.split("|")}
    items = []
    errors = []
    meta = []
    seen = {}
    blocked_sources = set()
    dupes = 0
    try:
        existing = defaultdict(list)

        def identity(x):
            return tuple(
                s.norm(x.get(k)) for k in ("name", "brand", "origin", "vehicle", "model", "years")
            )

        for x in list(s.parts.values()):
            existing[x.get("code", "").casefold() or identity(x)].append(x)
        normalized = {
            s.brain.recode(x["code"]): x["code"].casefold()
            for x in list(s.parts.values())
            if x["code"]
        }
        for title, rows in sheets(raw):
            if not rows:
                continue
            i = max(
                range(min(len(rows), 60)), key=lambda j: sum(s.norm(v) in labels for v in rows[j])
            )
            override = (maps or {}).get(title)
            if override:
                i = int(override["row"]) - 1
            mapping = (
                override["mapping"]
                if override
                else {labels[s.norm(v)]: j for j, v in enumerate(rows[i]) if s.norm(v) in labels}
            )
            counts = Counter(labels[s.norm(v)] for v in rows[i] if s.norm(v) in labels)
            ambiguous = [
                k for k, n in counts.items() if n > 1 and (not override or k not in mapping)
            ]
            for k in ambiguous:
                mapping.pop(k, None)
            meta.append(
                dict(
                    ambiguous=ambiguous,
                    title=title,
                    row=i + 1,
                    columns=[str(v or "") for v in rows[i]],
                    mapping=mapping,
                )
            )
            if ambiguous or len(set(mapping.values())) != len(mapping):
                errors.append(title + " • عناوين مكررة. حدد العمود الصحيح وأعد المعاينة.")
                continue
            if "name" not in mapping:
                errors.append(title + " • حدد عمود الاسم")
                continue
            for pos, row in enumerate(rows[i + 1 :], i + 2):
                if all(v is None or str(v).strip() == "" for v in row):
                    continue
                src = f"{title} / {pos}"

                def get(k):
                    j = mapping.get(k)
                    return (
                        str(row[j]).strip()
                        if isinstance(j, int) and 0 <= j < len(row) and row[j] != None
                        else ""
                    )

                item = {k: get(k) for k in headers}
                if not item["name"]:
                    errors.append(src + " • بدون اسم")
                    continue
                try:
                    for k in ("price", "cost", "qty"):
                        n = guard.number(item[k]) if item[k] else None
                        if n != None and (not 0 <= n < 1e9 or k == "qty" and not n.is_integer()):
                            raise ValueError()
                        item[k] = int(n) if k == "qty" and n != None else n
                except ValueError:
                    errors.append(src + " • راجع الأرقام")
                    continue
                compact = s.brain.recode(item["code"])
                if item["code"] and (
                    not compact
                    or normalized.setdefault(compact, item["code"].casefold())
                    != item["code"].casefold()
                ):
                    errors.append(src + " • تعارض كود بعد حذف الفواصل، راجع الهوية")
                    continue
                key = item["code"].casefold() or identity(item)
                if key in seen:
                    first, original = seen[key]
                    if original == item:
                        dupes += 1
                        errors.append(src + " • تكرار مطابق لـ " + first)
                    else:
                        blocked_sources.add(first)
                        diff = "، ".join(
                            f"{k}: {original[k]} / {item[k]}"
                            for k in item
                            if original[k] != item[k]
                        )
                        errors.append(
                            f"{first} ↔ {src} • تعارض {item['code']} • {diff} • تم استبعاد الصنف للمراجعة"
                        )
                    continue
                seen[key] = (src, dict(item))
                matches = existing[key]
                if matches:
                    if (
                        len(matches) != 1
                        or matches[0].get("archived")
                        or any(
                            item[k] and s.norm(item[k]) != s.norm(matches[0].get(k))
                            for k in ("name", "brand", "vehicle", "origin", "model", "years")
                        )
                    ):
                        errors.append(src + " • تعارض هوية")
                        continue
                    x = matches[0]
                    changes = {
                        k: item[k]
                        for k in ("qty", "cost", "price")
                        if item[k] != None and item[k] != x.get(k)
                    }
                    if not changes:
                        dupes += 1
                        continue
                    items.append(
                        dict(x, **changes, source=src, previous={k: x.get(k) for k in changes})
                    )
                else:
                    item.update(
                        cat=item["cat"] or "غير مصنف",
                        sub=item["sub"] or "أخرى",
                        source=src,
                        rev=0,
                        review="راجع الرصيد أو السعر"
                        if item["qty"] == None or item["price"] == None
                        else "",
                    )
                    items.append(item)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, "تعذرت قراءة الأعمدة أو الملف")
    items = [x for x in items if x["source"] not in blocked_sources]
    s.pending[token] = (now, s.version(), mode, items, raw, s.brain.owner.get())
    return dict(
        token=token,
        count=len(items),
        skipped=dupes,
        errors=errors,
        meta=meta,
        updates=sum("id" in x for x in items),
        examples=items[:10] + [x for x in items[10:] if "id" in x],
    )


def accept(s, b):
    with s.lock:
        entry = s.pending.get(b.get("token"))
        s.require(entry and time.monotonic() - entry[0] < 1800, "ارفع الملف من جديد")
        _, version, mode, payload, raw, owner = entry
        s.require(owner == s.brain.owner.get(), "المعاينة لجلسة تانية")
        if b.get("mapping"):
            return stage(s, mode, raw, b["mapping"])
        s.require(version == s.version() and b.get("confirm") is True, "راجع المعاينة من جديد")
        (s.home / f"previous-{time.time_ns()}.gz").write_bytes(s.snapshot())
        with s.db.transaction():
            if mode == "restore":
                for k in ("part", "log", "chat", "bill"):
                    s.db.execute("DELETE FROM records WHERE kind=%s", (k,))
                    for x in payload.get(k, []):
                        s.put(k, x)
            else:
                last = max(s.parts, default=0)
                event = max(s.logs, default=0)
                for x in payload:
                    row = dict(x)
                    row.pop("previous", None)
                    if "id" not in row:
                        last += 1
                        row["id"] = last
                    row["rev"] += 1
                    s.put("part", row)
                    event += 1
                    s.put(
                        "log",
                        dict(
                            id=event,
                            op="استيراد",
                            before=s.parts.get(row["id"]),
                            after=row,
                            time=datetime.datetime.now(guard.cairo).isoformat(timespec="seconds"),
                            device=s.actor.get(),
                        ),
                    )
        if mode == "restore" and payload.get("shop"):
            tmp = s.home / "shop-import.tmp"
            tmp.write_text(s.pack(payload["shop"]), "utf8")
            tmp.replace(s.home / "shop.json")
        if mode == "restore":
            (s.home / "sync-store").write_text(secrets.token_hex(16))
            s.pairing.stop()
            s.sessions.clear()
        s.pending.clear()
        s.orders_api.pending.clear()
        s.assistant.pending.clear()
        s.reload()
        return True


def post_field_order(s, event, journal):
    """Apply a reviewed field basket through the normal order transaction."""
    from decimal import Decimal

    kind = event["op"]
    lines = []
    amount = Decimal(0)
    for line in event["lines"]:
        part = s.parts.get(line["id"])
        s.require(
            part and not part.get("archived") and line["rev"] == part["rev"],
            "اتغير الرصيد أو السعر، راجع كل البنود",
        )
        if kind == "بيع":
            s.require(line["unit"] == part.get("price"), "سعر البيع اتغير")
        amount += Decimal(str(line["unit"])) * line["n"]
        lines.append(
            dict(id=line["id"], rev=line["rev"], qty=line["n"], cost=line["unit"], reviewed=True)
        )
    s.require(amount == Decimal(str(event["amount"])), "إجمالي العملية مختلف")
    data = dict(kind=kind, lines=lines, declared=float(amount))
    if kind == "توريد":
        data.update(supplier=event["supplier"], number=event["number"], date=event["date"])
    if kind == "مرتجع":
        data["sale"] = event["sale"]
    proposal = s.orders_api.prepare(data)
    if any(
        row["unit"] != original["unit"] for row, original in zip(proposal["lines"], event["lines"])
    ):
        s.orders_api.pending.pop(proposal["ticket"], None)
        raise HTTPException(400, "راجع سعر البيع الأصلي")
    first = max(s.logs, default=0) + 1
    s.orders_api.commit(proposal["ticket"], journal=journal)
    return s.logs[first]


def field_order(s, row, role):
    kind = row["op"]
    s.require(role == "manager" or role == "seller" and kind == "بيع", "راجع صلاحية الحركة")
    lines = row.get("lines")
    s.require(
        isinstance(lines, list)
        and 1 <= len(lines) <= 100
        and row.get("confirmed") is True
        and row.get("occurredAt"),
        "راجع البنود وأكد العملية",
    )
    for x in lines:
        s.require(
            isinstance(x, dict)
            and all(type(x.get(k)) is int for k in ("id", "rev", "n"))
            and 0 < x["n"] < 10**9
            and type(x.get("unit")) in (float, int)
            and 0 < x["unit"] < 10**10,
            "راجع السعر والكمية",
        )
    s.require(
        type(row.get("amount")) in (float, int) and 0 < row["amount"] < 10**15, "راجع الإجمالي"
    )
    event = dict(
        op=kind,
        lines=[{k: x[k] for k in ("id", "rev", "n", "unit")} for x in lines],
        amount=row["amount"],
    )
    if kind == "توريد":
        for k in ("supplier", "number", "date"):
            s.require(
                isinstance(row.get(k), str) and 0 < len(row[k].strip()) <= 120,
                "سجل المورد والمرجع والتاريخ",
            )
            event[k] = row[k].strip()
    if kind == "مرتجع":
        s.require(type(row.get("sale")) is int and row["sale"] > 0, "اختار بيع أصلي")
        event["sale"] = row["sale"]
    return event


def sale_for_return(shop, number):
    """Reconstruct returnable quantities from the original sale across devices."""
    saved = shop.logs.get(number) if type(number) is int else None
    shop.require(
        saved and saved.get("kind") == "بيع" and saved.get("group") and not saved.get("reversed"),
        "راجع رقم الحركة، البيع غير متاح",
    )
    group = saved["group"]
    remaining = {}
    for event in shop.logs.values():
        if event.get("reversed") or event.get("undoOf"):
            continue
        if event.get("group") != group and event.get("saleGroup") != group:
            continue
        part_id = event["after"]["id"]
        if event.get("kind") == "بيع" and event.get("group") == group:
            unit = event.get("unit")
            shop.require(
                type(unit) in (float, int) and unit > 0 and part_id not in remaining,
                "راجع تفاصيل الحركة على الكمبيوتر",
            )
            remaining[part_id] = dict(
                id=part_id, unit=unit, n=event["before"]["qty"] - event["after"]["qty"]
            )
        elif event.get("kind") == "مرتجع" and event.get("saleGroup") == group:
            shop.require(part_id in remaining, "راجع ربط المرتجع بالبيع")
            remaining[part_id]["n"] -= event["after"]["qty"] - event["before"]["qty"]
    lines = [x for x in remaining.values() if x["n"] > 0]
    shop.require(lines, "كل الكمية اترجعت بالفعل")
    return dict(
        receipt=number,
        lines=lines,
        group=group,
        op="بيع",
        occurredAt=saved.get("occurredAt") or saved["time"],
    )


def routes(app, s):
    @app.get("/api/trust-root")
    def trust():
        path = s.home / "mobile-root.cer"
        s.require(path.exists(), "فعّل الربط الأول")
        return s.FileResponse(path, filename="Malek-LAN.cer", media_type="application/pkix-cert")

    @app.post("/api/field-photo")
    def upload_photo(b: dict):
        s.require(
            b.get("scope") == s.notebook_id()
            and b.get("shop") == (s.home / "sync-store").read_text(),
            "راجع هوية الدفتر",
        )
        import base64

        raw = base64.b64decode(str(b.get("data", "")).split(",")[-1], validate=True)
        s.require(len(raw) < 6000000, "الصورة كبيرة")
        key = hashlib.sha256(raw).hexdigest()
        folder = s.home / "invoices-inbox"
        folder.mkdir(exist_ok=True)
        dest = folder / (key + ".jpg")
        with s.lock:
            if b.get("draft"):
                dest.with_suffix(".txt").write_text(str(b["draft"]), "utf8")
            if not dest.exists():
                img = s.paper.render(raw)[0]
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(base64.b64decode(img.split(",")[-1]))
                tmp.replace(dest)
        return dict(id=key)

    @app.get("/api/received")
    def received():
        return sorted(p.stem for p in (s.home / "invoices-inbox").glob("*.jpg"))

    @app.get("/api/draft/{key}")
    def draft(key: str):
        s.require(re.fullmatch("[0-9a-f]{64}", key), "رقم غير صالح")
        path = s.home / "invoices-inbox" / (key + ".txt")
        return dict(notes=path.read_text("utf8") if path.exists() else "")

    @app.get("/api/received/{key}")
    def receive(key: str):
        s.require(re.fullmatch("[0-9a-f]{64}", key), "رقم غير صالح")
        return s.FileResponse(s.home / "invoices-inbox" / (key + ".jpg"), media_type="image/jpeg")

    @app.get("/api/health3")
    def health():
        with s.lock:
            files = sorted(s.home.glob("backup-*.gz"))
            return dict(
                database=s.db.execute("SELECT 1").fetchone()[0],
                indexed=len(s.keys),
                semantic=bool(s.semantic),
                ai=s.model_ready(),
                free=round(shutil.disk_usage(s.home).free / 2**30, 1),
                backup=files[-1].stem if files else "—",
                unknown=sum(x["qty"] == None for x in s.parts.values()),
                prices=sum(not x["price"] for x in s.parts.values()),
                duplicates=sum(
                    n > 1
                    for n in Counter(
                        x["code"].casefold() for x in s.parts.values() if x["code"]
                    ).values()
                ),
            )

    @app.post("/api/reindex")
    def rebuild(b: dict):
        with s.lock:
            s.reload()
            return len(s.keys)

    @app.get("/api/template")
    def template():
        return workbook([[v.split("|")[0] for v in headers.values()]])

    @app.get("/api/report")
    def report(
        quality: str = "",
        sort: bool = False,
        start: str = "",
        end: str = "",
        kind: str = "",
        q: str = "",
        cat: str = "",
        origin: str = "",
        mode: str = "",
        inventory: int = 0,
        brand: str = "",
        vehicle: str = "",
        sub: str = "",
        max: str = "",
    ):
        start = guard.date(start)
        end = guard.date(end)
        with s.lock:
            if inventory:
                items = s.search(
                    q,
                    dict(
                        quality=quality,
                        sort=sort,
                        cat=cat,
                        origin=origin,
                        mode=mode,
                        brand=brand,
                        vehicle=vehicle,
                        sub=sub,
                        max=max,
                    ),
                    len(s.parts) or 1,
                )["items"]
                columns = [v.split("|")[0] for v in headers.values()]
                values = [[x.get(k) for k in headers] for x in items]
                if mode == "ناقص":
                    columns += ["رصيد المجموعة", "حد التنبيه", "كمية مقترحة", "عدد الأنواع"]
                    for row, x in zip(values, items):
                        row.extend(x["need"][k] for k in ("total", "threshold", "order", "members"))
                return workbook([columns] + values, s.offline.profile(s.home)["name"])
            from ledger import report as ledger_report

            s.require(not start or not end or start <= end, "راجع ترتيب التواريخ")
            rows = list(ledger_report(s, start=start, end=end, kind=kind, q=q))
        return workbook(rows, s.offline.profile(s.home)["name"])

    @app.post("/api/sync3")
    def sync(b: dict):
        role = s.access.get()
        s.require(b.get("scope", s.notebook_id()) == s.notebook_id(), "الدفتر لحساب مختلف")
        with s.lock:
            ack = []
            errors = []
            epoch = s.home / "sync-store"
            if not epoch.exists():
                epoch.write_text(secrets.token_hex(16))
            shop = epoch.read_text()
            if "findSale" in b:
                s.require(
                    role == "manager"
                    and b.get("scope") == s.notebook_id()
                    and b.get("shop") == shop
                    and not b.get("grant")
                    and not b.get("events"),
                    "راجع المحل وصلاحية المدير",
                )
                return dict(
                    shop=shop, scope=s.notebook_id(), sale=sale_for_return(s, b["findSale"])
                )
            import hmac

            def signed(d):
                return hmac.new(
                    (s.home / "db.key").read_bytes(),
                    json.dumps(d, sort_keys=True).encode(),
                    hashlib.sha256,
                ).hexdigest()

            grant = dict(
                mobile=s.brain.owner.get() in s.pairing.devices,
                scope=s.notebook_id(),
                shop=shop,
                role=role,
                device=s.brain.owner.get(),
                name=s.actor.get(),
                until=int(time.time()) + 7 * 86400,
            )
            grant["mac"] = signed(grant)
            received = b.get("grant")
            if received:
                s.require(
                    isinstance(received, dict) and role == "manager", "النقل اليدوي للمدير فقط"
                )
                mac = received.pop("mac", "")
                s.require(
                    hmac.compare_digest(str(mac), signed(received))
                    and received["shop"] == shop
                    and received["until"] > time.time(),
                    "ملف الحركة غير موثوق أو انتهت صلاحيته",
                )
                if not received["mobile"]:
                    s.require(
                        any(
                            hashlib.sha256(token.encode()).hexdigest() == received["device"]
                            and token in s.sessions
                            for token in list(s.sessions)
                        ),
                        "الجلسة الأصلية منتهية",
                    )
                if received["mobile"]:
                    device = s.pairing.devices.get(received["device"])
                    s.require(
                        device
                        and device["until"] > time.time()
                        and device["role"] == received["role"],
                        "الجهاز اتفصل أو اتغيرت صلاحيته",
                    )
                role = received["role"]
                s.actor.set("ملف • " + received["name"])
            since = int(b.get("since", 0))
            events = b.get("events", [])
            s.require(
                (not events and not b.get("shop")) or b.get("shop") == shop,
                "النسخة مختلفة، راجع المحل",
            )
            s.require(len(events) <= 100, "ابعت دفعة أصغر")
            saved = {}
            for event in s.logs.values():
                if event.get("uuid"):
                    saved.setdefault(event["uuid"], event)
            pending = []
            seen = {uid: e["request"] for uid, e in saved.items()}
            for row in events:
                uid = str(row.get("uuid", ""))
                s.require(str(uuid.UUID(uid)) == uid, "معرف غير صالح")
                clean = {k: row[k] for k in ("id", "rev", "op", "n", "price", "unit") if k in row}
                op = clean.get("op")
                if op in ("بيع", "توريد", "مرتجع"):
                    clean = field_order(s, row, role)
                else:
                    s.require(
                        (role == "manager" and op in ("زيادة", "خصم", "سعر", "جرد"))
                        or (role == "seller" and op == "خصم"),
                        "الصلاحية لا تسمح",
                    )
                    s.require(
                        type(clean.get("id")) is int and type(clean.get("rev")) is int,
                        "راجع رقم الصنف",
                    )
                    if op != "سعر":
                        clean.pop("price", None)
                    if op != "زيادة":
                        clean.pop("unit", None)
                    if "unit" in clean:
                        s.require(
                            type(clean["unit"]) in (int, float) and 0 < clean["unit"] < 1e10,
                            "سعر الشراء غير صالح",
                        )
                digest = hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()
                occurred = row.get("occurredAt")
                if occurred:
                    from zoneinfo import ZoneInfo

                    stamp = datetime.datetime.fromisoformat(occurred)
                    s.require(stamp.tzinfo and 2000 <= stamp.year <= 2100, "راجع توقيت الحركة")
                    occurred = stamp.astimezone(ZoneInfo("Africa/Cairo")).isoformat(
                        timespec="seconds"
                    )
                    digest = hashlib.sha256((digest + occurred).encode()).hexdigest()
                s.require(uid not in seen or seen[uid] == digest, "العملية مختلفة بنفس الرقم")
                seen[uid] = digest
                pending.append((uid, clean, digest, occurred))
            blocked = set()
            for uid, clean, digest, occurred in pending:
                if uid in saved:
                    s.require(saved[uid]["request"] == digest, "العملية مختلفة بنفس الرقم")
                    ack.append(uid)
                    continue
                affected = {line["id"] for line in clean.get("lines", [clean])}
                try:
                    s.require(not affected.intersection(blocked), "راجع الحركة السابقة لنفس الصنف")
                    if "lines" in clean:
                        now = datetime.datetime.now(guard.cairo)
                        journal = dict(
                            uuid=uid,
                            request=digest,
                            occurredAt=occurred,
                            syncedAt=now.isoformat(timespec="seconds"),
                            clockWarning=datetime.datetime.fromisoformat(occurred)
                            > now + datetime.timedelta(minutes=5),
                        )
                        saved[uid] = post_field_order(s, clean, journal)
                        ack.append(uid)
                        continue
                    with s.db.transaction():
                        e = s.write_change(clean)
                        e.update(
                            uuid=uid,
                            request=digest,
                            occurredAt=occurred,
                            syncedAt=datetime.datetime.now(guard.cairo).isoformat(
                                timespec="seconds"
                            ),
                        )
                        e["clockWarning"] = bool(
                            occurred
                            and datetime.datetime.fromisoformat(occurred)
                            > datetime.datetime.fromisoformat(e["syncedAt"])
                            + datetime.timedelta(minutes=5)
                        )
                        s.put("log", e)
                    x = e["after"]
                    s.logs[e["id"]] = e
                    s.parts[x["id"]] = x
                    s.index(x)
                    saved[uid] = e
                    ack.append(uid)
                except HTTPException as ex:
                    blocked.update(affected)
                    errors.append(dict(uuid=uid, error=ex.detail))
                    continue
                except (KeyError, ValueError, TypeError):
                    raise HTTPException(400, "راجع الحركة")
            cursor = max(s.logs, default=0)
            full = not since or since > cursor or b.get("shop") != shop
            ids = (
                list(s.parts)
                if full
                else sorted({e["after"]["id"] for i, e in s.logs.items() if i > since})
            )
            return dict(
                grant=grant,
                shop=shop,
                role=s.access.get(),
                ack=ack,
                receipts={uid: saved[uid]["id"] for uid in ack},
                errors=errors,
                cursor=cursor,
                full=full,
                items=[
                    {
                        k: s.parts[i].get(k)
                        for k in (
                            "id",
                            "name",
                            "brand",
                            "origin",
                            "code",
                            "vehicle",
                            "model",
                            "years",
                            "alias",
                            "fits",
                            "price",
                            "qty",
                            "rev",
                            "archived",
                        )
                    }
                    for i in ids
                    if i in s.parts
                ],
                origins={i: origin(s.parts[i]) for i in ids if i in s.parts},
            )
