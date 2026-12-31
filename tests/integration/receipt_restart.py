"""Exercise durable receipts and rejected restore previews on the disposable A store only."""

from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.error
from uuid import uuid4

if os.environ.get("MALEK_QA_URL") != "http://127.0.0.1:18644":
    raise SystemExit("Use synthetic lab A on 18644 only.")
from transactions import api, base, u
from catalog_cases import upload

case = Path(sys.argv[2]).resolve()
if case.suffix != ".receipt-test" or not (case.parent / "testdata/pg").is_dir():
    raise SystemExit("Use an unused .receipt-test file next to the lab A server.")


def create():
    tag = "ROLL-" + uuid4().hex[:8]
    item = api(
        "change",
        dict(op="إضافة", item=dict(name="ترس " + tag, code=tag, qty=15, price=34.25, cost=12)),
    )["after"]
    order = api("prepare", dict(kind="بيع", lines=[dict(id=item["id"], rev=item["rev"], qty=3)]))
    proof = api("commit", dict(ticket=order["ticket"]))
    assert proof["count"] == 1 and proof["total"] == 102.75
    sold = api("search", dict(q=tag))["items"][0]
    api("change", dict(id=item["id"], rev=sold["rev"], op="سعر", price=75))
    with case.open("x", encoding="utf8") as stream:
        json.dump(proof, stream)
    print("Recorded new sale at original price. Restart lab A before verify.")


def check():
    proof = json.loads(case.read_text("utf8"))
    assert api("receipt", {"latest": True}) == proof
    part = api("search", dict(q=proof["lines"][0]["code"]))["items"][0]
    assert part["qty"] == 12 and part["price"] == 75
    version = api("version")
    raw = u.urlopen(base + "/api/backup").read()
    original = json.loads(gzip.decompress(raw))
    assert upload("restore", raw)["restore"]
    for scenario in ("partial", "missing", "orphan", "adjustment"):
        data = deepcopy(original)
        if scenario == "partial":
            source = next(e for e in data["log"] if e.get("group") == proof["group"])
            data["log"].append(
                dict(
                    id=max(e["id"] for e in data["log"]) + 1,
                    op="زيادة",
                    undoOf=source["id"],
                    time=source["time"],
                    before=source["after"],
                    after=dict(source["after"], qty=13, rev=source["after"]["rev"] + 1),
                )
            )
        if scenario == "missing":
            data["log"][-1]["after"].pop("name")
        if scenario == "orphan":
            data["bill"][0]["group"] = "missing"
        if scenario == "adjustment":
            data["bill"][0].update(adjustment=-1000, declared=1)
        # The isolated structure suite exercises the same cases without a seal.
        # The HTTP endpoint must independently reject any altered archive.
        data.pop("checksum")
        data["checksum"] = hashlib.sha256(
            json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()
        try:
            upload("restore", gzip.compress(json.dumps(data).encode()))
        except urllib.error.HTTPError as ex:
            assert ex.code == 400
        else:
            raise AssertionError(scenario)
        assert api("version") == version and api("receipt", {"latest": True}) == proof
    print(
        "PASS restart, exact receipt proof after price change, valid backup, four rejected API previews, unchanged version"
    )


if sys.argv[1] == "record":
    create()
elif sys.argv[1] == "verify":
    check()
else:
    raise SystemExit("record or verify")
