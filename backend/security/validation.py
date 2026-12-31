"""Server-side invariants shared by desktop and paired devices."""

import time, datetime, hashlib, json, secrets, re, threading, gzip, base64, os
from collections import defaultdict
from decimal import Decimal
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
    # Derive links only from the original sale selected and checked below.
    b.pop("saleGroup", None)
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


_FINANCIAL = {"بيع": "خصم", "توريد": "زيادة", "مرتجع": "زيادة"}


def _snapshot_matches(actual, expected):
    # The index rebuild attaches an advisory label. It is not stock data.
    def stable(snapshot):
        return {k: v for k, v in snapshot.items() if k not in ("rev", "suggestedCategory")}

    return stable(actual) == stable(expected)


def valid_reversal(event, original):
    """A grouped reversal restores the entire original snapshot, not just the SKU."""
    try:
        if (
            event.get("op") != "تراجع"
            or original.get("op") == "تراجع"
            or type(event.get("undoOf")) is not int
            or event["undoOf"] != original["id"]
            or event["id"] <= original["id"]
            or original.get("undoOf") is not None
            or event.get("kind")
            or event.get("group")
            or event.get("reversed")
            or original.get("group")
            and original.get("reversed") is not True
        ):
            return False
        old, new = event["before"], event["after"]
        start, end = original.get("before"), original["after"]
        kind = original.get("kind")
        if kind in _FINANCIAL:
            if not (
                original.get("group")
                and original.get("reversed") is True
                and original["op"] == _FINANCIAL[kind]
                and start
                and start["id"] == end["id"]
                and start["rev"] + 1 == end["rev"]
            ):
                return False
            direction = -1 if kind == "بيع" else 1
            if (end["qty"] - start["qty"]) * direction <= 0:
                return False
        expected = start or dict(end, archived=True)
        gap = old["rev"] - end["rev"]
        return (
            (gap == 0 or kind == "بيع" and gap > 0 and gap % 2 == 0)
            and new["rev"] == old["rev"] + 1
            and _snapshot_matches(old, end)
            and _snapshot_matches(new, expected)
        )
    except (KeyError, TypeError, AttributeError):
        return False


def _check_order_lines(groups, undone):
    """Require a complete batch and a complete undo, including historical pre-ID undos."""
    used = set()
    receipts = set()
    for group, rows in groups.items():
        first = rows[0]
        stamps = ("receiptAccount", "receiptSize", "counterSale", "postingVersion")
        if any(field in r for r in rows for field in stamps):
            for r in rows:
                if r.get("unit") is not None:
                    check("settledQty" in r and "lineTotal" in r)
                check(isinstance(r.get("time"), str) and isinstance(r["after"].get("brand"), str))
                if "postingVersion" in r:
                    check(type(r["postingVersion"]) is int and r["postingVersion"] == 2)
                check(type(r.get("receiptSize")) is int and r["receiptSize"] == len(rows))
                check(
                    type(r.get("counterSale")) is bool
                    and (not r["counterSale"] or (r.get("kind") == "بيع" and not r.get("uuid")))
                )
                check(
                    all(
                        isinstance(r.get(k), str) and re.fullmatch("[0-9a-f]{64}", r[k])
                        for k in ("receiptAccount", "receipt")
                    )
                )
                check(all(r.get(k) == first.get(k) for k in (*stamps, "time")))
            check(first["receipt"] not in receipts)
            receipts.add(first["receipt"])
        check(len({r["after"]["id"] for r in rows}) == len(rows))
        check(
            all(
                r["id"] == first["id"] + j
                and r.get("kind") == first.get("kind")
                and r.get("receipt") == first.get("receipt")
                and r.get("reversed", False) == first.get("reversed", False)
                and r.get("saleGroup") == first.get("saleGroup")
                for j, r in enumerate(rows)
            )
        )
        check(all((r["id"] in undone) == bool(first.get("reversed")) for r in rows))
        if first.get("reversed"):
            undo = undone[first["id"]]
            key = undo.get("reversalId")
            if key is not None:
                check(isinstance(key, str) and key and key not in used and key not in groups)
                used.add(key)
            check(
                all(
                    undone[r["id"]]["id"] == undo["id"] + j
                    and undone[r["id"]].get("reversalId") == key
                    for j, r in enumerate(rows)
                )
            )


