"""Synthetic archive validation. Copy beside staged validation.py. Does not start a shop."""

from pathlib import Path
from copy import deepcopy
import sys

ROOT = Path(__file__).resolve().parent
assert (ROOT / "validation.py").is_file(), "Run in the staged QA folder"
sys.path[:0] = [str(ROOT / "runtime" / name) for name in ("main", "lib", "extra")]
import validation as guard
from fastapi import HTTPException


def item(i, qty, rev, **fields):
    return dict(
        id=i,
        qty=qty,
        rev=rev,
        name="QA",
        code="SKU" + str(i),
        brand="",
        cat="X",
        sub="Y",
        price=100,
        **fields,
    )


def event(i, op, old, new, **data):
    return dict(id=i, op=op, time="2026-12-31T14:20:00+02:00", before=old, after=new, **data)


a, b, c = item(1, 10, 1), item(1, 7, 2), item(1, 10, 3)
sale = event(1, "خصم", a, b, kind="بيع", unit=100, group="sale", reversed=True)
undo = event(2, "تراجع", b, c, undoOf=1)
snapshot = dict(part=[c], log=[sale, undo], bill=[], chat=[])
guard.verify(snapshot)
cases = 0


def deny(source, mutation):
    global cases
    altered = deepcopy(source)
    mutation(altered)
    try:
        guard.verify(altered)
    except HTTPException:
        cases += 1
        return
    raise AssertionError(mutation)


for bad in [
    dict(op="زيادة"),
    dict(undoOf=2),
    dict(kind="بيع"),
    dict(after=item(1, 8, 3)),
    dict(before=item(1, 6, 2)),
    dict(after=item(1, 10, 2)),
    dict(after=dict(c, name="Other")),
    dict(before=item(1, 7, 4), after=item(1, 10, 5)),
]:
    deny(snapshot, lambda d: d["log"][1].update(**bad))
for field in ("code", "name", "price", "qty", "rev"):
    deny(snapshot, lambda d: d["log"][0]["after"].pop(field))
for change in [
    dict(reversed=False),
    dict(unit=200),
    dict(op="زيادة"),
    dict(lineTotal=100),
    dict(settledQty=2),
]:
    deny(snapshot, lambda d: d["log"][0].update(**change))
refund = event(
    2,
    "زيادة",
    b,
    item(1, 8, 3),
    kind="مرتجع",
    group="refund",
    saleGroup="sale",
    unit=100,
    reversed=True,
)
cancel = event(3, "تراجع", item(1, 8, 3), item(1, 7, 4), undoOf=2)
chain = dict(
    snapshot,
    part=[item(1, 10, 5)],
    log=[sale, refund, cancel, event(4, "تراجع", item(1, 7, 4), item(1, 10, 5), undoOf=1)],
)
guard.verify(chain)
prior = deepcopy(chain)
prior["log"][1]["after"]["cost"] = 100
prior["log"][2]["before"]["cost"] = 100
guard.verify(prior)
deny(prior, lambda d: d["log"][1]["after"].update(cost=111))
deny(prior, lambda d: d["log"][1].update(postingVersion=2))
deny(chain, lambda d: d["log"][1].update(saleGroup="elsewhere"))
deny(chain, lambda d: d["log"][1].update(unit=101))
deny(chain, lambda d: d["log"][2].update(undoOf=1))

p, q = item(2, 1, 1), item(2, 4, 2, cost=100)
s, t = item(3, 1, 1), item(3, 3, 2, cost=2.5)


def receipt(i, old, new):
    return event(i, "زيادة", old, new, kind="توريد", group="purchase", unit=new["cost"])


def line(new, n):
    return dict(id=new["id"], unit=new["cost"], n=n, name=new["name"], code=new["code"], brand="")


