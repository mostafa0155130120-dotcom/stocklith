"""Opt-in V3 bridge. Only run against a disposable local test installation.

The local records log is the durable outbox. Never write directly to a running
shop's data folder. Call with the test server module and an authenticated client.
"""

from uuid import UUID, uuid5
from contextlib import contextmanager
from copy import deepcopy
import threading
from decimal import Decimal
from psycopg.types.json import Jsonb
import httpx


class ReviewRequired(RuntimeError):
    pass


def check(ok, reason):
    if not ok:
        raise ReviewRequired(reason)


def connect(url, credentials):
    from urllib.parse import urlsplit

    parsed = urlsplit(url)
    check(
        parsed.scheme == "https" or (parsed.hostname == "127.0.0.1" and parsed.scheme == "http"),
        "TLS required",
    )
    return httpx.Client(
        base_url=url,
        headers={"Authorization": "Bearer " + credentials["token"], "X-Shop": credentials["shop"]},
        timeout=30,
        trust_env=False,
        follow_redirects=False,
    )


def money(n):
    return float(Decimal(n) / 100) if n is not None else None


def project(p):
    return dict(
        name=p["name"],
        code=p["code"],
        price=money(p["price"]),
        cost=money(p["cost"]),
        qty=p["qty"],
        brand=p["brand"],
        cat=p["category"],
        **{k: p["attrs"].get(k, "") for k in ("origin", "vehicle", "years", "model", "alias")},
    )


def local_groups(logs, since):
    batch = []
    for i in sorted(logs):
        if i <= since:
            continue
        row = logs[i]
        if batch and (not row.get("group") or row.get("group") != batch[-1].get("group")):
            yield batch
            batch = []
        batch.append(row)
    if batch:
        yield batch


def piastres(value):
    amount = Decimal(str(value)) * 100
    check(amount == amount.to_integral_value(), "Fractional piastres require review")
    return int(amount)


def command(rows, state, bills):
    row = rows[0]
    kind = {
        "بيع": "sale",
        "توريد": "purchase",
        "جرد": "count",
        "سعر": "price",
        "أسعار": "price",
        "مرتجع": "return",
    }.get(row.get("kind") or row["op"])
    check(
        kind and all(not e.get("reversed") and not e.get("undoOf") for e in rows),
        "Unsupported local movement. Review before continuing.",
    )
    check(len(rows) == row.get("receiptSize", len(rows)), "Incomplete receipt")
    cmd = dict(
        kind=kind,
        branch=state["branch"],
        confirm=True,
        lines=[],
        id=str(uuid5(UUID(state["installation"]), f"{state['epoch']}:{row['id']}")),
        occurred_at=row.get("occurredAt") or row["time"],
    )
    if row.get("webCommand"):
        check(
            all(
                e.get("webCommand") == row["webCommand"]
                and e.get("webDevice") == state.get("device")
                for e in rows
            ),
            "Different receipt or device",
        )
        cmd["id"] = row["webCommand"]
    if kind == "purchase":
        bill = bills.get(row["id"])
        check(
            bill and bill["key"] == row["invoice"] and not bill.get("reversed"),
            "Purchase record unavailable",
        )
        check(not bill.get("adjustment"), "Adjusted purchase requires reconciliation")
        parts = row.get("invoice", "").partition("/")
        check(parts[0] and parts[2], "Supplier reference missing")
        cmd.update(supplier=parts[0], reference=parts[2])
    if kind == "return":
        original = state["sales"].get(row.get("saleGroup"))
        check(original, "Original sale unavailable")
        cmd["original"] = original
    for e in rows:
        before, after = e["before"], e["after"]
        ref = state["items"].get(str(after["id"]))
        check(ref and before and before["rev"] == ref["local"], "Unmapped or stale local SKU")
        if kind == "count":
            n = after["qty"]
        elif kind == "price":
            n = 0
        else:
            n = (after["qty"] - before["qty"]) * (-1 if kind == "sale" else 1)
            check(n > 0, "Invalid quantity")
        line = dict(product=ref["cloud"], version=ref["rev"], price_version=ref["price_rev"], qty=n)
        if kind in ("purchase", "sale", "return"):
            check(
                e.get("unit") is not None
                and e.get("settledQty") == n
                and e.get("lineTotal") is not None
                and piastres(e["unit"]) * n == piastres(e["lineTotal"]),
                "Local amount mismatch",
            )
        if kind == "price":
            piastres(after["price"])
            line["cost"] = str(after["price"])
        if kind == "purchase":
            line["cost"] = str(e["unit"])
        if kind == "sale":
            check(
                e.get("unit") == before.get("price") == after.get("price"), "Nonstandard sale price"
            )
        cmd["lines"].append(line)
    return cmd


def verify_receipt(cmd, rows, result):
    ack = result.get("ack")
    check(
        not result.get("conflicts") and ack and len(ack) == 1 and ack[0]["id"] == cmd["id"],
        "Movement needs reconciliation",
    )
    payload = ack[0]["payload"]
    lines = payload.get("lines", [])
    check(
        payload.get("branch") == cmd["branch"] and len(lines) == len(rows),
        "Receipt scope or size mismatch",
    )
    kind = cmd["kind"]
    total = 0
    for e, sent, received in zip(rows, cmd["lines"], lines, strict=True):
        check(
            received.get("product") == sent["product"]
            and received.get("qty") == sent["qty"]
            and received.get("before") == e["before"]["qty"]
            and received.get("after") == e["after"]["qty"],
            "Receipt mismatch",
        )
        if kind in ("sale", "return", "purchase"):
            unit = piastres(e["unit"])
            check(
                received.get("cost" if kind == "purchase" else "price") == unit,
                "Receipt unit mismatch",
            )
            total += unit * sent["qty"]
        if kind == "price":
            check(received.get("price") == piastres(e["after"]["price"]), "Price mismatch")
    check(payload.get("total") == total, "Receipt total mismatch")


