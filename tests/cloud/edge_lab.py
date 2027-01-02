from pathlib import Path
import sys, os, types, psycopg, uuid
from fastapi.testclient import TestClient
from backend.cloud.app import create_app
from backend.edge.bridge import connect, sync, ReviewRequired
import socket, threading, time, httpx, uvicorn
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
    profile=lambda home: dict(name="Test", logo="", activity="", phone="", color="#08786e"),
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


def serve(port=0, application=app):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(application, log_level="error", access_log=False))
    worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    worker.start()
    for _ in range(200):
        if server.started:
            return server, worker, port
        time.sleep(0.025)
    raise AssertionError("Loopback server unavailable")


def stop():
    server.should_exit = True
    worker.join(timeout=5)
    assert not worker.is_alive()


server, worker, port = serve()
http = connect(f"http://127.0.0.1:{port}", pair)
sync(s, http, pair)
assert s.parts[1]["qty"] == 7
stop()
s.change(dict(id=1, rev=1, op="جرد", n=5))
try:
    sync(s, http, pair)
except httpx.TransportError:
    pass
else:
    raise AssertionError("Offline push unexpectedly succeeded")
s.reload()
assert s.parts[1]["qty"] == 5
server, worker, port = serve(port)
sync(s, http, pair)
assert http.get("/v1/sync/snapshot").json()["items"][0]["qty"] == 5
post("sale", lines=[dict(product=pid, qty=2, version=2, price_version=1)])
sync(s, http, pair)
assert s.parts[1]["qty"] == 3
ticket = s.orders_api.prepare(
    dict(kind="بيع", lines=[dict(id=1, rev=s.parts[1]["rev"], qty=1, reviewed=True)])
)
s.orders_api.commit(ticket["ticket"], counter=True)


class LostResponse:
    def post(self, *args, **kwargs):
        http.post(*args, **kwargs).raise_for_status()
        raise ConnectionError("synthetic lost reply")


try:
    sync(s, LostResponse(), pair)
except ConnectionError:
    pass
else:
    raise AssertionError("missing simulated disconnect")
s.reload()


class BadTotal:
    def post(self, *args, **kwargs):
        res = http.post(*args, **kwargs).raise_for_status()
        received = res.json()
        received["ack"][0]["payload"]["total"] += 1
        return httpx.Response(200, request=res.request, json=received)


def paused(client):
    try:
        sync(s, client, pair)
    except ReviewRequired:
        return
    raise AssertionError("Expected a pause for review")


paused(BadTotal())
s.reload()
sync(s, http, pair)
sync(s, http, pair)
assert len([e for e in a.get("/v1/export").json()["events"] if e["kind"] == "sale"]) == 2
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
# An overlapping offline stock count must not block behind a network round trip
# or be overwritten by an unrelated remote catalogue update.
from concurrent.futures import ThreadPoolExecutor

post("add", item=dict(name="Filter", code="F99", qty=1, price="15"))


class BusyCounter:
    def get(self, path, **kwargs):
        r = http.get(path, **kwargs)
        if path.endswith("snapshot"):

            def count():
                with s.lock:
                    s.change(dict(id=1, rev=s.parts[1]["rev"], op="جرد", n=8))

            pool = ThreadPoolExecutor(max_workers=1)
            try:
                pool.submit(count).result(timeout=4)
            finally:
                pool.shutdown(wait=False)
        return r


sync(s, BusyCounter(), pair)
assert s.parts[1]["qty"] == 8
sync(s, http, pair)
assert len(s.parts) == 2 and s.parts[1]["qty"] == 8
assert sorted(p["qty"] for p in http.get("/v1/sync/snapshot").json()["items"]) == [1, 8]


def commit(kind, qty, **kw):
    ticket = s.orders_api.prepare(
        dict(
            kind=kind,
            lines=[dict(id=1, rev=s.parts[1]["rev"], qty=qty, reviewed=True, cost=81.25)],
            **kw,
        )
    )
    s.orders_api.commit(ticket["ticket"], counter=True)


