import os, uuid, psycopg
from fastapi.testclient import TestClient
from backend.cloud.app import create_app


def uid():
    return str(uuid.uuid4())


def client():
    return TestClient(create_app(), headers={"Origin": os.environ["STOCK_ORIGIN"]})


def account():
    a = client()
    payload = dict(login=uid(), password=uid(), shop="ورشة")
    assert a.post("/v1/signup", json=payload).status_code == 200
    a.b = a.get("/v1/me").json()["branches"][0]["id"]
    return a


def send(a, kind, **kw):
    return a.post("/v1/commands", json=dict(kind=kind, id=uid(), branch=a.b, confirm=True, **kw))


def add(a, code="V1", qty=5):
    r = send(a, "add", item=dict(name="تيل فرامل", code=code, qty=qty, price="12.50", cost="7.21"))
    assert r.status_code == 200, r.text
    return r.json()["payload"]["lines"][0]["product"]


def line(pid, n, v=1, pv=1):
    return dict(product=pid, qty=n, version=v, price_version=pv)


def test_two_shops():
    a, b = account(), account()
    x, y = add(a), add(b)
    assert x != y
    assert b.get("/v1/products?b=" + a.b).status_code == 404
    assert send(b, "sale", lines=[line(x, 1)]).status_code == 404
    assert send(a, "sale", lines=[line(x, 3), line(y, 1)]).status_code == 404
    sale = send(a, "sale", lines=[line(x, 3)])
    assert sale.json()["payload"]["total"] == 3750
    assert send(a, "sale", lines=[line(x, 1)]).status_code == 409
    assert send(a, "price", lines=[dict(line(x, 0, 2), cost="22")]).status_code == 200
    ret = send(a, "return", original=sale.json()["command"], lines=[line(x, 2, 2, 2)])
    assert ret.json()["payload"]["total"] == 2500
    assert (
        send(a, "return", original=sale.json()["command"], lines=[line(x, 2, 3, 2)]).status_code
        == 409
    )
    assert a.get("/v1/products?b=" + a.b).json()[0]["qty"] == 4
    assert b.get("/v1/products?b=" + b.b).json()[0]["qty"] == 5
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        assert not db.execute("select * from stock.products").fetchall()


def test_roles():
    a = account()
    x = add(a)
    for role in ("seller", "viewer", "manager"):
        login = dict(login=uid(), password=uid())
        member = a.post("/v1/staff", json=dict(**login, role=role)).json()
        s = client()
        s.b = a.b
        assert s.post("/v1/login", json=login).status_code == 200
        assert s.get("/v1/export").status_code == 403
        assert ("cost" in s.get("/v1/products?b=" + s.b).json()[0]) == (role == "manager")
        if role == "viewer":
            assert send(s, "sale", lines=[line(x, 1)]).status_code == 403
        assert a.post("/v1/revoke/" + member["id"], json={}).status_code == 200
        assert s.get("/v1/me").status_code == 401


def test_review():
    a = account()
    raw = "name,code,qty,price\nA,X,3,100\nA,X,5,130\nB,Y,٠,١٢٫٥\nC,Z,,\n".encode()
    d = a.post("/v1/preview", content=raw).json()
    assert d["counts"] == dict(conflict=2, ready=2), d
    assert not a.get("/v1/products?b=" + a.b).json()
    url = "/v1/imports/" + d["id"]
    payload = dict(branch=a.b, confirm=True, include=[0, 1])
    assert a.post(url, json=payload).status_code == 409
    payload["include"] = [1]
    out = a.post(url, json=payload)
    assert out.json()["payload"]["count"] == 3
    assert a.post(url, json=payload).json() == out.json()
    assert [i["qty"] for i in a.get("/v1/products?b=" + a.b).json()] == [5, 0, None]


def test_device():
    a = account()
    x, y = add(a), add(a, "B")
    d = a.post("/v1/devices?b=" + a.b + "&name=QA", json={}).json()
    e = client()
    e.headers.update({"authorization": "Bearer " + d["token"], "x-shop": d["shop"]})

    def sale(p, n):
        return dict(kind="sale", branch=a.b, id=uid(), lines=[line(p, n)], confirm=True)

    first, conflict, last = sale(x, 4), sale(x, 2), sale(y, 3)
    result = e.post("/v1/sync/push", json=dict(commands=[first, conflict, last])).json()
    assert len(result["ack"]) == 2 and len(result["conflicts"]) == 1, result
    assert e.post("/v1/sync/push", json=dict(commands=[first])).json()["ack"] == result["ack"][:1]
    first["lines"][0]["qty"] = 1
    assert e.post("/v1/sync/push", json=dict(commands=[first])).json()["conflicts"]
    assert e.get("/v1/sync/pull?since=2").json()["cursor"] == 4
    assert sorted(x["qty"] for x in e.get("/v1/sync/snapshot").json()["items"]) == [1, 2]
    a.post("/v1/revoke/" + d["id"], json={})
    assert e.get("/v1/sync/pull").status_code == 401