worker_lock = threading.Lock()


def sync(s, http, pair):
    """Serialize workers, without blocking counter sales during network waits."""
    with worker_lock:
        state = exchange(s, http, pair)
        if pair.get("counter"):
            from .requests import consume

            if consume(s, http, pair, state):
                return exchange(s, http, pair)
        return state


def exchange(s, http, pair):
    check(
        s.testing and s.home.name == "testdata", "Only isolated V3 test installations are enabled"
    )
    with s.lock:
        check((s.home / "shop-id").exists(), "Initialize a test shop first")
        installation = (s.home / "shop-id").read_text()
        epoch = s.home / "sync-store"
        if not epoch.exists():
            import secrets

            epoch.write_text(secrets.token_hex(16))
        s.db.execute("CREATE TABLE IF NOT EXISTS edge_state(id integer primary key, body jsonb)")
        saved = s.db.execute("select body from edge_state where id=1").fetchone()
        state = (
            saved[0]
            if saved
            else dict(
                shop=pair["shop"],
                branch=pair["branch"],
                installation=installation,
                device=pair.get("id"),
                epoch=epoch.read_text(),
                items={},
                local=0,
                cursor=0,
                sales={},
            )
        )
        check(
            (state["shop"], state["branch"], state["installation"], state["epoch"])
            == (pair["shop"], pair["branch"], installation, epoch.read_text()),
            "Different installation, branch or restored epoch",
        )
        if pair.get("counter"):
            check(state.get("device") == pair.get("id"), "Counter binding changed")
        check(saved or not (s.parts or s.logs), "Enrollment requires a blank test installation")

        def persist():
            s.db.execute(
                "insert into edge_state values(1,%s) on conflict(id) do update set body=excluded.body",
                (Jsonb(state),),
            )

        @contextmanager
        def network():
            s.lock.release()
            try:
                yield
            finally:
                s.lock.acquire()
            check(
                installation == (s.home / "shop-id").read_text()
                and state["epoch"] == epoch.read_text(),
                "Counter was restored during sync",
            )

        # New sales can arrive during any round-trip. Never pull over those sales.
        pending = {i: deepcopy(e) for i, e in s.logs.items() if i > state["local"]}
        for rows in local_groups(pending, state["local"]):
            check(
                rows[0]["id"] == state["local"] + 1
                and all(e["id"] == rows[0]["id"] + j for j, e in enumerate(rows)),
                "Gap in local journal",
            )
            cmd = command(rows, state, s.bills)
            with network():
                ack = http.post("/v1/sync/push", json={"commands": [cmd]}).raise_for_status().json()
            check(all(s.logs.get(row["id"]) == row for row in rows), "Journal changed during sync")
            verify_receipt(cmd, rows, ack)
            if cmd["kind"] == "sale" and rows[0].get("group"):
                state["sales"][rows[0]["group"]] = cmd["id"]
            for e in rows:
                ref = state["items"][str(e["after"]["id"])]
                ref["local"] = e["after"]["rev"]
                if cmd["kind"] != "price":
                    ref["rev"] += 1
                if cmd["kind"] in ("price", "purchase"):
                    ref["price_rev"] += 1
            state["local"] = rows[-1]["id"]
            persist()
        with network():
            feed = (
                http.get("/v1/sync/pull", params={"since": state["cursor"]})
                .raise_for_status()
                .json()
            )
        check(
            (feed["shop"], feed["branch"]) == (state["shop"], state["branch"])
            and state["cursor"] <= feed["cursor"] <= feed["high"],
            "Feed mismatch",
        )
        check(max(s.logs, default=0) >= state["local"], "Incomplete local journal")
        if saved and feed["high"] == state["cursor"]:
            return state
        with network():
            snap = http.get("/v1/sync/snapshot").raise_for_status().json()
        if max(s.logs, default=0) > state["local"]:
            return state
        check(max(s.logs, default=0) == state["local"], "Local journal is incomplete")
        check(
            (snap["shop"], snap["branch"]) == (state["shop"], state["branch"])
            and snap["cursor"] >= feed["high"],
            "Snapshot mismatch",
        )
        mapping = {x["cloud"]: int(i) for i, x in state["items"].items()}
        check(set(mapping) <= {p["id"] for p in snap["items"]}, "Remote deletion requires review")
        last = max(s.parts, default=0)
        with s.db.transaction():
            for p in snap["items"]:
                i = mapping.get(p["id"])
                old = s.parts.get(i)
                if not old:
                    last += 1
                    i = last
                else:
                    check(old["rev"] == state["items"][str(i)]["local"], "Unexpected local change")
                attrs = project(p)
                if old and all(old.get(k) == v for k, v in attrs.items()):
                    new = old
                else:
                    new = dict(
                        old
                        or dict(
                            id=i,
                            rev=0,
                            source="Cloud",
                            sub="",
                            minimum=0,
                            place="",
                            note="",
                            family="",
                            alternatives="",
                            fits="",
                        )
                    )
                    new.update(attrs)
                    new["rev"] += 1
                    state["local"] += 1
                    e = dict(
                        id=state["local"],
                        op="استيراد",
                        device="Cloud",
                        time=s.datetime.datetime.now(s.guard.cairo).isoformat(timespec="seconds"),
                        before=old,
                        after=new,
                    )
                    s.put("part", new)
                    s.put("log", e)
                state["items"][str(i)] = dict(
                    cloud=p["id"], rev=p["rev"], price_rev=p["version"], local=new["rev"]
                )
            state["cursor"] = snap["cursor"]
            persist()
        s.reload()
        return state