def verify_postings(logs):
    """Check linkage and financial direction independently of the backup checksum."""
    by_id = {row["id"]: row for row in logs}
    check(len(by_id) == len(logs))
    groups = defaultdict(list)
    history = defaultdict(list)
    undone = {}
    sales = {}
    returned = defaultdict(int)
    for row in sorted(logs, key=lambda r: r["id"]):
        check(type(row["id"]) is int and row["id"] > 0)
        unit, group = row.get("unit"), row.get("group")
        if unit is not None:
            price(unit)
        for key in ("occurredAt", "syncedAt"):
            stamp = row.get(key)
            if stamp is not None:
                check(isinstance(stamp, str))
                datetime.datetime.fromisoformat(stamp)
        old, new = row.get("before"), row.get("after")
        for x in [old, new] if old is not None else [new]:
            check(isinstance(x, dict) and type(x.get("id")) is int and x["id"] > 0)
            check(type(x.get("rev")) is int and x["rev"] >= 0)
            check(
                "qty" in x and (x["qty"] is None or type(x["qty"]) is int and 0 <= x["qty"] < 1e9)
            )
        part = new["id"]
        if old is not None:
            check(old["id"] == part and new["rev"] == old["rev"] + 1)
        before = (old or {}).get("qty")
        after = new["qty"]
        check(type(row.get("reversed", False)) is bool)
        check(not row.get("reversed") or group)
        if group is None:
            check(not any(key in row for key in ("receiptAccount", "receiptSize", "counterSale")))
        if group is not None:
            check(isinstance(group, str) and group.strip())
            groups[group].append(row)
        kind = row.get("kind")
        if kind in _FINANCIAL:
            check(group and row.get("op") == _FINANCIAL[kind])
            check(before is not None and after is not None)
            expected = dict(old, qty=after)
            if kind == "توريد":
                expected["cost"] = unit
            # Older releases copied the original sale unit into the cost field for a
            # linked refund. Retain and flag this exact historical footprint only.
            if (
                kind == "مرتجع"
                and "postingVersion" not in row
                and row.get("saleGroup")
                and unit is not None
                and new.get("cost") == unit
            ):
                expected["cost"] = unit
            check(_snapshot_matches(new, expected))
            n = before - after if kind == "بيع" else after - before
            check(n > 0)
            if kind == "بيع":
                check(unit is not None and old.get("price") == unit)
                sales[group, part] = row
            elif kind == "توريد":
                check(unit is not None and new.get("cost") == unit)
            elif row.get("saleGroup"):
                key = row["saleGroup"], part
                sale = sales.get(key)
                check(sale and sale["id"] not in undone and unit == sale["unit"])
                returned[key] += n
                check(returned[key] <= sale["before"]["qty"] - sale["after"]["qty"])
            else:
                check(unit is None)
        else:
            check(unit is None)
        check(not row.get("saleGroup") or kind == "مرتجع")
        if "lineTotal" in row or "settledQty" in row:
            check(kind in _FINANCIAL and unit is not None)
            if "settledQty" in row:
                check(type(row["settledQty"]) is int and row["settledQty"] == n)
            if "lineTotal" in row:
                value = row["lineTotal"]
                check(type(value) in (int, float) and value == float(Decimal(str(unit)) * n))
        if row.get("undoOf") is not None:
            link = row["undoOf"]
            check(type(link) is int and link in by_id and link not in undone)
            original = by_id[link]
            check(valid_reversal(row, original), "عكس الحركة لا يطابق الأصل")
            undone[link] = row
            if original.get("kind") == "مرتجع" and original.get("saleGroup"):
                returned[original["saleGroup"], part] -= (
                    original["after"]["qty"] - original["before"]["qty"]
                )
            if original.get("kind") == "بيع":
                check(not returned[original["group"], part])
                gap = old["rev"] - original["after"]["rev"]
                trail = history[part][-gap:] if gap else []
                check(
                    len(trail) == gap
                    and all(
                        refund["id"] > link
                        and refund.get("kind") == "مرتجع"
                        and refund.get("saleGroup") == original["group"]
                        and undo.get("undoOf") == refund["id"]
                        for refund, undo in zip(trail[::2], trail[1::2])
                    )
                )
        else:
            check(not row.get("reversalId"))
        history[part].append(row)
    _check_order_lines(groups, undone)
    return groups


def _verify_bill(bill, rows):
    """Tie the archived document to the original (possibly reversed) purchase postings."""
    check(rows and rows[0]["id"] == bill["id"] and len(rows) == len(bill["lines"]))
    check(type(bill.get("reversed", False)) is bool)
    check(bill.get("kind", "توريد") == "توريد")
    check(bill.get("reversed", False) == rows[0].get("reversed", False))
    subtotal = Decimal(0)
    for row, line in zip(rows, bill["lines"]):
        check(row.get("kind") == "توريد" and row["after"]["id"] == line["id"])
        check(row["after"]["qty"] - row["before"]["qty"] == line["n"])
        check(row["unit"] == line["unit"] and line.get("op", "زيادة") == "زيادة")
        check("rev" not in line or type(line["rev"]) is int and line["rev"] == row["before"]["rev"])
        check(all(line[k] == row["after"][k] for k in ("name", "brand", "code")))
        check(row.get("documentDate", "") == bill.get("date", ""))
        check(row.get("invoice", "") == bill.get("key", ""))
        subtotal += Decimal(str(line["unit"])) * line["n"]
    check(bill["time"] == rows[0]["time"])
    if bill.get("date"):
        date(bill["date"])
    check(type(bill["total"]) in (float, int) and bill["total"] == float(subtotal))
    declared = bill.get("declared", 0)
    check(type(declared) in (int, float) and 0 <= declared < 1e15)
    adjustment = Decimal(str(bill.get("adjustment", 0)))
    expected = subtotal + adjustment
    check(expected > 0)
    # Old manual purchases store an omitted declaration as zero.
    if declared or adjustment or bill["pages"]:
        check(declared > 0 and abs(Decimal(str(declared)) - expected) < Decimal("0.005"))


def verify(d):
    try:
        _verify_archive(d)
    except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError, IndexError) as ex:
        raise HTTPException(
            400, "بيانات النسخة ناقصة أو غير متطابقة. راجع النسخة في بيئة منفصلة."
        ) from ex


def _verify_archive(d):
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
    groups = verify_postings(d["log"])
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
    purchases = {group for group, rows in groups.items() if rows[0].get("kind") == "توريد"}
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
        check(e["group"] in purchases)
        purchases.remove(e["group"])
        _verify_bill(e, groups[e["group"]])
    check(not purchases, "في حركات توريد بدون مستند مرتبط")
    for e in d["log"]:
        for snapshot in [e["after"]] + ([e["before"]] if e.get("before") else []):
            check(isinstance(snapshot.get("name"), str) and snapshot["name"].strip())
            check(isinstance(snapshot.get("code"), str) and "price" in snapshot)
            for field in ("price", "cost"):
                amount = snapshot.get(field)
                check(amount is None or type(amount) in (float, int) and 0 <= amount < 1e10)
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
        return s.orders_api.receipt(b)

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
