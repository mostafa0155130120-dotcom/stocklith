"""Run the staged runtime in a new disposable recovery-lab-* folder only."""

from pathlib import Path
import http.cookiejar
import json
import os
import secrets
import subprocess
import sys
import urllib.request as u

root = Path(__file__).resolve().parent
assert root.name.startswith("recovery-lab-") and not (root / "data").exists()
sys.path[:0] = [str(root / "runtime" / name) for name in ("main", "lib", "extra")]
import recovery
from postgres_store import connect
from cryptography.exceptions import InvalidTag

assert recovery.ROOT == root
base = "http://127.0.0.1:18644"
client = u.build_opener(u.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def post(path, data):
    request = u.Request(
        base + "/api/" + path,
        json.dumps(data).encode(),
        headers={"Origin": base, "Content-Type": "application/json"},
    )
    with client.open(request) as response:
        return response.read()


def deny(error, function, *args):
    try:
        function(*args)
    except error:
        return
    raise AssertionError(function.__name__)


# Legacy validation is separate from archive authentication.
from fastapi import HTTPException

sample = dict(
    id=1,
    op="خصم",
    kind="بيع",
    group="test",
    unit=1.25,
    before=dict(id=7, qty=5, price=1.25, rev=1),
    after=dict(id=7, qty=3, price=1.25, rev=2),
    settledQty=2,
    lineTotal=2.5,
)
recovery.guard.verify_postings([sample])
for patch in (
    dict(unit=-1),
    dict(lineTotal=2),
    dict(settledQty=1),
    dict(undoOf=25),
    dict(unit="1.25"),
):
    deny(HTTPException, recovery.guard.verify_postings, [dict(sample, **patch)])

post("login", {"password": os.environ["QA_ADMIN"]})
secret = "عبارة آمنة " + secrets.token_urlsafe(30)
kit = post("recovery", {"phrase": secret})
deny(InvalidTag, recovery.inspect_kit, kit, secret + "x")
deny(InvalidTag, recovery.inspect_kit, kit[:-1] + bytes([kit[-1] ^ 1]), secret)
preview = recovery.inspect_kit(kit, secret)
password = secrets.token_urlsafe(20)
archive = preview["archive"]
deny(ValueError, recovery.restore_new, preview, password, "wrong")
# Exercise the same two-step local pipe as the Windows launcher.
import base64

path = root / "نسخة تجريبية.stocklith"
path.write_bytes(kit)


def send(value):
    return base64.b64encode(str(value).encode()) + b"\n"


def preview_process():
    process = subprocess.Popen(
        [sys.executable, "-X", "utf8", "recovery.py", "--wizard"],
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    process.stdin.write(send(path) + send(secret))
    process.stdin.flush()
    response = base64.b64decode(process.stdout.readline()).decode()
    assert archive["shopId"] in response and secret not in response
    return process


cancel = preview_process()
cancel.communicate(timeout=20)
assert cancel.returncode != 0 and not (root / "data").exists()
process = preview_process()
process.communicate(input=send(password), timeout=120)
assert process.returncode == 0 and (root / "data/recovery-verified").exists()
deny(FileExistsError, recovery.restore_new, preview, password, archive["shopId"])
home = root / "data"
assert (home / "shop-id").read_text() == archive["shopId"]
assert not (home / "devices.json").exists()
db = connect(home, root / "runtime", 18979)
try:
    for kind in ("part", "log", "chat", "bill"):
        rows = db.execute("SELECT body FROM records WHERE kind=%s", (kind,)).fetchall()
        assert sorted([x[0] for x in rows], key=lambda r: r["id"]) == sorted(
            archive[kind], key=lambda r: r["id"]
        )
    (owner,) = db.execute("SELECT body FROM records WHERE kind='config'").fetchall()
    assert owner[0]["uid"] == preview["ownerId"]
    assert recovery.guard.pw(password, owner[0]["salt"]) == owner[0]["hash"]
finally:
    db.close()
    subprocess.run(
        [root / "runtime/native/bin/pg_ctl.exe", "-D", home / "pg", "-m", "fast", "-w", "stop"],
        check=True,
    )
print(
    "PASS encrypted kit, corruption, password, identity, existing install, restart and record equality"
)
