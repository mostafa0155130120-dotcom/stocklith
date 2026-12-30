"""Server-side invariants shared by desktop and paired devices."""

import time, datetime, hashlib, json, secrets, re, threading, gzip, base64, os, math
from collections import defaultdict
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pathlib import Path
from zoneinfo import ZoneInfo

cairo = ZoneInfo("Africa/Cairo")
import catalog_search as brain
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def check(ok, msg="راجع البيانات المطلوبة"):
    if not ok:
        raise HTTPException(400, msg)


def date(value):
    if value in (None, ""):
        return ""
    check(isinstance(value, str))
    value = value.strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            d = datetime.datetime.strptime(value, fmt).date()
            check(1900 <= d.year <= 2100, "راجع السنة")
            return d.isoformat()
        except ValueError:
            pass
    raise HTTPException(400, "تاريخ غير صالح. استخدم يوم/شهر/سنة")


from contracts import parse_amount as number


def price(v):
    check(type(v) in (int, float) and 0 < v < 1e10, "السعر لازم يكون أكبر من صفر")


def change(s, b):
    check(isinstance(b, dict))
    if b.get("op") != "إضافة":
        check(type(b.get("id")) == int and type(b.get("rev")) == int, "حدد الصنف وإصداره")
    else:
        check(b.get("id") is None)
    if b.get("op") in ("جرد", "خصم", "زيادة"):
        n = b.get("n")
        check(type(n) == int and (0 if b["op"] == "جرد" else 1) <= n < 10**9, "الكمية غير صالحة")
    for k in ("price", "unit"):
        if k in b and b[k] is not None:
            price(b[k])
    if b.get("op") in ("تعديل", "إضافة"):
        item = b.get("item")
        check(isinstance(item, dict))
        check(
            all(
                isinstance(item[k], str) and len(item[k]) <= 500
                for k in (
                    "name",
                    "code",
                    "brand",
                    "origin",
                    "vehicle",
                    "model",
                    "years",
                    "family",
                    "note",
                    "alias",
                    "fits",
                    "alternatives",
                )
                if k in item and item[k] != None
            )
        )
        old = s.parts.get(b.get("id"), {})
        code = brain.ckey(item.get("code", old.get("code")))
        if code and brain.recode(code) != brain.recode(old.get("code")):
            check(
                not any(
                    brain.recode(k) == brain.recode(code) and k != code for k in brain.catalog.codes
                ),
                "كود شبيه بعد حذف الفواصل. راجع هوية القطعة.",
            )
        if code and code != brain.ckey(old.get("code")):
            check(
                not (brain.catalog.codes.get(code, set()) - {old.get("id")}),
                "الكود مسجل لصنف تاني، راجع الهوية",
            )
        for k in ("price", "cost"):
            if item.get(k) != None and item[k] != old.get(k):
                price(item[k])
        if item.get("minimum") not in (None, ""):
            check(str(item["minimum"]).isdigit(), "اكتب حد التنبيه كعدد صحيح")
    if b.get("op") == "تراجع":
        e = s.logs.get(b.get("event"))
        check(
            e and e["after"]["id"] == b["id"] and not e.get("reversed"), "الحركة غير متاحة للتراجع"
        )


def verify_return(s, b):
    if b.get("kind") != "مرتجع":
        return
    sale = str(b.get("sale") or "").strip()
    reason = str(b.get("reason") or "").strip()
    check(s.access.get() == "manager", "المرتجع للمدير")
    for item in b["lines"]:
        n = item.get("qty")
        check(type(n) == int and n > 0)
        if not sale:
            check(
                len(reason) >= 8 and n <= 5,
                "اكتب رقم حركة البيع أو سبب استثنائي واضح بحد أقصى ٥ قطع لكل صنف",
            )
            continue
        e = s.logs.get(int(sale)) if sale.isdigit() else None
        check(e and e.get("kind") == "بيع" and not e.get("reversed"), "اختار رقم حركة بيع صالحة")
        relevant = [
            x for x in s.logs.values() if x["after"]["id"] == item["id"] and not x.get("reversed")
        ]
        sold = sum(
            x["before"]["qty"] - x["after"]["qty"]
            for x in relevant
            if x.get("group") == e["group"] and x.get("kind") == "بيع"
        )
        returned = sum(
            x["after"]["qty"] - x["before"]["qty"]
            for x in relevant
            if x.get("saleGroup") == e["group"]
        )
        check(n <= sold - returned, "المرتجع أكبر من الكمية المباعة المتبقية")
        b["saleGroup"] = e["group"]
        item["_original"] = next(
            x["unit"] for x in relevant if x.get("group") == e["group"] and x.get("kind") == "بيع"
        )


