"""Only for the isolated PostgreSQL clone on 18643."""

from transactions import *
import io, base64, gzip, openpyxl, random, re
from urllib.parse import quote


def upload(mode, data):
    return json.load(
        u.urlopen(u.Request(base + "/api/upload/" + mode, data, headers={"Origin": base}))
    )


def test():
    assert api("version")[0] >= 11811
    inventory = [x for x in api("search", dict(q="", limit=20000))["items"] if x["id"] <= 11811]
    assert len(inventory) == 11811
    rng = random.Random(6328)
    coded = [x for x in inventory if x["code"] and re.search(r"[a-zA-Z0-9]", x["code"])]
    for label, pool, fn, n in [
        ("code", coded, lambda x: x["code"], 120),
        (
            "compact",
            [x for x in coded if "-" in x["code"]],
            lambda x: x["code"].replace("-", ""),
            60,
        ),
        ("name", [x for x in inventory if x["name"].strip()], lambda x: x["name"], 100),
        (
            "both",
            [x for x in coded if x["name"].strip()],
            lambda x: x["name"] + " " + x["code"],
            60,
        ),
    ]:
        fails = []
        for x in rng.sample(pool, n):
            if x["id"] not in [r["id"] for r in api("search", dict(q=fn(x), limit=500))["items"]]:
                fails.append(x["id"])
        print(label, n - len(fails), n, "misses", len(fails))
        assert not fails
    for q in ["فانوس تويوتا هايس خلفي 2010", "هياس 2014", "هايلوكس 90", "طلمبة ميه نيسان"]:
        count = api("search", dict(q=q))["count"]
        print(q, count)
        assert count
    for quality in ["رصيد مجهول", "سعر ناقص", "كود مكرر"]:
        expected = api("search", dict(q="", quality=quality, limit=20000))["items"]
        rows = list(
            openpyxl.load_workbook(
                io.BytesIO(
                    u.urlopen(base + "/api/report?inventory=1&quality=" + quote(quality)).read()
                ),
                read_only=True,
            ).active.values
        )
        print(quality, len(expected), len(rows) - 1)
        assert len(expected) == len(rows) - 1
    assert (
        len(
            list(
                openpyxl.load_workbook(
                    io.BytesIO(u.urlopen(base + "/api/report?q=absent" + uuid.uuid4().hex).read())
                ).active.values
            )
        )
        == 1
    )


def writes():
    tag = uuid.uuid4().hex[:10]
    code = "QT" + tag
    x = api("change", dict(op="إضافة", item=dict(name="QA " + tag, code=code, price=125, qty=8)))[
        "after"
    ]

    def chat(q, **extra):
        return api("chat", {"text": q, "thread": tag, "continue": True, **extra})

    t = chat("بعت 2 من " + code)["token"]
    assert not chat("أيوه", thread="different", token=t).get("changed")
    assert chat("أيوه", token=t)["changed"]
    assert not chat("أكد", token=t).get("changed")

    def latest():
        return api("history", dict(q=code))["items"][0]

    sale = latest()
    assert sale["kind"] == "بيع" and sale["unit"] == 125 and sale["after"]["qty"] == 6
    chat(code)
    assert "4" in chat("لو خدت اتنين منه هيفضل كام؟")["answer"]

    def row():
        return dict(id=x["id"], rev=latest()["after"]["rev"], qty=1, reviewed=True, cost=10, page=0)

    p = api("prepare", dict(kind="مرتجع", sale=sale["id"], lines=[row()]))
    assert p["total"] == 125
    ret = api("commit", dict(ticket=p["ticket"]))
    for g in (ret["group"], sale["group"]):
        api("revert", dict(group=g))
    assert latest()["after"]["qty"] == 8
    b = dict(
        kind="توريد",
        lines=[row()],
        supplier="QA" + tag,
        number=tag,
        declared=10,
        date="٢٩/١٢/٢٠٢٦",
        pages=[base64.b64encode(uuid.uuid4().bytes).decode() for _ in range(2)],
    )
    reject("prepare", b)
    b["pageReviews"] = [dict(state="reviewed", count=1), dict(state="reviewed", count=0)]
    reject("prepare", b)
    b["pageReviews"][1] = dict(state="empty", reason="شروط الدفع فقط")
    result = api("prepare", b)
    assert result["total"] == 10
    backup = gzip.decompress(u.urlopen(base + "/api/backup").read())
    assert upload("restore", gzip.compress(backup))["restore"]
    data = json.loads(backup)
    for k in ["schema", "checksum"]:
        data.pop(k, None)
    data["bill"].append(dict(id=67438, supplier="QA", lines=[dict(id=-44)]))
    try:
        upload("restore", gzip.compress(json.dumps(data).encode()))
    except urllib.error.HTTPError as e:
        assert e.code == 400
    else:
        raise AssertionError("broken backup")
    for q in [
        "عايز اسطوانة نيسان 27 31 مكروباص",
        "طلمبة مياه نيسان",
        "فيه منه 5 قطع؟",
        "طلمبة زيت",
        "طب فيجو؟",
        "طب 31410-24012؟",
        "بكام ومنه كام؟",
    ]:
        r = chat(q)
        print(q, r.get("entities"), r.get("count"))
        assert r.get("entities", {}).get("code") not in ("5", "27")
    print("PASS invoices, chat sale, return, reversal, backup")


if __name__ == "__main__":
    writes()
    test()
