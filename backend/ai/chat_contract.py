"""Intent vocabulary, output schema and Egyptian stock labels."""

import re
from typing import Any

WORDS = {
    "واحده": 1,
    "واحد": 1,
    "قطعه": 1,
    "اتنين": 2,
    "اثنين": 2,
    "قطعتين": 2,
    "تنين": 2,
    "تلاته": 3,
    "تلات": 3,
    "ثلاثه": 3,
    "اربع": 4,
    "اربعه": 4,
    "خمسه": 5,
    "خمس": 5,
    "سته": 6,
    "سبعه": 7,
    "تمانيه": 8,
    "تسعه": 9,
    "عشره": 10,
    "عشر": 10,
}
OPS = [
    "بحث",
    "زيادة",
    "خصم",
    "سعر",
    "إضافة",
    "مقارنة",
    "أرخص",
    "إجمالي",
    "نواقص",
    "سابق",
    "تراجع",
    "اسم",
    "دردشة",
]
SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": OPS},
        "q": {"type": "string"},
        "n": {"type": "integer"},
        "price": {"type": "number"},
        "reply": {"type": "string"},
    },
    "required": ["op", "q", "n", "price", "reply"],
}


def money(p: int | float | None) -> str:
    return f"{p:,.2f}".rstrip("0").rstrip(".") + " جنيه" if p else "السعر مش مسجل"


def label(x: dict[str, Any]) -> str:
    return " • ".join(
        str(k)
        for k in (x["name"] or x["sub"], x.get("brand"), x.get("code"), "#" + str(x["id"]))
        if k
    )


def stock(x: dict[str, Any]) -> str:
    return (
        "العدد محتاج جرد" if x["qty"] is None else ("خلصت" if x["qty"] == 0 else f"متاح {x['qty']}")
    )


def current_price(text: str) -> float | None:
    match = re.search(
        r"(?:سعر\w*|خلي\w*|بـ?)\s*(?:ل|ب)?\s*(\d+(?:[.٫]\d+)?)\s*(?:جنيه|ج)?\s*$", text
    )
    return float(match[1].replace("٫", ".")) if match else None
