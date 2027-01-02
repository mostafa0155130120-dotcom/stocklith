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
    team = a.get("/v1/team").json()
    status = team["devices"][0]
    assert status["last_conflicts"] == 1 and status["cursor"] == 2 and team["sequence"] == 4
    assert "token" not in status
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
    check_volume(12000)


def test_large_catalogue():
    check_volume(50000)


def check_volume(size):
    import time

    a = account()
    raw = (
        "name,code,qty,price\n" + "".join(f"فلتر زيت {i},ABC{i},2,32.10\n" for i in range(size))
    ).encode()
    t = time.monotonic()
    d = a.post("/v1/preview", content=raw).json()
    print("Preview ", size, " seconds:", round(time.monotonic() - t, 3))
    assert d["counts"] == {"ready": size}
    t = time.monotonic()
    result = a.post("/v1/imports/" + d["id"], json=dict(branch=a.b, confirm=True))
    print("Posted ", size, " seconds:", round(time.monotonic() - t, 3))
    assert result.json()["payload"]["count"] == size
    durations = []
    for k in range(21):
        label = f"ABC{size - 1 - k}"
        t = time.monotonic()
        assert a.get("/v1/products?b=" + a.b + "&q=" + label).json()[0]["code"] == label
        durations.append(time.monotonic() - t)
    print("Warm search", size, "p95 ms", round(sorted(durations[1:])[18] * 1000, 2))
    assert a.get("/v1/summary?b=" + a.b).json()["count"] == size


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


def test_money_and_auth_boundaries():
    from backend.cloud.domain import cents
    import pytest
    from fastapi import HTTPException

    assert cents("١٬٢٣٤٫٥٦") == 123456
    for bad in ("1e8", "-2", "3.001", "nan", "12,34", "1_2"):
        with pytest.raises(HTTPException):
            cents(bad)
    c = client()
    assert (
        c.post(
            "/v1/login",
            json={"login": "user", "password": "secret"},
            headers={"origin": "https://invalid.example"},
        ).status_code
        == 403
    )
    assert "secret" not in c.post("/v1/login", json={"login": "user", "password": "secret"}).text
    assert c.get("/ready").status_code == 200
    assert c.get("/v1/me").status_code == 401


def test_purchases_and_replay():
    a = account()
    p = add(a, qty=0)
    data = dict(
        kind="purchase",
        branch=a.b,
        id=uid(),
        supplier="Supplier",
        reference="INV-1",
        confirm=True,
        lines=[dict(line(p, 10), cost="10.30")],
    )
    first = a.post("/v1/commands", json=data)
    assert first.json()["payload"]["total"] == 10300
    assert a.post("/v1/commands", json=data).json() == first.json()
    data["id"] = uid()
    assert a.post("/v1/commands", json=data).status_code == 409
    assert a.get("/v1/summary?b=" + a.b).json()["suppliers"][0]["total"] == 10300
    assert send(a, "add", item=dict(name="test", code="V-1")).status_code == 409


def test_shop_feedback():
    a, b = account(), account()
    draft = a.post("/v1/preview", content=b"name,sku\nWidget,X").json()
    assert a.get("/v1/imports").json()[0]["id"] == draft["id"]
    assert b.get("/v1/imports/" + draft["id"]).status_code == 404
    assert (
        a.post(
            "/v1/imports/" + draft["id"],
            json=dict(branch=a.b, confirm=True, categories={"0": "Store-specific"}),
        ).status_code
        == 200
    )
    for c, expected in [(a, "Store-specific"), (b, "غير مصنف")]:
        x = c.post("/v1/preview", content=b"name,sku\nWidget,Y").json()
        assert x["rows"][0]["item"]["category"] == expected


def test_exclusions_context_and_branch():
    a = account()
    for brand, qty in [("ياباني", 2), ("كوري", 3), ("تايواني", 0)]:
        assert send(
            a,
            "add",
            item=dict(
                name="فلتر زيت", brand=brand, qty=qty, price="12.25", attrs={"vehicle": "فيرنا"}
            ),
        ).is_success
    thread = uid()

    def ask(text, b=None):
        return a.post("/v1/ask", json=dict(branch=b or a.b, thread=thread, text=text)).json()

    assert len(ask("فلتر فيرنا")["ids"]) == 3
    assert len(ask("شيل اللي مش موجود")["ids"]) == 2
    assert len(ask("مش عايز الكوري")["ids"]) == 1
    assert "36.75" in ask("بكام التلات قطع")["answer"]
    b = a.post("/v1/branches?name=Another", json={}).json()["id"]
    assert not ask("بكام", b)["ids"]
    assert not ask("بكام")["ids"]


