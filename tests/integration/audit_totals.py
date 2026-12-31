"""Reconcile audit records and workbook identities in a disposable shop only."""

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from urllib.parse import urlencode

import openpyxl

from transactions import api, base, reject, u, uuid


tag = "AUD-" + uuid.uuid4().hex[:9]


def add(code, price):
    item = dict(name="ترس اختبار " + code, code=code, qty=30, price=price, cost=0.06)
    return api("change", dict(op="إضافة", item=item))["after"]


def latest(part):
    return api("history", dict(q=part["code"]))["items"][0]["after"]


def line(part, qty, **extra):
    return dict(id=part["id"], rev=latest(part)["rev"], qty=qty, **extra)


def commit(kind, lines, **fields):
    preview = api("prepare", dict(kind=kind, lines=lines, **fields))
    ticket = dict(ticket=preview["ticket"])
    receipt = api("commit", ticket)
    reject("commit", ticket)
    return receipt["group"]


def reconcile(**params):
    filters = dict(q=tag) | params
    audit = api("history", filters)
    report = u.urlopen(base + "/api/report?" + urlencode(filters)).read()
    book = openpyxl.load_workbook(BytesIO(report), read_only=True)
    header, *rows = book.active.values
    rows = [dict(zip(header, row)) for row in rows]
    assert len(rows) == audit["count"] < 40
    assert [r["رقم الحركة"] for r in rows] == [e["id"] for e in audit["items"]]
    for field, col in (("netSales", "صافي البيع"), ("netPurchases", "صافي المشتريات")):
        value = sum(Decimal(str(r.get(col) or 0)) for r in rows)
        assert value == Decimal(str(audit["summary"][field]))
    return audit, rows


a, b = add(tag + "-X", 0.1), add(tag + "-Y", 0.2)
group = commit("بيع", [line(a, 3), line(b, 2)])
audit, rows = reconcile(kind="بيع")
assert audit["summary"]["sales"] == 0.7
assert {r["رقم الطلب"] for r in rows} == {group}
assert sorted(r["إجمالي السطر"] for r in rows) == [0.3, 0.4]
assert all(datetime.fromisoformat(r["وقت العملية"]).tzinfo for r in rows)
sale_id = audit["items"][0]["id"]
api("change", dict(op="سعر", id=a["id"], rev=latest(a)["rev"], price=1.5))
refund = commit("مرتجع", [line(a, 2)], sale=sale_id)
assert latest(a)["cost"] == 0.06 and latest(a)["price"] == 1.5
audit, rows = reconcile(q=a["code"])
assert audit["summary"]["netSales"] == 0.1
assert rows[0]["سعر الوحدة المثبت"] == 0.1 and rows[0]["البيع المرتبط"] == group
api("revert", dict(group=refund))
audit, rows = reconcile(kind="مرتجع")
assert audit["summary"]["returns"] == 0 and rows[0]["إجمالي السطر"] == -0.2
reject("change", dict(op="تراجع", event=rows[0]["رقم الحركة"], id=a["id"], rev=latest(a)["rev"]))
api("change", dict(op="خصم", n=1, id=b["id"], rev=latest(b)["rev"]))
audit, rows = reconcile(kind="خصم")
assert audit["count"] == 1 and audit["summary"]["sales"] == 0
purchase = commit(
    "توريد",
    [line(a, 3, reviewed=True, cost=0.25), line(b, 2, reviewed=True, cost=1)],
    supplier="QA",
    number=tag,
    date="2026-12-28",
    adjustment=-0.25,
    declared=2.5,
)
audit, rows = reconcile(kind="توريد")
assert audit["summary"]["netPurchases"] == 2.5
assert {r["تاريخ المستند"] for r in rows} == {"2026-12-28"}
api("revert", dict(group=purchase))
assert reconcile(kind="توريد")[0]["summary"]["netPurchases"] == 0
draft = dict(
    op="بيع",
    confirmed=True,
    uuid=str(uuid.uuid4()),
    amount=0.2,
    occurredAt="2026-12-30T22:05:00Z",
    lines=[dict(id=b["id"], rev=latest(b)["rev"], unit=0.2, n=1)],
)
shop = api("sync3", {})["shop"]
for _ in range(2):
    assert api("sync3", dict(shop=shop, events=[draft]))["ack"] == [draft["uuid"]]
for day in ("2026-12-30", "2026-12-31"):
    audit, rows = reconcile(kind="بيع", start=day, end=day)
    mobile = [r for r in rows if r.get("معرف حركة الجهاز") == draft["uuid"]]
    assert len(mobile) == int(day == "2026-12-31")
    if mobile:
        assert mobile[0]["وقت العملية"].startswith("2026-12-31T00:05")
assert reconcile()[0]["summary"]["netSales"] == 0.9
print("PASS Cairo, IDs, Decimal sale/refund, adjustment, reversal, replay, Excel reconciliation")