def test_report_chat_transfer():
    a = account()
    pid = add(a, qty=2)
    thread = uid()

    def ask(text):
        return a.post("/v1/ask", json=dict(branch=a.b, thread=thread, text=text)).json()["answer"]

    assert "12.50" in ask("تيل فرامل")
    assert "25.00" in ask("بكام اتنين منه")
    assert "لم يتغير" in ask("بيع اتنين")
    assert send(a, "sale", lines=[line(pid, 1)]).status_code == 200
    d = a.get("/v1/summary?b=" + a.b).json()
    assert d["sales"] == 1250 and d["margin"] == 529, d
    dest = a.post("/v1/branches?name=Two", json={}).json()["id"]
    assert send(a, "transfer", destination=dest, lines=[line(pid, 1, 2)]).status_code == 200
    assert a.get("/v1/products?b=" + dest).json()[0]["qty"] == 1


def test_concurrent_sale():
    from concurrent.futures import ThreadPoolExecutor

    a = account()
    x = add(a, qty=1)
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda _: send(a, "sale", lines=[line(x, 1)]).status_code, range(2)))
    assert sorted(codes) == [200, 409]


def test_volume():
    import time

    a = account()
    raw = (
        "name,code,qty,price\n" + "".join(f"فلتر زيت {i},ABC{i},2,32.10\n" for i in range(12000))
    ).encode()
    t = time.monotonic()
    d = a.post("/v1/preview", content=raw).json()
    print("Preview 12000:", round(time.monotonic() - t, 3))
    assert d["counts"] == {"ready": 12000}
    t = time.monotonic()
    result = a.post("/v1/imports/" + d["id"], json=dict(branch=a.b, confirm=True))
    print("Posted 12000:", round(time.monotonic() - t, 3))
    assert result.json()["payload"]["count"] == 12000
    assert a.get("/v1/products?b=" + a.b + "&q=ABC11999").json()[0]["code"] == "ABC11999"
    assert a.get("/v1/summary?b=" + a.b).json()["count"] == 12000


def test_xlsx_and_formula():
    import openpyxl, io
    from backend.cloud.imports import parse
    from fastapi import HTTPException
    import pytest

    w = openpyxl.Workbook()
    for n, sheet in enumerate([w.active, w.create_sheet()]):
        sheet.append(["الصنف", "الكود", "الكمية"])
        sheet.append(["تيل", 42, n + 1])
        sheet["B2"].number_format = "0000"
    buf = io.BytesIO()
    w.save(buf)
    rows = parse(buf.getvalue())
    assert all(x["status"] == "conflict" and x["item"]["code"] == "0042" for x in rows)
    w.active["A2"] = "=1+1"
    buf = io.BytesIO()
    w.save(buf)
    with pytest.raises(HTTPException):
        parse(buf.getvalue())


def test_local_model_guard(monkeypatch):
    from backend.cloud import models
    from backend.cloud.imports import parse
    import httpx

    calls = []

    def fake(url, **kwargs):
        calls.append((url, kwargs["json"]["model"]))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"response": '{"0":"التبريد","1":"invented","2":"الفرامل"}'},
        )

    monkeypatch.setattr(models.httpx, "post", fake)
    rows = parse("name,code,category\nABC,A,\nDEF,B,\nGHI,C,كهرباء".encode())
    monkeypatch.setenv("STOCK_CATEGORIES_MODEL", "external")
    models.suggest(rows)
    assert not calls
    monkeypatch.setenv("STOCK_CATEGORIES_MODEL", "qwen3.5:4b")
    models.suggest(rows)
    assert [r["item"]["category"] for r in rows] == ["التبريد", "غير مصنف", "كهرباء"]
    assert calls == [("http://127.0.0.1:11434/api/generate", "qwen3.5:4b")]
    assert not models.local_query("test")
