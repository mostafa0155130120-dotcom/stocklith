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


post("login", {"password": os.environ["QA_ADMIN"]})
secret = secrets.token_urlsafe(30)
kit = post("recovery", {"phrase": secret})
deny(InvalidTag, recovery.inspect_kit, kit, secret + "x")
deny(InvalidTag, recovery.inspect_kit, kit[:-1] + bytes([kit[-1] ^ 1]), secret)
preview = recovery.inspect_kit(kit, secret)
password = secrets.token_urlsafe(20)
archive = preview["archive"]
deny(ValueError, recovery.restore_new, preview, password, "wrong")
recovery.restore_new(preview, password, archive["shopId"])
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