bill = dict(
    id=1,
    supplier="Fixture",
    number="9",
    group="purchase",
    time=sale["time"],
    lines=[line(q, 3), line(t, 2)],
    total=305,
    adjustment=-5,
    declared=300,
    pages=[],
    hashes=[],
)
archive = dict(part=[q, t], log=[receipt(1, p, q), receipt(2, s, t)], chat=[], bill=[bill])
guard.verify(archive)
guard.verify(dict(archive, bill=[dict(bill, adjustment=0, declared=0)]))
guard.verify(dict(archive, bill=[dict(bill, adjustment=2, declared=307)]))
for patch in (
    dict(id=2),
    dict(total=299),
    dict(adjustment=-1000, declared=1),
    dict(adjustment=0, declared=1),
    dict(declared=0),
    dict(group="missing"),
    dict(reversed=True),
    dict(lines=[line(q, 3)]),
    dict(lines=[line(q, 3), line(q, 3)]),
):
    deny(archive, lambda d: d["bill"][0].update(**patch))
deny(archive, lambda d: d["log"].clear())
deny(archive, lambda d: d["bill"].clear())
deny(archive, lambda d: d["log"][1].update(group="wrong"))
deny(archive, lambda d: d["log"][1].update(reversed=True))
deny(archive, lambda d: d["log"][1].update(unit=1))
stamped = deepcopy(archive)
for r in stamped["log"]:
    n = r["after"]["qty"] - r["before"]["qty"]
    r.update(lineTotal=r["unit"] * n, settledQty=n)
    r.update(receiptAccount="a" * 64, receipt="b" * 64, receiptSize=2, counterSale=False)
guard.verify(stamped)
for patch in [
    dict(receiptAccount="c" * 64),
    dict(receiptAccount="x"),
    dict(receiptSize=1),
    dict(receiptSize=2.0),
    dict(counterSale=True),
    dict(counterSale=0),
    dict(time="2026-12-30T00:00:00Z"),
]:
    deny(stamped, lambda d: d["log"][0].update(**patch))
for field in ("counterSale", "lineTotal", "settledQty"):
    deny(stamped, lambda d: d["log"][1].pop(field))
deny(stamped, lambda d: d["log"][1]["after"].update(price=301))
deny(stamped, lambda d: d["log"][1]["after"].pop("brand"))
from types import SimpleNamespace

request = dict(kind="مرتجع", reason="مراجعة استثنائية", saleGroup="forged", lines=[dict(qty=1)])
guard.verify_return(SimpleNamespace(access=SimpleNamespace(get=lambda: "manager")), request)
assert "saleGroup" not in request
print(
    "PASS sale reversal, refund chain, invoice links, signed adjustments and",
    cases,
    "invalid archives",
)

# A damaged in-memory event must never contribute a full financial reversal.
import ledger
from types import SimpleNamespace

broken = dict(undo, op="زيادة", after=item(1, 8, 3))
fake = SimpleNamespace(logs={1: dict(sale, reversed=False), 2: broken}, bills={}, norm=lambda v: v)
audit = ledger.history(fake, 0)
assert audit["summary"]["unknown"] == 1 and audit["summary"]["netSales"] == 300
assert audit["items"][0]["requiresReview"] and audit["items"][0]["lineTotal"] is None
fake.logs[1]["after"] = dict(id=1, rev=2, qty=7, code="X")
assert list(ledger.report(fake))[-1][6] is None

import gzip, json, hashlib, recovery, tempfile

with tempfile.TemporaryDirectory() as tmp:
    old = Path(tmp) / "legacy.gz"
    for fixture, status in [
        (snapshot, "structure-verified"),
        (dict(snapshot, log=list(fake.logs.values())), "needs-isolated-review"),
    ]:
        blob = gzip.compress(json.dumps(fixture).encode())
        old.write_bytes(blob)
        report = recovery.review_backup(old)
        assert report["status"] == status and not report["restoreAllowed"] and not report["trusted"]
        assert hashlib.sha256(old.read_bytes()).digest() == hashlib.sha256(blob).digest()
print("PASS damaged partial reversal excluded, missing Excel values, detached read-only review")
