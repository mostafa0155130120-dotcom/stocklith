"""Run in a dedicated synthetic store. Expected IDs come only from inserts."""

from transactions import api, uuid
from statistics import median
from time import perf_counter

tag = "v" + str(uuid.uuid4().int % 10**7)


def insert(car, side, year, brand, qty, price):
    code = "HX-" + uuid.uuid4().hex[:8].upper().translate(str.maketrans("0123456789", "GHIJKLMNOP"))
    return api(
        "change",
        dict(
            op="إضافة",
            item=dict(
                name=f"مقص {side} {car} {year}",
                vehicle=car,
                model=tag,
                years=str(year),
                code=code,
                brand=brand,
                qty=qty,
                price=price,
            ),
        ),
    )["after"]


latencies = []


def ask(text, expected=None):
    t = perf_counter()
    r = api("chat", dict(text=text, thread=thread, **{"continue": True}))
    latencies.append((perf_counter() - t) * 1000)
    assert not r.get("changed") and not r.get("token"), text
    if expected != None:
        got = [(x["id"], x["price"], x["qty"]) for x in r["items"]]
        assert sorted(got) == sorted((x["id"], x["price"], x["qty"]) for x in expected), (
            text,
            got,
            r.get("entities"),
        )
    return r


# New model years prevent collisions across runs.
year = 2030 + int(uuid.uuid4().hex[:6], 16) % 61
for i, car in enumerate(["مازدا", "سوزوكي", "لانسر", "اوبل", "سيفيك", "ياريس", "اوبترا", "بيجو"]):
    thread = uuid.uuid4().hex
    fixture = year + i
    right = insert(car, "يمين", fixture, "ياباني", 11, 638)
    second = insert(car, "يمين", fixture, "تايواني", 0, 190)
    insert(car, "شمال", fixture + 1, "ياباني", 4, 410)
    insert("سكودا", "شمال", fixture, "ياباني", 4, 799)
    ask(f"ممكن مقص شمال لل{car} {tag} موديل {fixture}؟", [])
    ask("قصدي اليمين", [right, second])
    ask("مش عايز التايواني", [right])
    assert "638" in ask("تمنه كام حاليا؟", [right])["answer"]
    assert "11" in ask("عاوز منه تسعه ينفع؟", [right])["answer"]
    assert "8" in ask("لو خدت منه 3 هيفضل كام؟", [right])["answer"]
    sale = api("chat", dict(text="بعت 2 من " + right["code"], thread=thread))
    assert (
        sale.get("token")
        and not sale.get("changed")
        and sale["ids"] == [right["id"]]
        and "1276" in sale["answer"].replace(",", "")
    )
    cancel = api("chat", dict(text="إلغاء", thread=thread, token=sale["token"]))
    assert not cancel.get("changed")
    assert api("search", dict(q=right["code"]))["items"][0]["qty"] == 11
print(
    "PASS independent insert-oracle",
    len(latencies),
    "turns plus 8 proposals/cancels, median/p95 ms",
    median(latencies),
    sorted(latencies)[int(0.95 * len(latencies))],
)
