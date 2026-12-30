"""Local regression set. No database writes or Ollama requests."""

import sys, tempfile

sys.argv.append("--test")
import server as s
from pathlib import Path

s.put = lambda *a: None
s.model_ready = lambda: False


def offline(*args):
    raise RuntimeError("offline evaluation")


s.generate = offline
for part in (
    "فلتر زيت",
    "فلتر بنزين",
    "فانوس خلفي",
    "دسك دبرياج",
    "طلمبة مياه",
    "تيل فرامل",
    "سير كاتينة",
    "مساعد امامي",
    "بوجيه",
    "ردياتير",
):
    for vehicle in ("تويوتا", "نيسان", "سوزوكي", "مازدا", "دبابة"):
        i = len(s.parts) + 1
        s.parts[i] = s.make(
            dict(
                id=i,
                name=part + " " + vehicle,
                code=f"DEMO{i}",
                qty=8,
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
with tempfile.TemporaryDirectory() as tmp:
    s.semantic = s.retrieval.Index()
    s.semantic.rebuild(s.parts, Path(tmp) / "index.npz")
    for prompt, op in [
        ("عندي {name} بكام", "بحث"),
        ("وريني {code}", "بحث"),
        ("يا ملك موجود #{id}", "بحث"),
        ("بعت اتنين من #{id}", "خصم"),
        ("زود تلاتة من #{id}", "زيادة"),
        ("التاني بكام", "بحث"),
        ("ازيك يا ملك عندي {name} بكام", "بحث"),
        ("صباح الفل وريني {code}", "بحث"),
        ("هل {code} موجود", "بحث"),
        ("وريني {name}", "بحث"),
        ("بكام {code}", "بحث"),
        ("ممكن تقولي عندي {name} بكام", "بحث"),
        ("مساء الخير يا ملك عندي {code}", "بحث"),
        ("الزبون خد اتنين من #{id}", "خصم"),
        ("نقصلي اتنين من #{id}", "خصم"),
        ("يا ملك اخصم اتنين من #{id}", "خصم"),
        ("استلمت تلاتة من #{id}", "زيادة"),
        ("زودلي تلاتة من #{id}", "زيادة"),
        ("صباح الخير زود تلاتة من #{id}", "زيادة"),
        ("يا ملك بعت اتنين من #{id}", "خصم"),
    ]:
        hits = 0
        for i, x in s.parts.items():
            res = s.chat(
                dict(
                    text=prompt.format(**x),
                    context=[i % 50 + 1, i] if prompt.startswith("التاني") else [],
                )
            )
            pending = s.assistant.pending.get(res.get("token"), (0, {}))[1]
            count_ok = op == "بحث" or pending.get("n") == {"خصم": 2, "زيادة": 3}[op]
            hits += int(
                count_ok
                and res.get("op") == op
                and res.get("ids", [None])[:1] == [i]
                and not res.get("changed")
            )
        print(prompt, hits, "/ 50", flush=True)
        assert hits == 50
    assert all(x["qty"] == 8 for x in s.parts.values())