def digest(payload):
    return hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode()
    ).hexdigest()


def initialize_identity(home: Path) -> None:
    """Immutable installation ID. Unlike sync-store, restore never rotates this."""
    path = home / "shop-id"
    if not path.exists():
        with path.open("x", encoding="ascii") as file:
            file.write(secrets.token_hex(16))
    if not re.fullmatch("[0-9a-f]{32}", path.read_text("ascii")):
        raise RuntimeError("هوية المحل تالفة")


def backup_mac(home: Path, data: dict) -> str:
    import hmac

    return hmac.new(
        (home / "db.key").read_bytes(), b"stocklith-backup:" + digest(data).encode(), hashlib.sha256
    ).hexdigest()


def verify_owner(home: Path, data: dict) -> None:
    check(
        data.get("shopId") == (home / "shop-id").read_text("ascii")
        and secrets.compare_digest(
            str(data.get("seal", "")),
            backup_mac(home, {k: v for k, v in data.items() if k not in ("checksum", "seal")}),
        ),
        "النسخة غير موثقة للمحل ده. النسخ القديمة محتاجة استرجاع معزول ومراجعة المالك",
    )


def snap(s):
    with s.lock:
        d = {k: list(v.values()) for k, v in s.state.items() if k != "config"}
        d.update(
            schema=31,
            shopId=(s.home / "shop-id").read_text("ascii"),
            shop=s.offline.profile(s.home),
            devices=[
                {k: x.get(k) for k in ("id", "name", "role", "until", "remember")}
                for x in s.pairing.devices.values()
            ],
            users=[
                {"id": x["id"], "name": x.get("name", "المدير"), "role": x.get("role", "manager")}
                for x in s.config.values()
            ],
        )
        d["seal"] = backup_mac(s.home, d)
        d["checksum"] = digest(d)
        return gzip.compress(s.pack(d).encode())


def verify_postings(logs):
    """Validate numeric snapshots and reversal references without filling legacy gaps."""
    from decimal import Decimal

    by_id = {row["id"]: row for row in logs}
    seen = set()
    for row in logs:
        unit = row.get("unit")
        if unit is not None:
            price(unit)
        for key in ("occurredAt", "syncedAt"):
            stamp = row.get(key)
            if stamp is not None:
                check(isinstance(stamp, str))
                datetime.datetime.fromisoformat(stamp)
        if row.get("undoOf") is not None:
            link = row["undoOf"]
            check(type(link) is int and link in by_id and link < row["id"] and link not in seen)
            original = by_id[link]
            check(not original.get("undoOf") and original["after"]["id"] == row["after"]["id"])
            seen.add(link)
        before = (row.get("before") or {}).get("qty")
        after = row["after"].get("qty")
        for qty in (before, after):
            check(qty is None or type(qty) is int and qty >= 0)
        if "lineTotal" in row or "settledQty" in row:
            check(before is not None and after is not None and unit is not None)
            n = abs(after - before)
            if "settledQty" in row:
                check(type(row["settledQty"]) is int and row["settledQty"] == n)
            if "lineTotal" in row:
                value = row["lineTotal"]
                check(type(value) in (int, float) and value == float(Decimal(str(unit)) * n))


