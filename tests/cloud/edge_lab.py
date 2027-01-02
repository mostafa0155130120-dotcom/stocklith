from pathlib import Path
import sys, os, types, psycopg, uuid
from fastapi.testclient import TestClient
from backend.cloud.app import create_app
from backend.edge.bridge import sync, ReviewRequired
import io, openpyxl

root = Path(sys.argv[1]).resolve()
assert root.parent != root and not (root / "testdata").exists()
sys.path.insert(0, str(root))
sys.argv.append("--test")
# Stand in only for unavailable Windows engine startup and optional ONNX ranker.
sys.modules["offline"] = types.SimpleNamespace(
    capacity=lambda: 8,
    entitlement=lambda home: dict(active=True),
    engine=root,
    profile=lambda home: {"name": "Test"},
)
sys.modules["retrieval"] = types.SimpleNamespace()
import server as s

s.db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
s.db.execute("CREATE TEMP TABLE records(kind text,id integer,body jsonb,primary key(kind,id))")
s.db.execute("set search_path=pg_temp")
s.guard.initialize_identity(s.home)
s.rebuild()


def uid():
    return str(uuid.uuid4())


app = create_app()
a = TestClient(app, headers={"origin": os.environ["STOCK_ORIGIN"]})
assert a.post("/v1/signup", json=dict(login=uid(), password=uid(), shop="Edge")).status_code == 200
b = a.get("/v1/me").json()["branches"][0]["id"]


def post(kind, **kwargs):
    r = a.post("/v1/commands", json=dict(id=uid(), kind=kind, branch=b, confirm=True, **kwargs))
    assert r.status_code == 200, r.text
    return r.json()


pid = post("add", item=dict(name="تيل فيرنا امامي", code="T1", qty=7, price="110"))["payload"][
    "lines"
][0]["product"]
pair = a.post("/v1/devices?name=Edge&b=" + b, json={}).json()
http = TestClient(app, headers={"authorization": "Bearer " + pair["token"], "x-shop": pair["shop"]})
sync(s, http, pair)
assert s.parts[1]["qty"] == 7
s.change(dict(id=1, rev=1, op="جرد", n=5))
sync(s, http, pair)
assert http.get("/v1/sync/snapshot").json()["items"][0]["qty"] == 5
post("sale", lines=[dict(product=pid, qty=2, version=2, price_version=1)])
sync(s, http, pair)
assert s.parts[1]["qty"] == 3
ticket = s.orders_api.prepare(
    dict(kind="بيع", lines=[dict(id=1, rev=s.parts[1]["rev"], qty=1, reviewed=True)])
)
s.orders_api.commit(ticket["ticket"], counter=True)
sync(s, http, pair)
sync(s, http, pair)
assert s.parts[1]["qty"] == 2 and http.get("/v1/sync/snapshot").json()["items"][0]["qty"] == 2
assert "220" in s.chat(dict(text="عايز اتنين من دول بكم؟", context=[1]))["answer"]
for reverse in [False, True]:
    wb = openpyxl.Workbook()
    for j, n in enumerate([3, 9] if reverse else [9, 3]):
        sheet = wb.active if not j else wb.create_sheet()
        sheet.append(["code", "name", "qty"])
        sheet.append(["T2", "test", n])
    buf = io.BytesIO()
    wb.save(buf)
    d = s.inventory_service.stage(s, "import", buf.getvalue())
    assert d["count"] == 0 and "تعارض" in d["errors"][0], d
(s.home / "sync-store").write_text(uid())
try:
    sync(s, http, pair)
except ReviewRequired:
    pass
else:
    raise AssertionError("restore epoch ignored")
