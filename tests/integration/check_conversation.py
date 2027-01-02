"""Offline regressions for conversational routing, confirmations and draft cancellation."""

import sys

sys.argv.append("--test")
import server as s

s.guard.initialize_identity(s.home)

s.put = lambda *a: None
s.generate = lambda *args: dict(answer="أنا سامعك، كمل.")
for i, name in enumerate(("فلتر زيت", "فانوس خلفي", "فلتر هواء"), 1):
    s.parts[i] = s.make(
        dict(
            id=i,
            name=name,
            code=f"QA{i}",
            qty=7,
            store=0,
            price=100 + i,
            brand="ياباني",
            source="demo",
            note="",
            place="",
            review="",
        )
    )
s.rebuild()


def forbidden(*a, **kw):
    raise AssertionError("unexpected stock access")


search = s.search
s.search = s.change = forbidden
greetings = [
    "عامل ايه",
    "عامل إيه يا ملك؟",
    "إزيك يا باشا",
    "يا ملك عامل ايه",
    "انت عامل ايه",
    "اخبارك ايه",
    "ازيك انت",
    "اهلا",
    "انت معايا",
    "عامل ايه النهارده",
    "السلام عليكم ورحمة الله وبركاته",
    "صباح الخير",
    "صباح الفل",
    "مساء النور",
    "مساء الخير",
    "شكرا",
    "تسلم يا ملك",
    "طب انت مين",
    "انت اسمك ايه",
    "اسمك ايه",
    "انا تمام",
    "زي الفل",
    "الحمد لله",
    "تمام",
    "اه",
    "عامل ايه انت",
    "عامل ايه يا باشا",
    "كله تمام",
    "هاي",
    "hello",
    "سلام",
    "يومك عامل ايه",
    "قول نكتة",
    "نتكلم شوية",
    "انت فين",
    "اطمن عليك",
    "ممكن اسالك سؤال",
    "انت سامعني",
    "عايز اتكلم معاك",
    "عامل ايه يا كبير",
    "عامل ايه ياملك",
    "احكيلي حكاية",
    "يا ملك ازيك يا صاحبي",
    "انا مضايق",
    "انت بتحب ايه",
    "عايز ادردش",
    "ايه الدنيا",
    "انا زهقان",
    "مساء الفل يا باشا",
    "شكرا جدا",
]
for text in greetings:
    try:
        row = s.chat(dict(text=text, context=[1, 2]))
        assert (
            row["answer"]
            and row["ids"] == [1, 2]
            and not row["items"]
            and not row.get("token")
            and row["op"] == "دردشة"
        )
    except Exception as e:
        raise AssertionError(text) from e
print("No search, no edits, preserved context", len(greetings))
s.search = search
assert "21 قطعة" in s.chat(dict(text="ممكن تقولي عندي كم قطعة من النوع الياباني"))["answer"]
assert "7 قطعة" in s.chat(dict(text="عندي كام قطعة ياباني", context=[1]))["answer"]
assert (
    "21 قطعة"
    in s.chat(dict(text="عندي كام قطعة ياباني", context=[1], contextIsSelection=False))["answer"]
)
assert "7 قطعة" in s.chat(dict(text="عندي كام قطعة ياباني", context=[1, 1]))["answer"]
assert not s.chat(dict(text="عندي كام قطعة ياباني", context=[999]))["summary"]["matched"]
for text in (
    "عامل ايه يا ملك عندي فلتر زيت بكام",
    "يا ملك صباح الفل وريني QA1",
    "ازيك يا باشا فلتر زيت",
    "ممكن تقولي عندي فلتر زيت بكام",
    "فلتر زيت",
    "بكام #1",
    "انت عامل ايه يا ملك عندي QA1",
):
    res = s.chat(dict(text=text))
    assert res["ids"][:1] == [1], (text, res)
for text in ("زود اتنين من #1", "بعت اتنين من #1", "عامل ايه يا ملك زود تلاتة من #1"):
    proposal = s.chat(dict(text=text))
    key = proposal["token"]
    res = s.chat(dict(text="عامل ايه", token=key, context=[1]))
    assert not res.get("token") and key not in s.assistant.pending
    assert not s.chat(dict(text="اكد", token=key)).get("changed")
print("PASS routing and cancellation")