def test_db_isolation_writes():
    import pytest

    a, b = account(), account()
    x, y = add(a), add(b)
    me, other = (c.get("/v1/me").json()["shop"] for c in (a, b))
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
        with c.transaction():
            c.execute("select set_config('stock.tenant',%s,true)", (me,))
            assert [str(row[0]) for row in c.execute("select id from stock.products")] == [x]
            assert c.execute("update stock.products set price=0 where id=%s", (y,)).rowcount == 0
            assert c.execute("delete from stock.balances where product=%s", (y,)).rowcount == 0
            with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
                c.execute("insert into stock.branches values(%s,%s,'x')", (other, uid()))
            with pytest.raises(psycopg.errors.ForeignKeyViolation), c.transaction():
                c.execute(
                    "insert into stock.balances(shop,branch,product,qty) values(%s,%s,%s,5)",
                    (me, a.b, y),
                )
        assert not c.execute("select id from stock.products").fetchall()


def test_ocr_review():
    import io, shutil, subprocess, pytest
    from PIL import Image, ImageDraw, ImageFont, features
    from pathlib import Path

    font = Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf")
    if not (
        shutil.which("tesseract")
        and font.exists()
        and features.check("raqm")
        and "ara" in subprocess.check_output(["tesseract", "--list-langs"], text=True).split()
    ):
        pytest.skip("Requires Tesseract Arabic, Noto Arabic and PIL with raqm")
    a = account()
    im = Image.new("RGB", (1120, 510), "white")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(font), 66)
    for i, name in enumerate(["فاتورة مشتريات", "فلتر زيت", "تيل فرامل", "1250"]):
        d.text((550, 40 + i * 115), name, font=f, fill="black", anchor="mt")
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    res = a.post("/v1/ocr", content=buf.getvalue()).json()
    assert res["review"] and "1250" in res["draft"] and "فاتورة" in res["draft"]
    assert not a.get("/v1/export").json()["events"]
    assert a.post("/v1/ocr", content=b"invalid").status_code == 422


def test_cursor_reorder_and_resume():
    a = account()
    pid = add(a, qty=150)
    pair = a.post("/v1/devices?b=" + a.b + "&name=Test", json={}).json()
    e = client()
    e.headers.update({"authorization": "Bearer " + pair["token"], "x-shop": pair["shop"]})
    sales = [
        dict(id=uid(), kind="sale", branch=a.b, confirm=True, lines=[line(pid, 1, v)])
        for v in range(1, 102)
    ]

    def send_batch(batch):
        res = e.post("/v1/sync/push", json={"commands": batch})
        assert res.status_code == 200
        return res.json()

    assert len(send_batch([sales[1], sales[0]])["conflicts"]) == 2
    first = send_batch(sales[:100])
    assert len(first["ack"]) == 100
    assert first == send_batch(sales[:100])
    assert len(send_batch(sales[100:])["ack"]) == 1
    page = e.get("/v1/sync/pull").json()
    assert page["cursor"] == 100 and page["high"] == 102
    end = e.get("/v1/sync/pull?since=100").json()
    assert end["cursor"] == 102 and [x["seq"] for x in end["events"]] == [101, 102]
    assert e.get("/v1/sync/pull?since=103").status_code == 409
    assert e.get("/v1/sync/snapshot").json()["items"][0]["qty"] == 49
    export = a.get("/v1/export").json()
    assert len(export["events"]) == 102 and export["balances"][0]["qty"] == 49
    assert sum(r["payload"]["total"] for r in export["events"]) == 101 * 1250


def test_exact_code_and_partial_search():
    a = account()
    add(a, "AB202")
    x = add(a, "AB20")

    def find(q, offset=0):
        return a.get("/v1/products", params={"b": a.b, "q": q, "offset": offset}).json()

    assert [v["id"] for v in find(" ab20 ")] == [x]
    assert len(find("ab2")) == len(find("تيل")) == 2
    assert not find("ab20", 1)