def verify(d):
    check(
        isinstance(d, dict)
        and all(isinstance(d.get(k), list) for k in ("part", "log", "chat", "bill")),
        "النسخة ناقصة",
    )
    if "schema" in d or "checksum" in d:
        check(d.get("schema") == 31 and all(k in d for k in ("shop", "devices", "users")))
        check(
            secrets.compare_digest(
                d.get("checksum", ""), digest({k: v for k, v in d.items() if k != "checksum"})
            ),
            "بصمة النسخة مختلفة",
        )
        p = d["shop"]
        check(
            isinstance(p, dict)
            and all(
                isinstance(p.get(k), str) for k in ["name", "logo", "color", "activity", "phone"]
            )
        )
        check(
            re.fullmatch("#[a-fA-F0-9]{6}", p["color"])
            and (
                not p["logo"]
                or re.fullmatch("data:image/(jpeg|png|webp);base64,[a-zA-Z0-9+/=]+", p["logo"])
            )
        )
    for table in ("part", "log", "chat", "bill"):
        keys = [r["id"] for r in d[table]]
        check(all(type(i) is int and i > 0 for i in keys) and len(set(keys)) == len(keys))
    verify_postings(d["log"])
    for x in d["part"]:
        check("qty" in x and "price" in x)
        check(x["qty"] is None or type(x["qty"]) is int and x["qty"] >= 0)
        check(x["price"] is None or type(x["price"]) in (float, int) and 0 <= x["price"] < 1e10)
        check(type(x["id"]) == int and x["id"] > 0 and type(x["rev"]) == int and x["rev"] >= 0)
        for k in ("code", "name", "brand", "cat", "sub"):
            check(isinstance(x.get(k), str))
        check(type(x.get("minimum", 0)) == int and x.get("minimum", 0) >= 0)
        if x.get("cost") != None:
            check(type(x["cost"]) in (float, int) and 0 <= x["cost"] < 1e10)
    ids = {x["id"] for x in d["part"]}
    for e in d["log"]:
        check(
            e["after"]["id"] in ids
            and (not e.get("before") or e["before"]["id"] == e["after"]["id"])
        )
    for e in d["chat"]:
        check(isinstance(e.get("text"), str) and isinstance(e.get("answer"), str))
    for e in d["bill"]:
        adjustment = e.get("adjustment", 0)
        check(type(adjustment) in (int, float) and abs(adjustment) < 1e15)
        check(
            isinstance(e["supplier"], str)
            and e["supplier"].strip()
            and isinstance(e["number"], str)
            and e["number"].strip()
        )
        check(isinstance(e["time"], str) and isinstance(e["group"], str) and e["group"])
        check(isinstance(e["lines"], list) and 0 < len(e["lines"]) <= 500)
        check(
            isinstance(e["pages"], list)
            and isinstance(e["hashes"], list)
            and len(e["hashes"]) == len(e["pages"]) <= 12
        )
        for page, h in zip(e["pages"], e["hashes"]):
            check(
                hashlib.sha256(base64.b64decode(page.split(",")[-1], validate=True)).hexdigest()
                == h
            )
        for line in e["lines"]:
            check(
                type(line["id"]) == int
                and line["id"] in ids
                and type(line["n"]) == int
                and line["n"] > 0
            )
            price(line["unit"])
            check(all(isinstance(line[k], str) for k in ("name", "code", "brand")))
        check(
            type(e["total"]) in (int, float)
            and abs(math.fsum(r["unit"] * r["n"] for r in e["lines"]) - e["total"]) < 0.005
        )
    for e in d["log"]:
        check(isinstance(e["op"], str) and isinstance(e["time"], str))
        datetime.datetime.fromisoformat(e["time"])
        check(type(e["after"]["rev"]) == int and isinstance(e["after"]["code"], str))
    for e in d["chat"]:
        check(all(type(i) == int and i in ids for i in e.get("ids", [])))


class Sessions(dict):
    def get(self, key, default=None):
        x = super().get(key)
        if not x or min(x["expires"], x["idle"]) <= time.monotonic():
            self.pop(key, None)
            return default
        return x

    def __contains__(self, k):
        x = super().get(k)
        return bool(x and min(x["expires"], x["idle"]) > time.monotonic())

    def discard(self, k):
        self.pop(k, None)


fails = defaultdict(list)


