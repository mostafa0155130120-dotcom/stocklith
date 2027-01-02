"""Disposable two-ledger acceptance run with the real staged order service."""

from pathlib import Path
import os, sys, types, uuid, psycopg
from fastapi.testclient import TestClient
from backend.cloud.app import create_app
from backend.edge.bridge import sync

root = Path(sys.argv[1]).resolve()
assert not (root / "testdata").exists()
sys.path.insert(0, str(root))
sys.argv.append("--test")
sys.modules["offline"] = types.SimpleNamespace(
    capacity=lambda: 8,
    entitlement=lambda home: dict(active=True),
    engine=root,
    profile=lambda home: dict(name="Lab"),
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


api = create_app()
a = TestClient(api, headers={"origin": os.environ["STOCK_ORIGIN"]})
assert a.post("/v1/signup", json=dict(login=uid(), password=uid(), shop="Acceptance")).is_success
b = a.get("/v1/me").json()["branches"][0]["id"]


def send(kind, **kw):
    return a.post("/v1/commands", json=dict(id=uid(), branch=b, kind=kind, confirm=True, **kw))


last = sys.argv[2] == "last"
pid = send(
    "add", item=dict(name="فلتر زيت", qty=1 if last else 10, price="125.50", code="T1")
).json()["payload"]["lines"][0]["product"]
pair = a.post("/v1/devices?counter=true&name=Lab&b=" + b, json={}).json()
device = TestClient(
    api, headers={"authorization": "Bearer " + pair["token"], "x-shop": pair["shop"]}
)


def cycle():
    return sync(s, device, pair)


def request(kind, n, **kwargs):
    item = a.get("/v1/products?b=" + b).json()[0]
    r = send(
        kind,
        lines=[
            dict(
                product=pid,
                qty=n,
                version=item["rev"],
                price_version=item["version"],
                cost=kwargs.pop("cost", None),
            )
        ],
        **kwargs,
    )
    assert r.status_code == 202, r.text
    return r.json()["command"]


def local(n):
    t = s.orders_api.prepare(
        dict(kind="بيع", lines=[dict(id=1, rev=s.parts[1]["rev"], qty=n, reviewed=True)])
    )
    s.orders_api.commit(t["ticket"], counter=True)


def balance(qty, total):
    assert s.parts[1]["qty"] == qty
    data = a.get("/v1/export").json()
    assert data["balances"][0]["qty"] == qty
    assert a.get("/v1/summary?b=" + b).json()["sales"] == total
    return data["events"]


cycle()
if last:
    local(1)
    pending = request("sale", 1)
    assert a.get("/v1/requests").json()[0]["status"] == "waiting"
    s.reload()
    cycle()
    row = a.get("/v1/requests").json()[0]
    assert (
        row["command"] == pending and row["status"] == "rejected" and row["reason"] == "غير متاح"
    ), row
    assert len(balance(0, 12550)) == 2
    print("PASS last item: local 1, web rejected, balance 0, one sale EGP 125.50")
else:
    request("purchase", 4, cost="81.25", supplier="supplier", reference="inv1")
    cycle()
    balance(14, 0)
    local(3)
    s.reload()
    cycle()
    sale = next(e["command"] for e in balance(11, 37650) if e["kind"] == "sale")
    request("price", 0, cost="175")
    cycle()
    ret = request("return", 1, original=sale)
    cycle()
    assert next(e for e in balance(12, 25100) if e["command"] == ret)["payload"]["total"] == 12550
    print("PASS shop day: 10 + 4 - 3 + 1 = 12, net EGP 251.00")
    order = request("sale", 1)

    class Lost:
        def get(self, *args, **kw):
            return device.get(*args, **kw)

        def post(self, path, **kw):
            r = device.post(path, **kw)
            if path.endswith("push"):
                assert r.json()["ack"][0]["id"] == order
                raise ConnectionError("Dropped reply")
            return r

    try:
        sync(s, Lost(), pair)
    except ConnectionError:
        pass
    else:
        raise AssertionError("expected disconnect")
    s.reload()
    for _ in range(10):
        cycle()
    assert len([e for e in balance(11, 42600) if e["command"] == order]) == 1
    assert sum(e.get("webCommand") == order for e in s.logs.values()) == 1
    print("PASS dropped web acknowledgement, 10 retries, one receipt")