def test_review_resume_scope_and_revision(monkeypatch):
    from backend.cloud import models

    a, b = account(), account()
    monkeypatch.setattr(models, "infer", lambda task, data: {"101": "الفرامل"})
    raw = (
        "name,code,qty\n" + "".join(f"فلتر زيت,F{i},2\n" for i in range(101)) + "Widget,W1,7"
    ).encode()
    preview = a.post("/v1/preview", content=raw).json()
    url = "/v1/imports/" + preview["id"]
    assert preview["mappings"][0]["columns"]["qty"] == "qty"
    focused = a.get(url + "?focus=true").json()
    assert focused["flagged"] == 1 and focused["rows"][0]["index"] == 101
    assert focused["rows"][0]["suggested"] == "local_model"
    assert focused["rows"][0]["raw"]["name"] == "Widget"
    edits = dict(choices={"0": False, "101": True}, categories={"101": "قسم خاص"})
    save = url + "/review"
    assert b.post(save, json=edits).status_code == 404
    assert a.post(save, json=dict(choices={"-1": True})).status_code == 400
    saved = a.post(save, json=edits).json()
    assert saved == dict(revision=1, **edits)
    assert a.get(url + "?start=100").json()["review"] == saved
    assert a.post("/v1/preview", content=raw).json()["review"] == saved
    assert a.post(save, json=edits).status_code == 409
    assert not a.get("/v1/export").json()["events"]
    approval = dict(
        branch=a.b, confirm=True, skip=[0], include=[101], categories=edits["categories"]
    )
    assert a.post(url, json=approval).status_code == 409
    approval.update(revision=1)
    result = a.post(url, json=approval).json()
    assert result["payload"]["count"] == 101
    assert a.post(url, json=approval).json() == result
    assert a.post(save, json=dict(revision=1, **edits)).status_code == 409
    assert a.get("/v1/products?b=" + a.b + "&q=W1").json()[0]["category"] == "قسم خاص"
    assert not b.get("/v1/export").json()["events"]


def test_model_suggestion_requires_opt_in(monkeypatch):
    from backend.cloud import models

    monkeypatch.setattr(models, "infer", lambda task, data: {"0": "الفرامل"})
    a = account()
    preview = a.post("/v1/preview", content=b"name,code\nWidget,1\nFilter,2").json()
    assert (
        a.post("/v1/imports/" + preview["id"], json=dict(branch=a.b, confirm=True)).json()[
            "payload"
        ]["count"]
        == 1
    )
    assert [p["code"] for p in a.get("/v1/export").json()["products"]] == ["2"]


def test_category_audit_and_stale_tab():
    a, b = account(), account()
    pid = add(a)
    aid = a.get("/v1/me").json()["id"]
    stale = {"X-Stock-Account": aid}
    assert b.get("/v1/export", headers=stale).status_code == 401
    assert b.post("/v1/preview", headers=stale, content=b"name\nWidget").status_code == 401
    assert b.post("/v1/logout", headers=stale, json={}).status_code == 401
    assert b.get("/v1/me").is_success
    assert b.get("/v1/products/" + pid + "?b=" + b.b).status_code == 404
    url = "/v1/products/" + pid + "?b=" + a.b
    old = a.get(url).json()
    data = dict(
        id=uid(),
        kind="category",
        branch=a.b,
        confirm=True,
        reference="قسم تجريبي",
        lines=[line(pid, 0)],
    )
    receipt = a.post("/v1/commands", json=data).json()
    assert receipt["payload"]["old_category"] == old["category"]
    assert a.post("/v1/commands", json=data).json() == receipt
    assert a.post("/v1/commands", json=dict(data, id=uid())).status_code == 409
    current = a.get(url).json()
    assert current["category"] == data["reference"] and current["version"] == 2
    assert current["qty"] == old["qty"] and current["rev"] == old["rev"]
    for c in (a, b):
        row = c.post("/v1/preview", content="name,code\nتيل فرامل,VX".encode()).json()["rows"][0]
        assert (row["item"]["category"] == data["reference"]) == (c is a)


def test_device_branch_and_tenant_binding():
    a, b = account(), account()
    x, y = add(a), add(b)
    pair = a.post("/v1/devices?b=" + a.b + "&name=Fixture", json={}).json()
    worker = client()
    worker.headers.update(
        {"authorization": "Bearer " + pair["token"], "x-shop": b.get("/v1/me").json()["shop"]}
    )
    assert worker.get("/v1/sync/snapshot").status_code == 401
    worker.headers.update({"x-shop": pair["shop"]})
    dest = a.post("/v1/branches?name=Another", json={}).json()["id"]
    batch = [
        dict(id=uid(), branch=branch, kind="sale", lines=[line(pid, 1)], confirm=True)
        for branch, pid in [(dest, x), (a.b, y)]
    ]
    out = worker.post("/v1/sync/push", json={"commands": batch}).json()
    assert len(out["conflicts"]) == 2 and not out["ack"]
    a.post("/v1/revoke/" + pair["id"], json={}).raise_for_status()
    assert (
        worker.post("/v1/sync/push", json={"commands": [dict(batch[0], branch=a.b)]}).status_code
        == 401
    )
    for c in (a, b):
        assert c.get("/v1/products?b=" + c.b).json()[0]["qty"] == 5