sale_id = next(e["id"] for e in s.logs.values() if e.get("kind") == "بيع")
commit("مرتجع", 1, sale=str(sale_id))
commit("توريد", 2, supplier="QA", number="Inv43")
sync(s, http, pair)
snap = http.get("/v1/sync/snapshot").json()
item = next(x for x in snap["items"] if x["id"] == pid)
assert item["qty"] == 11 and item["cost"] == 8125
s.change(dict(id=1, rev=s.parts[1]["rev"], op="جرد", n=7))
post("sale", lines=[dict(product=pid, qty=1, version=item["rev"], price_version=item["version"])])
paused(http)
s.reload()
paused(http)
assert s.parts[1]["qty"] == 7
assert next(x for x in http.get("/v1/sync/snapshot").json()["items"] if x["id"] == pid)["qty"] == 10
assert a.get("/v1/team").json()["devices"][0]["last_conflicts"] == 1
http.close()
stop()
(s.home / "sync-store").write_text(uid())
try:
    sync(s, http, pair)
except ReviewRequired:
    pass
else:
    raise AssertionError("restore epoch ignored")

# Exercise the real offline archive on the mixed journal, outside any installed root.
import recovery, secrets
from cryptography.exceptions import InvalidTag

(s.home / "db.key").write_bytes(secrets.token_bytes(32))
(s.home / "shop.json").write_text("{}")
admin = secrets.token_urlsafe(24)
s.login({"new": admin})
phrase = secrets.token_urlsafe(32)
kit = recovery.export_kit(s, phrase)
archive = recovery.inspect_kit(kit, phrase)["archive"]
assert len(archive["part"]) == len(s.parts) and len(archive["log"]) == len(s.logs)
for data, key in [(kit[:-1] + bytes([kit[-1] ^ 1]), phrase), (kit, phrase + "x")]:
    try:
        recovery.inspect_kit(data, key)
    except InvalidTag:
        continue
    raise AssertionError("Invalid recovery kit accepted")

if os.getenv("STOCK_COUNTER_VISION"):
    import subprocess, shutil

    # Run the unopened-install recovery algorithm with PostgreSQL's Linux binaries.
    # This covers database readback and the existing-destination guard, not Windows.
    native = s.tools / "native/bin"
    native.mkdir(parents=True)
    assert recovery.ROOT == root and not (root / "data").exists()
    (native / "pg_ctl.exe").symlink_to(shutil.which("pg_ctl"))
    # Keep this second temporary server TCP loopback only, just like check_hybrid.
    init = native / "initdb.exe"
    init.write_text('#!/bin/sh\nexec initdb -c unix_socket_directories= "$@"\n')
    init.chmod(0o700)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 28979))
    payload = recovery.inspect_kit(kit, phrase)
    fresh = secrets.token_urlsafe(24)
    recovery.restore_new(payload, fresh, archive["shopId"])
    restored = root / "data"
    assert (restored / "shop-id").read_text() == archive["shopId"]
    assert (restored / "sync-store").read_text() != (s.home / "sync-store").read_text()
    try:
        recovery.restore_new(payload, fresh, archive["shopId"])
    except FileExistsError:
        pass
    else:
        raise AssertionError("Recovery replaced an existing installation")
    print("PASS temporary offline recovery, rotated epoch and existing-root refusal", flush=True)
    modules = Path(os.environ["STOCK_COUNTER_VISION"]) / "node_modules"
    languages = s.tools / "languages"
    languages.mkdir(parents=True)
    for lang in ("ara", "eng"):
        name = f"{lang}.traineddata.gz"
        shutil.copy2(
            modules / "@tesseract.js-data" / lang / "4.0.0_best_int" / name, languages / name
        )
    for asset in (
        "tesseract.js/dist/tesseract.min.js",
        "tesseract.js/dist/worker.min.js",
        "tesseract.js-core/tesseract-core-lstm.wasm.js",
    ):
        dest = s.tools / "vision/node_modules" / asset
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(modules / asset, dest)

    project = Path(__file__).resolve().parents[2]
    # Bind the exact port first. Refuse to run if anything else is listening.
    assert s.testing and s.port == 18643 and s.url == "http://127.0.0.1:18643"
    server, worker, port = serve(s.port, s.app)
    try:
        env = dict(os.environ, QA_ADMIN=admin, MALEK_QA_URL=s.url)
        for case in ("counter", "field_orders", "offline"):
            subprocess.run(
                ["node", f"tests/e2e/{case}.cjs"], cwd=project, env=env, check=True, timeout=100
            )
        for suite in ("transactions", "blind_fitment", "fitment_oracle"):
            subprocess.run(
                [sys.executable, f"tests/integration/{suite}.py"],
                cwd=project,
                env=env,
                check=True,
                timeout=120,
            )
    finally:
        stop()
