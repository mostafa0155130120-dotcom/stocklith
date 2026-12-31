"""Invoice preview, commit, reversal and archive endpoints."""

import time, io, openpyxl, paper
from fastapi import Request, HTTPException, Response, FastAPI


def register_invoice_routes(app: FastAPI, shop) -> None:
    access, lock, require, norm = shop.access, shop.lock, shop.require, shop.norm
    bills, parts, logs, orders_api = shop.bills, shop.parts, shop.logs, shop.orders_api

    @app.post("/api/pages")
    async def pages(req: Request):
        from starlette.concurrency import run_in_threadpool

        data = await req.body()
        require(len(data) < 32000000, "ارفع ملف أصغر من ٣٢ ميجا")
        if data[4:12] in (b"ftypheic", b"ftypheif", b"ftypmif1"):
            raise HTTPException(415, "الصورة HEIC، اختار JPEG أو وضع الأكثر توافقًا في الكاميرا.")
        try:
            return await run_in_threadpool(paper.render, data)
        except Exception:
            raise HTTPException(422, "راجع الملف. الحد ١٢ صفحة لكل ملف.")

    @app.get("/api/archive")
    def archive():
        with lock:
            return [
                {k: v for k, v in bill.items() if k != "pages"} for bill in reversed(bills.values())
            ]

    @app.get("/api/document/{number}")
    def document(number: int):
        return bills[number]["pages"]

    @app.get("/api/needs")
    def needs(
        q: str = "",
        origin: str = "",
        cat: str = "",
        sub: str = "",
        vehicle: str = "",
        brand: str = "",
        quality: str = "",
        max: str = "",
        sort: bool = False,
    ):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.sheet_view.rightToLeft = True
        ws.append(
            [
                "الصنف",
                "الكود",
                "النوع",
                "الرصيد",
                "حد التنبيه",
                "كمية مقترحة",
                "عدد الأنواع",
                "المجموعة",
                "مطلوب بعينه",
            ]
        )
        filters = dict(
            mode="ناقص",
            origin=origin,
            cat=cat,
            sub=sub,
            vehicle=vehicle,
            brand=brand,
            quality=quality,
            max=max,
            sort=sort,
        )
        with lock:
            selected = shop.search(q, filters, len(parts) or 1)["items"]
        for row, x in enumerate(selected, start=2):
            detail = x["need"]
            ws.append(
                [
                    x["name"],
                    x["code"],
                    "بدائل مؤكدة" if detail["members"] > 1 else x["brand"],
                    detail["total"],
                    detail["threshold"],
                    detail["order"],
                    detail["members"],
                    detail["family"],
                    "نعم" if detail["specific"] else "لا",
                ]
            )
            for col in (1, 2, 3, 8):
                ws.cell(row, col).data_type = "s"
        ws.column_dimensions["A"].width = 55
        for key in "BCDEF":
            ws.column_dimensions[key].width = 22
        buf = io.BytesIO()
        wb.save(buf)
        return Response(buf.getvalue(), media_type="application/octet-stream")

    @app.post("/api/invoice")
    def invoice(b: dict):
        require(len(b.get("photo", "")) < 12000000, "الصورة كبيرة")
        import invoice_reader

        result = invoice_reader.extract(shop, b["photo"], b.get("deep") is True)
        match_start = time.perf_counter()
        with lock:
            for row in result["lines"]:
                row["choices"] = orders_api.match(row)
                if any(x.get("duplicateCode") for x in row["choices"]):
                    row["warning"] = True
                    row["confidence"] = "الكود مكرر، راجع الوصف والعربية"
                elif row.get("code") and (
                    not row["choices"] or row["choices"][0].get("codeConflict")
                ):
                    row["warning"] = True
                    row["confidence"] = "الكود مختلف • راجع الاسم والكود"
                remembered = set()
                supplier = norm(result.get("supplier"))
                lookup = norm(row.get("code") or row.get("name"))
                if supplier and lookup:
                    for bill in bills.values():
                        if not bill.get("reversed") and norm(bill.get("supplier")) == supplier:
                            remembered.update(
                                l["id"] for l in bill["lines"] if l.get("supplierText") == lookup
                            )
                for choice in row["choices"]:
                    choice["remembered"] = choice["id"] in remembered
                    choice["lastCost"] = parts[choice["id"]].get("cost")
                for i in remembered:
                    if (
                        i in parts
                        and not parts[i].get("archived")
                        and all(c["id"] != i for c in row["choices"])
                    ):
                        x = parts[i]
                        if not row.get("code") or x["code"].casefold() == row["code"].casefold():
                            row["choices"].append(
                                dict(x, remembered=True, lastCost=x.get("cost"), similar=True)
                            )
                row["choices"].sort(key=lambda c: not c.get("remembered"))
            result["timing"]["match"] = round(time.perf_counter() - match_start, 3)
            result["duplicate"] = any(
                not e.get("reversed") and e.get("digest") == result["digest"] for e in logs.values()
            )
        return result

    @app.post("/api/prepare")
    def prepare(b: dict):
        require(
            access.get() == "manager" or access.get() == "seller" and b.get("kind") == "بيع",
            "العملية دي للمدير",
        )
        with lock:
            return orders_api.prepare(b)

    @app.post("/api/commit")
    def commit_order(b: dict):
        require(isinstance(b.get("ticket"), str), "راجع رقم العملية")
        return orders_api.commit(b["ticket"], counter=True)

    @app.post("/api/revert")
    def revert_order(b: dict):
        return orders_api.undo(b["group"])
