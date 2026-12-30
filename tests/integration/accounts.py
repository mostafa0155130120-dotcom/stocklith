"""Exercise real ASGI middleware without opening a database or a port."""

import sys, asyncio, json, secrets

sys.argv.append("--test")
import server as s
from types import SimpleNamespace

s.db = SimpleNamespace(execute=lambda *args: None)
s.put = lambda *args: None
s.license_info = {"active": True}


async def call(path, body=None, cookie=b"", status=200):
    result = []

    async def send(msg):
        result.append(msg)

    sent = False

    async def receive():
        nonlocal sent
        if sent:
            await asyncio.Event().wait()
        sent = True
        return dict(type="http.request", body=json.dumps(body).encode(), more_body=False)

    headers = [
        (b"host", s.url[7:].encode()),
        (b"origin", s.url.encode()),
        (b"content-type", b"application/json"),
        (b"cookie", cookie),
    ]
    await s.app(
        dict(
            type="http",
            asgi={"version": "3.0", "spec_version": "2.4"},
            method="POST" if body is not None else "GET",
            scheme="http",
            server=("127.0.0.1", s.port),
            client=("127.0.0.1", 1),
            path="/api/" + path,
            query_string=b"",
            headers=headers,
            http_version="1.1",
        ),
        receive,
        send,
    )
    assert result[0]["status"] == status, (path, result[0]["status"])
    return dict(result[0]["headers"]).get(b"set-cookie", b"").split(b";")[0]


async def run():
    pw = secrets.token_hex(14)
    await call("info",status=401)
    manager = await call("login", dict(new=pw))
    stale=await call("login",dict(password=pw))
    s.sessions[stale.decode().split("=",1)[1]]["idle"]=0
    await call("version",cookie=stale,status=401)
    await call("staff",dict(name="Ops",role="manager",password=pw),manager)
    ops=await call("login",dict(user="Ops",password=pw))
    await call("staff",cookie=ops,status=403)
    await call("backup",cookie=ops,status=403)
    await call("staff",dict(remove=2),manager)
    await call("staff", status=401)
    await call("staff", dict(name="QA", role="viewer", password=pw), manager)
    other = await call("login", dict(user="QA", password=pw))
    await call("staff", cookie=other, status=403)
    await call("change", {}, other, 403)
    await call("staff", dict(remove=2), manager)
    await call("version", cookie=other, status=401)
    for n in range(7):
        await call("login", dict(password="bad"), status=429 if n == 6 else 400)
    await call("logout", {}, manager)
    await call("version", cookie=manager, status=401)
    print("PASS ASGI sessions, staff permissions, revocation, throttling and logout")


asyncio.run(run())
