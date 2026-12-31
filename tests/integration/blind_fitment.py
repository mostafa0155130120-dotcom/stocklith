"""Run on a disposable synthetic shop. All expected rows originate from inserts."""

from statistics import median
from time import perf_counter
from uuid import uuid4

from transactions import api

durations = []
tag = "z" + str(uuid4().int % 10**8)
thread = uuid4().hex


def add(title, qty, price, **extra):
    return api(
        "change",
        dict(
            op="إضافة",
            item=dict(
                name=title + " " + tag, code="AUD" + uuid4().hex[:10], qty=qty, price=price, **extra
            ),
        ),
    )["after"]


def ask(text, *expected, contains=""):
    start = perf_counter()
    r = api("chat", {"text": text, "thread": thread, "continue": True})
    durations.append((perf_counter() - start) * 1000)
    assert not r.get("changed") and not r.get("token") and not r.get("batch"), text

    def identity(x):
        return x["id"], x["qty"], x["price"]

    assert sorted(map(identity, r["items"])) == sorted(map(identity, expected)), (
        text,
        r.get("entities"),
        r["answer"],
    )
    assert contains in r["answer"], (text, r["answer"])
    return r


# Model and mount type only in the title. A near-identical model, wrong orientation
# or a conflicting declared model is not acceptable.
left = add("كوبلن داخلي سوزوكي سويفت شمال 2013", 8, 106.25)
add("كوبلن خارجي سوزوكي سويفت شمال 2013", 2, 401)
add("كوبلن داخلي سوزوكي سويفت يمين 2012", 3, 422)
add("كوبلن داخلي سوزوكي سويفت شمال 2013", 2, 450, model="ياريس")
empty = add("كوبلن داخلي سوزوكي سويفت شمال 2013", 0, 133)
add("كوبلن داخلي سوزوكي فيتارا شمال 2013", 6, 992)
q = f"كوبلن جوه للسويفت {tag} يمين ٢٠١٣"
ask(q)
ask("طب الجهة المقابلة؟", left, empty)

ask("بلاش اللي خلص، اللي فاضل بكام", left, contains="106.25")
ask("محتاج منهم سبع، يكفوا؟", left, contains="8")
ask("ثمن الأربعة منهم كام", left, contains="425")
ask("لو بعت خمس منهم هيفضل كام", left, contains="هيفضل 3")
assert api("search", dict(q=left["code"]))["items"][0]["qty"] == 8
manual = api("search", dict(q=q.replace("يمين", "شمال")))
assert {x["id"] for x in manual["items"]} == {left["id"], empty["id"]}

# Change generation and correct a component within one vehicle context.
lamp = add("فانوس ميتسوبيشي لانسر شارك خلفي 2014", 2, 521)
other = add("فانوس ميتسوبيشي لانسر بومة خلفي 2014", 7, 798)
add("فانوس ميتسوبيشي لانسر بومة خلفي 2015", 3, 220)
ask(f"فانوس لانسر شارك ورا 2014 {tag}", lamp)
ask("بلاش الشارك، البومة", other)
ask("ينفع للاتنين ولا لأ", contains="توافق")
ask("طب لو اخدت واحده منه هيفضل كام", other, contains="هيفضل 6")

drive = add("سير دينامو كيا سيراتو 2019", 5, 145)
timing = add("سير كاتينة كيا سيراتو 2019", 6, 408)
add("سير كاتينة كيا ريو 2019", 6, 331)
add("سير كاتينة كيا سيراتو 2016", 6, 514)
ask(f"سير دينامو للسيراتو 2019 {tag}", drive)
ask("قصدي سير كاتينة", timing)
ask("بكام خمس منهم", timing, contains="2040")
ask("لو الزبون خد ٣ بسعر ١٢٣٫٥٠ هيدفع كام؟", contains="370.50")

# Alphanumeric SKU pairs look like competing engine IDs. A compound order needs
# independent SKU choices and quantities, never an immediate inventory write.
pair = [drive, timing]
multi = api(
    "chat", dict(text=f"بعت اتنين {drive['code']} وواحد {timing['code']}", thread=uuid4().hex)
)
assert not multi.get("changed") and not multi.get("token")
assert [(line["item"]["id"], line["qty"]) for line in multi["batch"]] == [
    (drive["id"], 2),
    (timing["id"], 1),
]
for row in pair:
    assert api("search", dict(q=row["code"]))["items"][0]["qty"] == row["qty"]

print(
    "PASS read-only fitment and Egyptian totals",
    len(durations),
    "median/p95 ms",
    round(median(durations), 2),
    round(sorted(durations)[int(len(durations) * 0.95)], 2),
)
