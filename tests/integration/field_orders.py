"""Run on a disposable authenticated QA lab only."""

from transactions import api, reject, uuid
import io
import openpyxl
from transactions import base, u

tag = uuid.uuid4().hex[:9]


def add(name, price, qty, **extra):
    return api(
        "change",
        dict(
            op="إضافة",
            item=dict(name=name, code="LAB-" + uuid.uuid4().hex[:9], price=price, qty=qty, **extra),
        ),
    )["after"]


a = add("غطاء ردياتير تجريبي " + tag, 95, 3, minimum=0, brand="صيني")
b = add(a["name"], 50, 4, minimum=10, brand="ياباني")
api("families", dict(confirm=True, rows=[dict(id=x["id"], rev=x["rev"]) for x in [a, b]]))
rows = list(
    openpyxl.load_workbook(
        io.BytesIO(u.urlopen(base + "/api/needs").read()), read_only=True
    ).active.values
)
matches = [r for r in rows if r[0] == a["name"]]
assert len(matches) == 1 and matches[0][3:7] == (7, 10, 4, 2), matches
print("PASS family total, target and recommendation")
shop = api("sync3", {})["shop"]
x = add("باكم اختبار " + tag, 135.75, 10)
y = add("كبالن اختبار " + tag, 24.25, 8)


def lookup(x):
    return api("search", dict(q=x["code"]))["items"][0]


def line(x, n):
    return dict(id=x["id"], rev=x["rev"], unit=x["price"], n=n)


def order(kind, lines, **keys):
    return dict(
        op=kind,
        confirmed=True,
        uuid=str(uuid.uuid4()),
        occurredAt="2026-12-30T23:58:00+02:00",
        lines=lines,
        amount=sum(x["n"] * x["unit"] for x in lines),
        **keys,
    )


def send(*events):
    return api("sync3", dict(shop=shop, events=list(events)))


sale = order("بيع", [line(x, 2), line(y, 1)])
assert send(dict(sale, amount=1))["errors"]
assert send(dict(sale, lines=[line(x, 2), dict(line(y, 1), rev=y["rev"] + 1)]))["errors"]
assert lookup(x)["qty"] == 10
r = send(sale)
assert r["ack"] == [sale["uuid"]], r["errors"]
assert send(sale)["receipts"] == r["receipts"]
assert lookup(x)["qty"] == 8 and lookup(y)["qty"] == 7
reject("sync3", dict(shop=shop, events=[dict(sale, amount=42)]))
log = api("history", dict(q=x["code"]))["items"][0]
assert log["kind"] == "بيع" and log["lineTotal"] == 271.5 and log["unit"] == 135.75
receipt = r["receipts"][sale["uuid"]]
ret = order("مرتجع", [line(lookup(x), 1)], sale=receipt)
assert send(ret)["ack"] and lookup(x)["qty"] == 9
assert send(order("مرتجع", [line(lookup(x), 2)], sale=receipt))["errors"]
purchase = order(
    "توريد", [dict(line(lookup(x), 4), unit=91.25)], supplier="Lab", number=tag, date="2026-12-29"
)
r = send(purchase)
assert r["ack"], r["errors"]
assert send(dict(purchase, uuid=str(uuid.uuid4())))["errors"]
assert lookup(x)["qty"] == 13 and lookup(x)["cost"] == 91.25 and lookup(x)["price"] == 135.75
print(
    "PASS multibasket, stale rollback, amount, replay, linked refund, purchase reference and unit snapshots"
)
