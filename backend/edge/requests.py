"""Execute one authenticated web request using the staged counter's normal receipt path."""

from decimal import Decimal
from fastapi import HTTPException

KINDS = {"sale": "بيع", "purchase": "توريد", "return": "مرتجع", "price": "أسعار", "count": "جرد"}


def apply(s, state, pair, job):
    from .bridge import check
    from backend.cloud.domain import Command, cents

    check(s.testing and s.home.name == "testdata", "Lab only")
    check(
        (s.home / "sync-store").read_text() == state["epoch"]
        and (s.home / "shop-id").read_text() == state["installation"],
        "Restored while waiting",
    )
    if max(s.logs, default=0) != state["local"]:
        return "defer"
    # Every committed line carries this marker in the very same records transaction.
    if any(r.get("webCommand") == job["command"] for r in s.logs.values()):
        return "defer"
    if job.get("denied"):
        return "permission"
    x = Command.model_validate(job["body"])
    check(
        str(x.id) == job["command"]
        and str(x.branch) == state["branch"]
        and job["device"] == pair["id"],
        "Wrong request scope",
    )
    by_cloud = {r["cloud"]: (int(k), r) for k, r in state["items"].items()}
    order = dict(kind=KINDS[x.kind], lines=[], supplier=x.supplier, number=x.reference)
    if x.kind == "return":
        group = next((g for g, i in state["sales"].items() if i == str(x.original)), None)
        sale = next(
            (
                e
                for e in s.logs.values()
                if group and e.get("group") == group and e.get("kind") == "بيع"
            ),
            None,
        )
        if not sale:
            return "invalid"
        order["sale"] = str(sale["id"])
    for line in x.lines:
        if str(line.product) not in by_cloud:
            return "invalid"
        i, link = by_cloud[str(line.product)]
        local = s.parts[i]
        if x.kind == "sale" and (local["qty"] is None or local["qty"] < line.qty):
            return "stock"
        if (link["local"], link["rev"], link["price_rev"]) != (
            local["rev"],
            line.version,
            line.price_version,
        ):
            return "stale"
        row = dict(id=i, rev=local["rev"], qty=line.qty, reviewed=True)
        if x.kind in ("price", "purchase"):
            amount = cents(line.cost)
            if not amount or (x.kind == "price" and line.qty):
                return "invalid"
            row["price" if x.kind == "price" else "cost"] = float(Decimal(amount) / 100)
        order["lines"].append(row)
    identity = s.principal.set("web-" + job["actor"])
    who = s.actor.set("web-" + job["actor"])
    try:
        ticket = s.orders_api.prepare(order)
        s.orders_api.commit(
            ticket["ticket"],
            journal=dict(webCommand=str(x.id), webActor=job["actor"], webDevice=pair["id"]),
        )
    finally:
        s.actor.reset(who)
        s.principal.reset(identity)
    return "posted"


def consume(s, http, pair, state):
    job = http.post("/v1/sync/next", json={}).raise_for_status().json()
    if not job:
        return False
    with s.lock:
        try:
            result = apply(s, state, pair, job)
        except HTTPException:
            result = "invalid"
    if result not in ("posted", "defer"):
        http.post(
            "/v1/sync/reject/" + job["command"], params={"reason": result}, json={}
        ).raise_for_status()
    return result == "posted"
