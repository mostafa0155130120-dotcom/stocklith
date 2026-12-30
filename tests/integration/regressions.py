from transactions import *
import io, openpyxl

tag = uuid.uuid4().hex[:8]


def add(name, cost, qty):
    return api(
        "change",
        dict(
            op="إضافة",
            item=dict(name=name, code="Q-" + uuid.uuid4().hex[:8], qty=qty, price=cost, cost=5),
        ),
    )["after"]


a = add("رفرف فيرنا يمين 2096", 20, 3)
b = add("رفرف فيرنا يمين 2096", 10, 0)


def chat(q):
    r = api("chat", {"text": q, "thread": tag, "continue": True})
    print(q, r["op"])
    return r


chat("لو سمحت عندك طلمبة مياه نيسان؟")
assert chat("والكوري؟")["entities"]["origin"] == "كوري"
assert "origin" not in chat("طب هوندا؟")["entities"]
for q in ["فانوس يمين شمال", "فانوس تويوتا و نيسان", "بعت فانوس لانوس 2014"]:
    assert chat(q)["op"] == "توضيح"
r = chat("أرخص رفرف فيرنا يمين 2096 متاح؟")
assert r["items"][0]["price"] == 20
model = "qx" + str(uuid.uuid4().int)[:8]
x = add("فانوس لانوس 2095 " + model, 30, 10)
assert "8" in chat("لو بعت 2 من فانوس لانوس 2095 " + model + " هيفضل كام؟")["answer"]
row = dict(id=x["id"], rev=x["rev"], qty=2, cost=100, reviewed=True)
payload = dict(kind="توريد", supplier="QA" + tag, number="D-001", lines=[row], date="30/12/2026")
reject("prepare", dict(payload, declared=9999))
ticket = api("prepare", dict(payload, declared=200))["ticket"]
api("commit", dict(ticket=ticket))
payload.update(number="D001")
row["rev"] += 1
reject("commit", dict(ticket=api("prepare", payload)["ticket"]))
reject(
    "change",
    dict(op="تعديل", id=x["id"], rev=row["rev"], item=dict(code=a["code"].replace("-", ""))),
)
d = api("sync3", {})
e = dict(
    uuid=str(uuid.uuid4()),
    id=a["id"],
    rev=a["rev"],
    op="خصم",
    n=1,
    occurredAt="2026-12-30T21:58:00Z",
)
f = dict(e, uuid=str(uuid.uuid4()), rev=e["rev"] + 1)


def sync(events):
    return dict(shop=d["shop"], since=d["cursor"], events=events)


reject("sync3", sync([e, dict(f, uuid="bad")]))
assert api("history", dict(q=a["code"]))["items"][0]["after"]["qty"] == 3
for _ in range(2):
    reply = api("sync3", sync([e, f]))
    assert len(reply["ack"]) == 2 and not reply["errors"]
last = api("history", dict(q=a["code"]))["items"][0]
assert (
    last["after"]["qty"] == 1
    and last["occurredAt"].startswith("2026-12-30T23:58")
    and last["syncedAt"]
)
data = u.urlopen(base + "/api/report?start=2026-12-30&end=2026-12-30").read()
rows = list(openpyxl.load_workbook(io.BytesIO(data)).active.values)
assert any(a["code"] in r and "23:58" in r[0] and r[1] for r in rows)
assert any(
    x["code"] in r and r[2] == "2026-12-30"
    for r in openpyxl.load_workbook(
        io.BytesIO(u.urlopen(base + "/api/report").read())
    ).active.values
)
print("PASS duplicate, manual total, invalid batch, replay, Cairo, Excel")
