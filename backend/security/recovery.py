"""Owner-authorized, offline reconstruction of an unopened Stocklith installation."""

import datetime
import hashlib
import getpass
import gzip
import io
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT / "runtime" / name) for name in ("main", "lib", "extra")]
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

import validation as guard

MAGIC = b"Stocklith-recovery-1\0"
LIMIT = 350_000_000


def cipher(phrase, salt):
    if not isinstance(phrase, str) or not 16 <= len(phrase.strip()) <= 256:
        raise ValueError("عبارة الاسترداد لازم تكون من ١٦ إلى ٢٥٦ حرف")
    return AESGCM(Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(phrase.encode()))


def export_kit(shop, phrase):
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    aes = cipher(phrase, salt)
    with shop.lock:
        owner = shop.config[1]
        raw = gzip.decompress(shop.snapshot())
        if len(raw) > LIMIT:
            raise ValueError("النسخة أكبر من الحد المسموح")
        data = json.loads(raw)
        guard.verify(data)
        guard.verify_owner(shop.home, data)
        uid = owner.get("uid") or hashlib.sha256(owner["salt"].encode()).hexdigest()
        payload = shop.pack(
            dict(
                archive=data,
                ownerId=uid,
                created=datetime.datetime.now(guard.cairo).isoformat(),
                favorites=sorted(shop.read_favorites()),
            )
        ).encode()
    if len(payload) > LIMIT:
        raise ValueError("النسخة أكبر من الحد المسموح")
    return MAGIC + salt + nonce + aes.encrypt(nonce, gzip.compress(payload), MAGIC)


