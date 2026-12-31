"""Exercise shortages and data review against a disposable, signed-in shop."""

import io
import uuid
from urllib.parse import urlencode

import openpyxl
from transactions import api, base, u

tag = uuid.uuid4().hex[:10]


def add(label, origin, qty, **extra):
    item = dict(
        name="اختبار قطع " + tag + label,
        brand=origin,
        qty=qty,
        price=90,
        code="QA-" + uuid.uuid4().hex[:12],
    )
    item.update(extra)
    return api("change", dict(op="إضافة", item=item))["after"]


def confirm(*items):
    rows = [dict(id=x["id"], rev=x["rev"]) for x in items]
    assert api("families", dict(confirm=True, rows=rows))


def search(**filters):
    return api("search", dict(mode="ناقص", **filters))


def export(path, **filters):
    with u.urlopen(base + "/api/" + path + "?" + urlencode(filters)) as response:
        wb = openpyxl.load_workbook(io.BytesIO(response.read()), read_only=True)
    try:
        return list(wb.active.values)[1:]
    finally:
        wb.close()


for j, origins in enumerate([("ياباني", "كوري"), ("كوري", "ياباني")]):
    a, b = [add(str(j), origin, 0) for origin in origins]
    confirm(a, b)
    params = dict(q=a["name"])
    assert search(**params)["count"] == 1
    assert search(**params, limit=1, offset=1)["items"] == []
    for member in [a, b]:
        params = dict(q=a["name"], origin=member["brand"])
        for query in [member["name"], member["code"]]:
            result = search(q=query, origin=member["brand"])
            assert result["count"] == 1
            row = result["items"][0]
            assert row["id"] == member["id"]
            assert row["need"]["total"] == 0 and row["need"]["members"] == 2
        needs = export("needs", **params)
        assert len(needs) == 1 and needs[0][1] == member["code"]
        assert needs[0][3:7] == (0, 0, 1, 2)
        inventory = export("report", inventory=1, mode="ناقص", **params)
        assert len(inventory) == 1 and inventory[0][1] == member["code"]
        assert inventory[0][-4:] == (0, 0, 1, 2)
    assert search(q=a["code"], origin=b["brand"])["count"] == 0

a = add("حد", "صيني", 3)
b = add("حد", "ياباني", 4, minimum=10)
confirm(a, b)
for x in [a, b]:
    need = search(q=x["code"], origin=x["brand"])["items"][0]["need"]
    assert (need["total"], need["threshold"], need["order"]) == (7, 10, 4)

for label, qty in [("موجود", 6), ("مجهول", None)]:
    a = add(label, "ياباني", 0)
    b = add(label, "تايواني", qty)
    c = add(label, "صيني", 0, specific=True)
    confirm(a, b, c)
    assert search(q=a["code"], origin="ياباني")["count"] == 0
    result = search(q=a["name"])
    assert result["count"] == 1 and result["items"][0]["id"] == c["id"]
    assert result["items"][0]["need"]["specific"]

a = add("مراجعة", "ياباني", 4, code="")
b = add("مراجعة", "كوري", 1, price=None)
c = add("مراجعة", "صيني", 0, price=None)
d = add("مراجعة", "", None, vehicle="تويوتا", model="كورولا", years="2014")


def review(quality, *expected):
    params = dict(q=a["name"], quality=quality)
    ids = {x["id"] for x in api("search", params)["items"]}
    assert ids == {x["id"] for x in expected}, quality
    assert len(export("report", inventory=1, **params)) == len(expected)


review("متاح بلا سعر أو كود", a, b)
review("منشأ للمراجعة", d)
review("توافق غير موثق", a, b, c)
review("رصيد مجهول", d)
review("كود ناقص", a)
review("سعر ناقص", b, c)
review("كود متشابه")
print("PASS both insertion orders, country, exact SKU, pooling, pagination, stock review and Excel")
