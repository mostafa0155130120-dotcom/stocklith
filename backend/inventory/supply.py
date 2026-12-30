"""Read-only purchasing evidence for an exact SKU. Never generate an order."""

from fastapi import HTTPException
from ledger import financial, occurrence


def recent_purchases(shop, item_id):
    # The bill ID is the first line's log ID. Subsequent lines share its group.
    bills = {b["group"]: b for b in shop.bills.values() if b.get("group")}
    purchases = []
    for event in reversed(shop.logs.values()):
        if (
            event.get("kind") != "توريد"
            or event.get("reversed")
            or event.get("undoOf")
            or event["after"]["id"] != item_id
        ):
            continue
        bill = bills.get(event.get("group"))
        if bill and bill.get("reversed"):
            continue
        snapshot = financial(event, event, None)
        purchases.append(
            dict(
                id=event["id"],
                supplier=bill.get("supplier") if bill else None,
                reference=bill.get("number") if bill else None,
                date=event.get("documentDate") or (bill.get("date") if bill else None),
                occurredAt=occurrence(event),
                qty=snapshot["settledQty"],
                unit=snapshot["unit"],
            )
        )
        if len(purchases) == 12:
            break
    return purchases


def suggestion(shop, item, pack):
    family = item.get("family")
    members = {item["id"]: item}
    if family and not item.get("specific"):
        members = {
            i: x
            for i, x in shop.parts.items()
            if x.get("family") == family and not x.get("archived") and not x.get("specific")
        }
    known = all(x.get("qty") is not None for x in members.values())
    total = sum(x["qty"] for x in members.values()) if known else None
    threshold = max(x.get("minimum", 0) for x in members.values())
    need = shop.inventory_service.shortage_plan(members).get(item["id"])
    order = need["order"] if need else (0 if known else None)
    packs = (order + pack - 1) // pack if pack and order is not None else None
    return dict(
        total=total, threshold=threshold, members=len(members), order=order, packs=packs, pack=pack
    )


def register(app, shop):
    @app.post("/api/supply")
    def supply(b: dict):
        if shop.access.get() != "manager":
            raise HTTPException(403, "صلاحية المدير مطلوبة")
        i = b.get("id")
        pack = b.get("pack")
        shop.require(type(i) is int and i > 0, "اختار قطعة")
        shop.require(
            pack is None or type(pack) is int and 1 <= pack <= 1_000_000,
            "اكتب عدد القطع في العبوة كرقم صحيح موجب",
        )
        with shop.lock:
            item = shop.parts.get(i)
            shop.require(item and not item.get("archived"), "اختار قطعة موجودة")
            return dict(plan=suggestion(shop, item, pack), purchases=recent_purchases(shop, i))
