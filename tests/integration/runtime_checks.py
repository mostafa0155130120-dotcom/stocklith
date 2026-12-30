"""Import in the isolated runtime. Uses only in-memory records and temporary storage."""

import sys

sys.argv.append("--test")
import server as s, validation, inventory as inv, invoice_reader as v, datetime, io, base64, tempfile, uuid, contextlib
from types import SimpleNamespace
from pathlib import Path
from PIL import Image
from fastapi import HTTPException


def bad(fn):
    try:
        fn()
    except (HTTPException, ValueError):
        return
    raise AssertionError("accepted invalid input")


assert validation.number("١٬٢٥٠٫٥٠") == validation.number("1,250.50") == 1250.5
bad(lambda: validation.verify(dict(part=[], chat=[], bill=[], log=[dict(after=dict(id=7))])))
w = inv.openpyxl.Workbook()
w.active.append([123])
w.active["A1"].number_format = "000000"


def sheet():
    buf = io.BytesIO()
    w.save(buf)
    return list(inv.sheets(buf.getvalue()))[0][1]


assert sheet()[0][0] == "000123"
w.active["B1"] = "=2*3"
bad(sheet)
print("PASS workbook / backup references")
tsv = []
for i, row in enumerate(
    [["Code", "Item", "Qty", "Price", "Total"], ["57-013", "Filter", "٢", "٦٢٥٫٢٥", "١٬٢٥٠٫٥٠"]]
):
    for j, value in enumerate(row):
        tsv.append("5\t1\t1\t1\t%d\t1\t%d\t%d\t40\t30\t95\t%s" % (i, j * 120, i * 60, value))
v.recognize = lambda img: dict(text="Invoice 203\n2026-01-39\nTotal: 1,250.50", tsv="\n".join(tsv))
buf = io.BytesIO()
Image.new("RGB", (800, 600), "white").save(buf, "PNG")
d = v.extract(s, base64.b64encode(buf.getvalue()).decode())
assert d["total"] == "1250.50" and not d["date"] and any("تاريخ" in x for x in d["issues"])
line = d["lines"][0]
assert line["code"] == "57-013" and line["qty"] == 2 and line["cost"] == 625.25, line.keys()
print("PASS simulated OCR arithmetic / metadata")


class Clock(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 31, 0, 5, tzinfo=tz)


inv.datetime = SimpleNamespace(datetime=Clock, timedelta=datetime.timedelta)
sync = next(x.endpoint for x in s.app.routes if x.path == "/api/sync3")
report = next(x.endpoint for x in s.app.routes if x.path == "/api/report")
with tempfile.TemporaryDirectory() as folder:
    s.home = Path(folder)
    validation.initialize_identity(s.home)
    (s.home / "db.key").write_text("test-only")
    s.db = SimpleNamespace(transaction=contextlib.nullcontext)
    s.put = lambda *a: None
    s.access.set("manager")
    s.parts[1] = dict(id=1, name="Test", qty=5, price=20, rev=1, code="T")
    s.index = lambda x: None
    e = dict(
        uuid=str(uuid.uuid4()), id=1, rev=1, op="خصم", n=1, occurredAt="2026-12-30T23:58:00+02:00"
    )
    req = dict(shop=sync({})["shop"], events=[e])
    for i in range(2):
        assert sync(req)["ack"] == [e["uuid"]]
    assert s.parts[1]["qty"] == 4 and len(s.logs) == 1
    book = inv.openpyxl.load_workbook(io.BytesIO(report(start="30/12/2026", end="30/12/2026").body))
    row = list(book.active.values)[1]
    assert row[0].startswith("2026-12-30T23:58") and row[1].startswith("2026-12-31T00:05")
    print("PASS controlled midnight, retry and report")
