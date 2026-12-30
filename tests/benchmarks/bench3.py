"""Offline QA service only. No confirmations are sent."""

from qa3 import req
import time, statistics, json

rows = req("search", dict(q=""))["items"]
assert rows and all(x["name"].startswith("تجربة") for x in rows)
tested = []


def evaluate(text, category, target=None, ctx=None):
    start = time.perf_counter()
    r = req("chat", dict(text=text, context=ctx or []))
    tested.append(
        dict(
            text=text,
            goal=category,
            op=r["op"],
            ok=(category == r["op"]),
            wanted=target,
            hit=target in r["ids"][:3] if target else None,
            seconds=round(time.perf_counter() - start, 3),
            changed=bool(r.get("changed")),
        )
    )
    if len(tested) % 20 == 0:
        print("completed", len(tested), flush=True)
    assert not r.get("changed")


code = [x for x in rows if x["code"].startswith("QA-")]
for x in code:
    for form in [
        "عندنا {}",
        "بكام {}",
        "وريني {}",
        "{} موجود؟",
        "{} عندي",
        "موجود {}",
        "{} بكام؟",
        "عندي {} موجود؟",
        "{}",
        "{} عندنا؟",
    ]:
        evaluate(form.format(x["code"]), "بحث", x["id"])
    for form, op in [
        ("زود تلاتة من #{}", "زيادة"),
        ("بعت اتنين من #{}", "خصم"),
        ("نقص واحدة من #{}", "خصم"),
        ("الزبون خد اتنين من #{}", "خصم"),
        ("استلمت ٤ من #{}", "زيادة"),
    ]:
        evaluate(form.format(x["id"]), op, x["id"])
    evaluate("لو بعت اتنين هيفضل كام؟", "بحث", x["id"], [x["id"]])
for msg in [
    "بقولك إيه",
    "استنى عليا لحظة",
    "عامل إيه",
    "هسألك على حاجة",
    "كنت عايز أسألك",
    "طب استنى",
    "مساء النور",
    "تسلم يا غالي",
    "ازيك يا معلم",
    "ماتشكرين يا ملك",
    "ثانية بس بشوف الورقة",
    "ممكن آخد من وقتك دقيقة",
]:
    evaluate(msg, "دردشة")
print(
    len(tested),
    sum(x["ok"] for x in tested),
    sum(x["hit"] == True for x in tested),
    sum(x["wanted"] != None for x in tested),
    sum(x["changed"] for x in tested),
    statistics.median(x["seconds"] for x in tested),
    max(x["seconds"] for x in tested),
    flush=True,
)
open("qa-results.json", "w", encoding="utf8").write(
    json.dumps(tested, ensure_ascii=False, indent=1)
)
