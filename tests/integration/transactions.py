"""Run only against the isolated QA instance on 18643. No real part writes."""

import json, uuid, time, statistics, urllib.request as u, urllib.error, itertools

base = __import__("os").environ.get("MALEK_QA_URL", "http://127.0.0.1:18643")
if base not in ("http://127.0.0.1:18643", "http://127.0.0.1:18644"):
    raise RuntimeError("Use disposable QA port")


def api(path, data=None):
    req = u.Request(
        base + "/api/" + path,
        json.dumps(data).encode() if data != None else None,
        headers={"Origin": base, "Content-Type": "application/json"},
    )
    return json.load(u.urlopen(req, timeout=50))


def authenticate():
    import http.cookiejar, os
    u.install_opener(u.build_opener(u.HTTPCookieProcessor(http.cookiejar.CookieJar())))
    api("login",dict(password=os.environ["QA_ADMIN"]))


authenticate()


def reject(path, payload):
    try:
        api(path, payload)
    except urllib.error.HTTPError as e:
        assert 400 <= e.code < 500, e.code
        return
    raise AssertionError(path)


def transactions():
    def add():
        name = "QA31-" + uuid.uuid4().hex[:10]
        return api(
            "change", dict(op="إضافة", item=dict(name=name, code=name, qty=10, price=80, cost=50))
        )["after"]

    a, b = add(), add()
    for patch in [dict(cost=-999), dict(code=b["code"]), dict(qty=-1), dict(price="BAD")]:
        reject("change", dict(op="تعديل", id=a["id"], rev=a["rev"], item=patch))
    row = dict(id=a["id"], rev=a["rev"], qty=2)
    for patch in [dict(qty=True), dict(qty=200), dict(id=-2), dict(qty=-2), dict(qty="2")]:
        reject("prepare", dict(kind="بيع", lines=[dict(row, **patch)]))
    reject("prepare", dict(kind="مرتجع", lines=[dict(row, qty=5000)]))
    reject("prepare", dict(kind="بيع", lines=[row], date="31/02/2026"))
    reject("prepare", dict(kind="بيع", lines=[row, row]))
    payload = dict(kind="بيع", lines=[row, dict(row, id=b["id"], rev=b["rev"])])
    one, two = [dict(ticket=api("prepare", payload)["ticket"]) for _ in range(2)]
    api("commit", one)
    reject("commit", one)
    reject("commit", two)
    history = api("history", dict(q=a["code"]))["items"]
    assert history[0]["after"]["qty"] == 8
    ret = dict(
        kind="مرتجع",
        sale=str(history[0]["id"]),
        lines=[dict(row, rev=history[0]["after"]["rev"], qty=3)],
    )
    reject("prepare", ret)
    ret["lines"][0]["qty"] = 2
    api("commit", dict(ticket=api("prepare", ret)["ticket"]))
    assert api("history", dict(q=a["code"]))["items"][0]["after"]["qty"] == 10
    print("PASS writes, validation, history, duplicate, stale and returns")


def evaluate():
    delays = []
    errors = []
    count = 0

    def ask(q, **expected):
        nonlocal count
        t = time.monotonic()
        r = api("chat", {"text": q, "thread": thread, "continue": True})
        delays.append(time.monotonic() - t)
        if any(r.get("entities", {}).get(k) != v for k, v in expected.items()):
            errors.append((q, expected, r.get("entities")))
        count += 1

    for i, (part, car) in enumerate(
        itertools.product(
            "رفرف فانوس باب مقص كشاف كبوت حساس فلتر".split(),
            "تويوتا نيسان لانوس فيرنا سوزوكي كيا اوبترا افيو مازدا ياريس".split(),
        )
    ):
        thread = uuid.uuid4().hex
        phrase = ["لو سمحت عندك", "بكام", "متوفر", "محتاج", "عندك", "عايز أشوف"][i % 6]
        ask(f"{phrase} {part} {car} شمال؟", part=part, car=car, side="شمال")
        ask(["طب يمين؟", "قصدي يمين", "واليمين", "يمين"][i % 4], part=part, car=car, side="يمين")
        ask(["أسعارهم إيه؟", "أنواع إيه؟"][i % 2], part=part, car=car, side="يمين")
        ask("طب هوندا؟", part=part, car="هوندا", side="يمين")
    print(
        "slot checks",
        count - len(errors),
        count,
        "median/p95/max",
        statistics.median(delays),
        sorted(delays)[int(count * 0.95)],
        max(delays),
        errors[:3],
    )
    assert not errors


if __name__ == "__main__":
    transactions()
    evaluate()
