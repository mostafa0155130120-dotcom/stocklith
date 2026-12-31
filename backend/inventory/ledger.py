"""Read-only financial view shared by the audit page and its workbook.

An undo is a compensating entry on its own day. The original line keeps its
original value. No value is ever derived from the current catalogue price.
"""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")
BUCKETS = {"بيع": "sales", "مرتجع": "returns", "توريد": "purchases"}


def occurrence(event):
    # Legacy phone imports without an occurrence have only a posting time.
    stamp = event.get("occurredAt") or (None if event.get("uuid") else event.get("time"))
    if not stamp:
        return None
    try:
        parsed = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return stamp
    return parsed.astimezone(CAIRO).isoformat(timespec="seconds")


def financial(event, original, bill):
    """Return a signed posting. Missing prices remain unknown, even for returns."""
    kind = original.get("kind")
    if kind not in BUCKETS:
        return {}
    unit = original.get("unit")
    before = (original.get("before") or {}).get("qty")
    after = original["after"].get("qty")
    qty = abs(after - before) if type(before) is int and type(after) is int else None
    amount = None
    if event is not original:
        import validation as guard

        if not guard.valid_reversal(event, original):
            return dict(
                ledgerKind=kind,
                sourceGroup=original.get("group"),
                settledQty=None,
                unit=None,
                lineTotal=None,
                adjustment=None,
                netSales=None,
                netPurchases=None,
                requiresReview=True,
            )
    sign = -1 if event is not original else 1
    if qty and type(unit) in (int, float) and 0 < unit < 10**10:
        amount = Decimal(str(unit)) * qty * sign
    # A document adjustment belongs to the first posting only. Show separately.
    adjustment = Decimal(0)
    if kind == "توريد" and bill:
        adjustment = Decimal(str(bill.get("adjustment") or 0)) * sign
    return dict(
        ledgerKind=kind,
        legacyRefundCost=kind == "مرتجع"
        and not original.get("postingVersion")
        and original["before"].get("cost") != original["after"].get("cost"),
        sourceGroup=original.get("group"),
        settledQty=qty,
        unit=unit,
        lineTotal=amount,
        adjustment=adjustment,
        netSales=(-amount if kind == "مرتجع" else amount)
        if kind != "توريد" and amount is not None
        else None,
        netPurchases=amount + adjustment if kind == "توريد" and amount is not None else None,
    )


def entries(shop, *, start="", end="", kind="", q=""):
    """Newest first. Apply identical occurrence, kind and identity filters everywhere."""
    query = shop.norm(q)
    for event in reversed(shop.logs.values()):
        original = shop.logs.get(event.get("undoOf"), event)
        effective = original.get("kind") or original["op"]
        if kind and kind not in (effective, event["op"] if event is not original else effective):
            continue
        occurred = occurrence(event)
        day = occurred[:10] if occurred else ""
        if (start and day < start) or (end and (not day or day > end)):
            continue
        item = event["after"]
        if query:
            haystack = (
                item.get("name"),
                item.get("code"),
                event.get("device"),
                original.get("invoice"),
                event["id"],
                event.get("group"),
                original.get("group"),
                original.get("receipt"),
                event.get("uuid"),
            )
            if query not in shop.norm(" ".join(str(x or "") for x in haystack)):
                continue
        yield dict(
            event, occurredAt=occurred, **financial(event, original, shop.bills.get(original["id"]))
        )


def history(shop, offset, **filters):
    totals = {name: Decimal(0) for name in BUCKETS.values()}
    totals["adjustment"] = Decimal(0)
    items = []
    unknown = count = 0
    for entry in entries(shop, **filters):
        if offset <= count < offset + 40:
            items.append(entry)
        count += 1
        if entry.get("ledgerKind"):
            if entry["lineTotal"] is None:
                unknown += 1
                continue
            totals[BUCKETS[entry["ledgerKind"]]] += entry["lineTotal"]
            totals["adjustment"] += entry["adjustment"]
    totals["netSales"] = totals["sales"] - totals["returns"]
    totals["netPurchases"] = totals["purchases"] + totals["adjustment"]
    return dict(count=count, items=items, summary=dict(totals, unknown=unknown))


def report(shop, **filters):
    """Preserve the V3 column order. Append stable identifiers and signed amounts."""
    yield [
        "وقت العملية",
        "وقت الترحيل",
        "تاريخ المستند",
        "وقت التسجيل",
        "المسؤول والجهاز",
        "العملية",
        "الصنف",
        "الكود",
        "الرصيد السابق",
        "الرصيد الجديد",
        "السعر السابق",
        "السعر الجديد",
        "الشراء السابق",
        "الشراء الجديد",
        "رقم الحركة",
        "رقم الطلب",
        "رقم الصنف",
        "كمية الحركة",
        "سعر الوحدة المثبت",
        "إجمالي السطر",
        "صافي البيع",
        "تسوية المستند مرة واحدة",
        "صافي المشتريات",
        "حالة الحركة",
        "عكس الحركة",
        "الطلب الأصلي",
        "البيع المرتبط",
        "رقم الإيصال",
        "معرف حركة الجهاز",
        "إصدار الصنف",
        "نوع السجل المالي",
        "مرجع المورد",
        "تحذير توقيت",
        "مراجعة التكلفة",
    ]
    for e in entries(shop, **filters):
        old = e.get("before") or {}
        x = e["after"]
        state = (
            "مراجعة"
            if e.get("requiresReview")
            else "عكس"
            if e.get("undoOf")
            else "تم عكسها"
            if e.get("reversed")
            else "مسجلة"
        )
        yield [
            e.get("occurredAt"),
            e.get("syncedAt"),
            e.get("documentDate"),
            e["time"],
            e.get("device"),
            e.get("kind") or e["op"],
            x.get("name"),
            x.get("code"),
            old.get("qty"),
            x.get("qty"),
            old.get("price"),
            x.get("price"),
            old.get("cost"),
            x.get("cost"),
            e["id"],
            e.get("group") or e.get("reversalId"),
            x["id"],
            e.get("settledQty"),
            e.get("unit"),
            e.get("lineTotal"),
            e.get("netSales"),
            e.get("adjustment"),
            e.get("netPurchases"),
            state,
            e.get("undoOf"),
            e.get("sourceGroup") if e.get("undoOf") else None,
            e.get("saleGroup"),
            e.get("receipt"),
            e.get("uuid"),
            x.get("rev"),
            e.get("ledgerKind"),
            e.get("invoice"),
            "راجع الساعة" if e.get("clockWarning") else None,
            "راجع تكلفة الشراء بعد المرتجع القديم" if e.get("legacyRefundCost") else None,
        ]