def pw(value, salt):
    check(isinstance(value, str) and len(value) <= 256)
    return hashlib.scrypt(value.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def login(s, b):
    name = str(b.get("user") or "").strip()
    user = (
        next((x for i, x in s.config.items() if i != 1 and x.get("name") == name), None)
        if name
        else s.config.get(1)
    )
    now = time.monotonic()
    key = name if user else "?"
    hits = fails[key] = [v for v in fails[key] if now - v < 90]
    if len(hits) >= 6:
        raise HTTPException(429, "استنى دقيقة ونص قبل المحاولة تاني")
    if (
        not user
        and (s.config or not b.get("new"))
        or user
        and not secrets.compare_digest(user["hash"], pw(b.get("password", ""), user["salt"]))
    ):
        hits.append(now)
        raise HTTPException(400, "كلمة المرور غلط")
    if b.get("new"):
        check(
            not name and isinstance(b["new"], str) and len(b["new"]) >= 10,
            "راجع اسم المدير وكلمة المرور",
        )
        salt = secrets.token_hex(16)
        user = dict(
            id=1,
            uid=(user.get("uid") or hashlib.sha256(user["salt"].encode()).hexdigest())
            if user
            else secrets.token_hex(16),
            salt=salt,
            hash=pw(b["new"], salt),
        )
        if not s.config and not (s.home / "shop.json").exists():
            s.offline.set_profile(
                s.home,
                {"color": "#08786e", **(b.get("profile") or {})}
                if isinstance(b.get("profile"), dict)
                else {"color": "#08786e"},
            )
        s.put("config", user)
        s.config[1] = user
        s.pairing.stop()
        s.sessions.clear()
    fails.pop(key, None)
    token = secrets.token_urlsafe()
    s.sessions[token] = dict(
        id=user["id"],
        uid=user.get("uid") or hashlib.sha256(user["salt"].encode()).hexdigest(),
        role=user.get("role", "manager"),
        name=name or "المدير",
        expires=now + 8 * 3600,
        idle=now + 1800,
    )
    r = JSONResponse(True)
    r.set_cookie(s.cookie_name, token, max_age=28800, httponly=True, samesite="strict")
    return r


def routes(s):
    app = s.app

    @app.post("/api/receipt")
    def receipt(b: dict):
        check(isinstance(b.get("ticket"), str) and len(b["ticket"]) >= 12)
        h = hashlib.sha256(b["ticket"].encode()).hexdigest()
        with s.lock:
            return dict(count=sum(1 for x in s.logs.values() if x.get("receipt") == h))

    @app.get("/api/staff")
    def staff():
        return [dict(id=i, name=x["name"], role=x["role"]) for i, x in s.config.items() if i != 1]

    @app.post("/api/staff")
    def save_staff(b: dict):
        check(1 in s.config, "فعّل كلمة مرور المدير الأول")
        with s.lock:
            if b.get("remove"):
                i = b["remove"]
                check(type(i) == int and i != 1 and i in s.config)
                s.db.execute("DELETE FROM records WHERE kind='config' and id=%s", (i,))
                s.config.pop(i)
                for token, x in list(s.sessions.items()):
                    if x["id"] == i:
                        s.sessions.pop(token, None)
            else:
                name = str(b.get("name", "")).strip()
                check(
                    2 <= len(name) <= 60
                    and name != "المدير"
                    and all(x.get("name") != name for x in s.config.values()),
                    "اسم الموظف مكرر أو ناقص",
                )
                check(
                    b.get("role") in ("viewer", "seller", "manager")
                    and isinstance(b.get("password"), str)
                    and len(b["password"]) >= 10,
                    "حدد الصلاحية وكلمة مرور ١٠ حروف على الأقل",
                )
                salt = secrets.token_hex(16)
                i = max(s.config) + 1
                x = dict(
                    id=i,
                    uid=secrets.token_hex(16),
                    name=name,
                    role=b["role"],
                    salt=salt,
                    hash=pw(b["password"], salt),
                )
                s.put("config", x)
                s.config[i] = x
        return staff()

    @app.post("/api/history")
    def history(b: dict):
        start = date(b.get("start"))
        end = date(b.get("end"))
        q = s.norm(b.get("q"))
        kind = b.get("kind")
        offset = int(b.get("offset", 0))
        check(offset >= 0)
        from ledger import history as ledger_history

        check(not start or not end or start <= end, "راجع ترتيب التواريخ")
        with s.lock:
            return ledger_history(s, offset, start=start, end=end, q=q, kind=kind)

    @app.get("/api/families")
    def candidates(offset: int = 0):
        check(offset >= 0)
        groups = defaultdict(list)
        for x in list(s.parts.values()):
            if not x.get("family") and not x.get("archived") and x.get("name"):
                groups[
                    tuple(
                        s.norm(x.get(k))
                        for k in ("name", "vehicle", "model", "years", "fits", "sub")
                    )
                ].append(x)
        return sorted(
            [v for v in groups.values() if len(v) > 1],
            key=lambda v: not any(x["qty"] == 0 for x in v),
        )[offset : offset + 40]

    @app.post("/api/families")
    def confirm(b: dict):
        with s.lock:
            rows = b.get("rows", [])
            check(
                b.get("confirm") is True
                and 2 <= len(rows) <= 30
                and len({x["id"] for x in rows}) == len(rows)
            )
            group = secrets.token_hex(10)
            events = []
            with s.db.transaction():
                for row in rows:
                    x = s.parts[row["id"]]
                    check(not x.get("family") and not x.get("archived"))
                    e = s.write_change(
                        dict(op="تعديل", id=x["id"], rev=row["rev"], item=dict(family=group)),
                        max(s.logs, default=0) + 1 + len(events),
                    )
                    events.append(e)
            for e in events:
                s.logs[e["id"]] = e
                s.parts[e["after"]["id"]] = e["after"]
        return True

    @app.exception_handler(HTTPException)
    async def known(request, exc):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    async def invalid(request, exc):
        return JSONResponse(
            {"detail": "راجع الحقول المطلوبة ورقم الصنف ونوع القيمة."}, status_code=400
        )

    for error in (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError):
        app.add_exception_handler(error, invalid)
