from catalog_cases import *

tag = uuid.uuid4().hex[:8]


def make(i):
    return api(
        "change",
        dict(
            op="إضافة",
            item=dict(name="Temp " + tag + str(i), code="T" + tag + str(i), price=55, qty=10),
        ),
    )["after"]


a, b = make(1), make(2)
csv = f"name,code,qty,price\nFirst,QA-{tag},1,10\nSecond,QA{tag},2,30\n"
preview = upload("csv", csv.encode())
assert preview["errors"] and preview["count"] < 2
print("PASS CSV collision")
d = api("sync3", {})


def event(x):
    return dict(
        op="خصم",
        n=1,
        id=x["id"],
        rev=x["rev"],
        uuid=str(uuid.uuid4()),
        occurredAt="2099-12-30T23:58:00+02:00",
    )


events = [event(a), event(b)]
api("change", dict(op="سعر", id=a["id"], rev=a["rev"], price=60))
for i in range(2):
    r = api("sync3", dict(events=events, shop=d["shop"], since=d["cursor"]))
    assert r["ack"] == [events[1]["uuid"]] and r["errors"][0]["uuid"] == events[0]["uuid"]
e = api("history", dict(q=b["code"]))["items"][0]
assert e["clockWarning"] and e["after"]["qty"] == 9
print("PASS future warning and independent sync replay")


def chat(q):
    return api("chat", dict(text=q, thread=tag))


assert len(chat("بعت اتنين " + a["code"] + " وواحد " + b["code"])["batch"]) == 2
assert chat("فانوس تويوتا ياباني والكوري")["op"] == "مقارنة"
print("PASS compound and comparison")


def purchase():
    x = api("search", dict(q=b["code"]))["items"][0]
    ticket = api(
        "prepare",
        dict(
            kind="توريد",
            supplier="QA",
            number=uuid.uuid4().hex,
            lines=[dict(id=x["id"], rev=x["rev"], qty=1, cost=7, reviewed=True)],
        ),
    )["ticket"]
    api("commit", dict(ticket=ticket))


purchase()
before = api("version")
backup = u.urlopen(base + "/api/backup").read()
preview = upload("restore", backup)
assert preview["bills"] > 0
assert api("import", dict(token=preview["token"], confirm=True))
authenticate()
assert before == api("version")
purchase()
print("PASS valid restore with bills then purchase")
