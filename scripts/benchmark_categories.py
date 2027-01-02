"""Run from the repository root with python -m scripts.benchmark_categories.

No application database. Start Ollama with the named models already installed.
No downloads or cloud calls. Smoke results only, not an acceptance benchmark.
"""

import os, time
import httpx

from backend.cloud.models import infer
from backend.inventory.classification import classify

CASES = (
    ("ديسك دبرياش كوري", "الدبرياج"),
    ("كشاف ضباب هيونداي", "الإضاءة"),
    ("Brake pads front", "الفرامل"),
    ("سير كاتينة 127", "السيور"),
    ("Oil filter", "الفلاتر"),
    ("رفرف يمين فضي", "الصاج والهيكل"),
    ("تيل خلفي نيسان", "الفرامل"),
    ("Radiator fan", "التبريد"),
    ("طقم شنبر ياباني", "الموتور"),
    ("مساعد ورا شمال", "العفشة"),
    ("Alternator 12V", "الكهرباء"),
    ("ترس تالت لانوس", "الفتيس"),
)


def rules(name):
    row = {"name": name}
    classify(row)
    return row["cat"]


def score(answers):
    return sum(p == e for p, (_, e) in zip(answers, CASES, strict=True))


def main():
    baseline = [rules(name) for name, _ in CASES]
    print("cases", len(CASES), "rules", score(baseline))
    with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=90) as local:
        tags = local.get("/api/tags").raise_for_status().json()["models"]
        for tag in ("qwen3.5:2b", "qwen3.5:4b"):
            if not any(t["name"] == tag for t in tags):
                print(tag, "not installed")
                continue
            os.environ["STOCK_CATEGORIES_MODEL"] = tag
            local.post("/api/generate", json=dict(model=tag, stream=False)).raise_for_status()
            predictions = []
            for start in range(0, len(CASES), 3):
                batch = {str(i): name for i, (name, _) in enumerate(CASES[start : start + 3])}
                t = time.monotonic()
                answers = infer("categories", batch)
                predictions.extend(answers.get(key) for key in batch)
                print(tag, start, round(time.monotonic() - t, 2), answers)
            # Counterfactual scoring on the same outputs, not another inference call.
            combined = [
                p if category == "غير مصنف" else category
                for category, p in zip(baseline, predictions, strict=True)
            ]
            print(
                tag,
                "raw",
                score(predictions),
                "omitted",
                predictions.count(None),
                "rules_first",
                score(combined),
            )


if __name__ == "__main__":
    main()