def test_query_route_fallback_and_no_confirmation(monkeypatch):
    from backend.cloud import models
    import httpx

    calls = []

    def model(url, **kw):
        assert url == "http://127.0.0.1:11434/api/generate"
        assert not kw["trust_env"] and not kw["follow_redirects"]
        calls.append(kw["json"]["model"])
        if calls[-1] == "qwen3.5:2b":
            raise httpx.ConnectError("offline")
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"response": '{"query":"تيل"}'}
        )

    monkeypatch.setattr(models.httpx, "post", model)
    monkeypatch.setenv("STOCK_QUERY_MODEL", "qwen3.5:2b,qwen3.5:4b")
    monkeypatch.setenv("STOCK_CATEGORIES_MODEL", "qwen3.5:4b,unknown")
    assert not models.route("categories")
    assert not models.local_query("فتيل")
    a = account()
    add(a)
    thread = uid()

    def ask(text):
        return a.post("/v1/ask", json=dict(text=text, branch=a.b, thread=thread)).json()

    calls.clear()
    match = ask("محتاج تيل لعربية مجهولة تماما")
    assert calls == ["qwen3.5:2b", "qwen3.5:4b"]
    assert match["route"] == "local_suggestion" and not match["ids"]
    assert not ask("بكام اتنين منه")["ids"]
    assert not ask("تيل 2032")["ids"]
    assert "لم يتغير" in ask("بيعلي اتنين من التيل")["answer"]
    assert len(calls) == 2
    assert len(a.get("/v1/export").json()["events"]) == 1


def test_egyptian_fitment_and_numeric_code():
    a = account()

    def put(code, title, vehicle):
        return send(
            a,
            "add",
            item=dict(code=code, name=title, qty=2, price="140.25", attrs={"vehicle": vehicle}),
        ).json()["payload"]["lines"][0]["product"]

    left = put("L-9", "فانوس خلفي شمال", "كورولا")
    put("L90", "فانوس خلفي يمين", "كورولا")
    put("F2", "فانوس خلفي شمال", "فيرنا")
    numeric = put("125", "فلتر زيت", "لانوس")
    thread = uid()

    def ask(text):
        return a.post("/v1/ask", json=dict(text=text, branch=a.b, thread=thread)).json()

    assert ask("عندك فانوس ورا شمال للكورولا؟")["ids"] == [left]
    assert "280.50" in ask("طب بكام اتنين منه دلوقتي؟")["answer"]
    for code, pid in [("١٢٥", numeric), ("L9", left), ("L-9", left)]:
        result = ask("بكام كود " + code)
        assert result["ids"] == [pid] and "×" not in result["answer"]
    assert not ask("فانوس ورا شمال لسيفيك")["ids"]


def test_pending_conflict_survives_unrelated_ack():
    a, b = account(), account()
    x, y = add(a, "S1"), add(a, "S2")
    d = a.post("/v1/devices?b=" + a.b + "&name=Review", json={}).json()
    worker = client()
    worker.headers.update({"authorization": "Bearer " + d["token"], "x-shop": d["shop"]})

    def sale(pid, v):
        return dict(id=uid(), branch=a.b, kind="sale", confirm=True, lines=[line(pid, 1, v)])

    def push(*commands):
        return worker.post("/v1/sync/push", json={"commands": commands}).json()

    later = sale(x, 2)
    assert push(later)["conflicts"]
    assert push(later)["conflicts"]
    assert push(sale(y, 1))["ack"]
    team = a.get("/v1/team").json()
    assert team["devices"][0]["last_conflicts"] == 0
    assert len(team["conflicts"]) == 1 and team["conflicts"][0]["command"] == later["id"]
    assert not b.get("/v1/team").json()["conflicts"]
    assert len(push(sale(x, 1), later)["ack"]) == 2
    assert not a.get("/v1/team").json()["conflicts"]