def inspect_kit(blob, phrase):
    if not blob.startswith(MAGIC) or len(blob) > LIMIT + 1_000_000:
        raise ValueError("Invalid kit")
    raw = blob[len(MAGIC) :]
    compressed = cipher(phrase, raw[:16]).decrypt(raw[16:28], raw[28:], MAGIC)
    with gzip.open(io.BytesIO(compressed)) as stream:
        content = stream.read(LIMIT + 1)
        if len(content) > LIMIT:
            raise ValueError("Oversize kit")
        payload = json.loads(content)
    data = payload["archive"]
    guard.verify(data)
    if (
        data.get("schema") != 31
        or not re.fullmatch("[0-9a-f]{32}", data["shopId"])
        or not re.fullmatch("[0-9a-f]{32,64}", payload["ownerId"])
    ):
        raise ValueError("Invalid identity")
    for key in ("part", "log", "bill", "chat"):
        ids = [x["id"] for x in data[key]]
        if any(type(i) != int or i < 1 for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("Invalid record IDs")
    for x in data["part"]:
        if x.get("qty") is not None and (type(x["qty"]) != int or not 0 <= x["qty"] < 1e9):
            raise ValueError("Invalid stock")
        if x.get("price") is not None and (
            type(x["price"]) not in (int, float) or not 0 <= x["price"] < 1e10
        ):
            raise ValueError("Invalid price")
    return payload


def restore_new(payload, password, confirmation):
    """Stage PostgreSQL under a sibling path. Publish only to an absent data path."""
    from postgres_store import connect

    data = payload["archive"]
    dest = ROOT / "data"
    if dest.exists() or dest.is_symlink() or (ROOT / "opening.gz").exists():
        raise FileExistsError("Use a new unopened installation only")
    if confirmation != data["shopId"] or not 10 <= len(password.strip()) <= 256:
        raise ValueError("Check identity and password")
    stage = Path(tempfile.mkdtemp(prefix="pending-recovery-", dir=ROOT))
    tools = ROOT / "runtime"
    salt = secrets.token_hex(16)
    owner = dict(id=1, uid=payload["ownerId"], salt=salt, hash=guard.pw(password, salt))
    (stage / "shop-id").write_text(confirmation, "ascii")
    (stage / "sync-store").write_text(secrets.token_hex(16), "ascii")
    (stage / "shop.json").write_text(json.dumps(data["shop"]), "utf8")
    (stage / "classification-v2").touch()
    fav = hashlib.sha256(owner["uid"].encode()).hexdigest()
    (stage / f"favorites-{fav}.json").write_text(json.dumps(payload["favorites"]))
    db = None
    try:
        db = connect(stage, tools, 18979)
        with db.transaction():
            with db.cursor().copy("COPY records FROM STDIN") as cp:
                for kind in ("part", "log", "chat", "bill", "config"):
                    for row in [owner] if kind == "config" else data[kind]:
                        cp.write_row((kind, row["id"], json.dumps(row, allow_nan=False)))
            for kind in ("part", "log", "chat", "bill"):
                wanted = {x["id"]: x for x in data[kind]}
                for row_id, body in db.execute(
                    "SELECT id,body FROM records WHERE kind=%s", (kind,)
                ):
                    if wanted.pop(row_id, None) != body:
                        raise RuntimeError("Recovery verification failed")
                if wanted:
                    raise RuntimeError("Recovery missing records")
    finally:
        if db is not None:
            db.close()
        if (stage / "pg/postmaster.pid").exists():
            subprocess.run(
                [tools / "native/bin/pg_ctl.exe", "-D", stage / "pg", "-m", "fast", "-w", "stop"],
                check=True,
            )
    (stage / "recovery-verified").write_text(datetime.datetime.now(guard.cairo).isoformat())
    # Windows rename fails if a concurrent first run has created the destination.
    if dest.exists():
        raise FileExistsError("Installation opened during recovery")
    stage.rename(dest)


def wizard():
    """Single local process. No passwords on disk, in arguments or in the preview."""
    import base64

    def receive():
        line = sys.stdin.buffer.readline(65536)
        if not line:
            raise SystemExit(1)
        return base64.b64decode(line.strip(), validate=True).decode("utf8")

    path = Path(receive())
    if path.stat().st_size > LIMIT + 1_000_000:
        raise SystemExit(1)
    bundle = inspect_kit(path.read_bytes(), receive())
    data = bundle["archive"]
    name = " ".join(data["shop"]["name"].split())[:120]
    preview = (
        f"{name}\n{data['shopId']}\n{bundle['created']}\n"
        f"{len(data['part'])} صنف • {len(data['log'])} حركة • {len(data['bill'])} مستند"
    )
    print(base64.b64encode(preview.encode()).decode(), flush=True)
    restore_new(bundle, receive(), data["shopId"])


def review_backup(path):
    """Detached diagnostics only. No secret material, database, or write access needed."""
    with gzip.open(path, "rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Oversize backup")
    data = json.loads(raw)
    tables = ("part", "log", "chat", "bill")
    if not isinstance(data, dict) or not all(isinstance(data.get(k), list) for k in tables):
        raise ValueError("Missing tables")
    report = dict(counts={k: len(data[k]) for k in tables}, trusted=False, restoreAllowed=False)
    invalid = []
    for i, row in enumerate(data["log"], start=1):
        if not isinstance(row, dict):
            invalid.append(i)
            continue
        for x in (row.get("after"), row.get("before") or row.get("after")):
            if not isinstance(x, dict) or not {
                "id",
                "rev",
                "qty",
                "name",
                "code",
                "price",
            }.issubset(x):
                invalid.append(i)
                break
    report["incompleteMovementRows"] = invalid[:50]
    report["incompleteMovementCount"] = len(invalid)
    try:
        guard.verify(data)
    except Exception:
        report["status"] = "needs-isolated-review"
    else:
        report["status"] = "structure-verified"
    return report


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--inspect-backup":
        try:
            report = review_backup(Path(sys.argv[2]))
        except Exception:
            raise SystemExit(
                "Unreadable or incomplete file. Keep it isolated for review."
            ) from None
        print(json.dumps(report))
        if report["status"] != "structure-verified":
            raise SystemExit(2)
        return
    if len(sys.argv) != 2:
        raise SystemExit("Pass one encrypted Stocklith kit path")
    path = Path(sys.argv[1])
    if path.stat().st_size > LIMIT + 1_000_000:
        raise SystemExit("Kit too large")
    try:
        bundle = inspect_kit(path.read_bytes(), getpass.getpass("Recovery phrase: "))
    except Exception:
        raise SystemExit("Wrong phrase, damaged kit or incompatible schema") from None
    d = bundle["archive"]
    print(bundle["created"], ascii(d["shop"]["name"]), d["shopId"])
    print({k: len(d[k]) for k in ("part", "log", "chat", "bill")})
    print("Stop the previous installation first. Recreate staff, activate and pair devices again.")
    code = input("Confirm by typing the full shop ID: ").strip()
    password = getpass.getpass("New owner password: ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords differ")
    restore_new(bundle, password, code)
    print("Restored and verified record counts. Keep the old installation offline.")


if __name__ == "__main__":
    wizard() if sys.argv[1:] == ["--wizard"] else main()