def test_counter_last_unit():
    a = account()
    product = add(a, qty=1)
    pair = a.post("/v1/devices?name=QA&counter=true&b=" + a.b, json={}).json()
    e = client()
    e.headers.update({"authorization": "Bearer " + pair["token"], "x-shop": pair["shop"]})
    # An offline journal already contains this sale. The website still sees one.
    sale = dict(kind="sale", id=uid(), branch=a.b, lines=[line(product, 1)], confirm=True)
    web = dict(sale, id=uid())
    pending = a.post("/v1/commands", json=web)
    assert pending.status_code == 202 and pending.json()["status"] == "waiting", pending.text
    assert a.get("/v1/products?b=" + a.b).json()[0]["qty"] == 1
    assert len(a.get("/v1/export").json()["events"]) == 1
    for _ in range(10):
        result = e.post("/v1/sync/push", json=dict(commands=[sale])).json()
        assert len(result["ack"]) == 1 and result["ack"][0]["payload"]["total"] == 1250
    assert a.get("/v1/products?b=" + a.b).json()[0]["qty"] == 0
    assert a.get("/v1/summary?b=" + a.b).json()["sales"] == 1250
    assert a.post("/v1/devices?name=two&counter=true&b=" + a.b, json={}).status_code == 409
    assert a.post("/v1/commands", json=dict(web, lines=[line(product, 2)])).status_code == 409
    assert a.post("/v1/commands", json=web).json()["status"] == "waiting"


def test_invite_redeemed_once(monkeypatch):
    from backend.cloud.store import digest

    code = uid()
    monkeypatch.setenv("STOCK_SIGNUP", "invite")
    monkeypatch.setenv("STOCK_INVITES", digest(code))
    a = client()
    x = dict(login=uid() + "@example.invalid", password=uid(), shop="lab")
    assert a.post("/v1/signup", json=x).status_code == 403
    assert a.post("/v1/signup", json=dict(x, invitation=code)).status_code == 200
    assert (
        client()
        .post("/v1/signup", json=dict(x, login=uid() + "@example.invalid", invitation=code))
        .status_code
        == 409
    )
    b = a.get("/v1/me").json()["branches"][0]["id"]
    assert a.post("/v1/devices?name=legacy&b=" + b, json={}).status_code == 409


def test_pending_permissions_and_cancel():
    a, other = account(), account()
    x = add(a)
    login = dict(login=uid(), password=uid())
    member = a.post("/v1/staff", json=dict(login, role="seller")).json()
    s = client()
    s.post("/v1/login", json=login).raise_for_status()
    s.b = a.b
    pair = a.post("/v1/devices?name=qa&counter=true&b=" + a.b, json={}).json()
    d = client()
    d.headers.update({"authorization": "Bearer " + pair["token"], "x-shop": pair["shop"]})
    req = send(s, "sale", lines=[line(x, 1)]).json()["command"]
    url = "/v1/requests/" + req + "/cancel"
    assert other.get("/v1/requests").json() == []
    assert other.post(url, json={}).status_code == 409
    assert s.post(url, json={}).json()["status"] == "cancelled"
    assert send(s, "sale", lines=[line(x, 2)]).status_code == 202
    a.post("/v1/revoke/" + member["id"], json={}).raise_for_status()
    assert d.post("/v1/sync/next", json={}).json() == {}
    assert [q["status"] for q in a.get("/v1/requests").json()] == ["rejected", "cancelled"]
    assert a.get("/v1/products?b=" + a.b).json()[0]["qty"] == 5


def test_mixed_employee_identity_and_device_freshness():
    a, b = account(), account()
    name = uid()
    staff = []
    for shop in (a, b):
        device = shop.post("/v1/devices?counter=true&name=qa&b=" + shop.b, json={}).json()
        assert shop.get("/v1/counter").json()["seen"] is None
        creds = dict(login=name, password=uid())
        shop.post("/v1/staff", json=dict(creds, role="seller")).raise_for_status()
        assert shop.post("/v1/staff", json=dict(creds, role="viewer")).status_code == 409
        assert client().post("/v1/login", json=creds).status_code == 401
        signed = client()
        creds["shop_id"] = device["shop"]
        signed.post("/v1/login", json=creds).raise_for_status()
        assert signed.get("/v1/me").json()["shop"] == device["shop"]
        d = client()
        d.headers.update({"authorization": "Bearer " + device["token"], "x-shop": device["shop"]})
        d.get("/v1/sync/pull").raise_for_status()
        assert signed.get("/v1/counter").json()["seen"]
        staff.append(creds)
    assert (
        client().post("/v1/login", json=dict(staff[0], shop_id=staff[1]["shop_id"])).status_code
        == 401
    )
