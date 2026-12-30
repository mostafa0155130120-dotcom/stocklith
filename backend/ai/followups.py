"""Parse read-only refinements separately from the identity and write commands."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Constraints:
    minimum: int = 0
    below: float = 0
    available: bool = False
    ascending: bool = False
    hide_stock: bool = False
    excluded: str = ""
    include: str = ""

    def as_filters(self) -> dict[str, object]:
        return dict(
            minQty=self.minimum,
            below=self.below,
            mode="متاح" if self.available else "",
            sort=self.ascending,
            exclude=self.excluded,
            include=self.include,
        )


def constraints(text: str, prior: Constraints | None = None) -> Constraints:
    old = prior or Constraints()
    amount = re.search(r"\b(\d+)\s*(?:قطع|قطعه|حبات|وحدات)\b", text)
    minimum = (
        int(amount[1])
        if amount
        else 2
        if re.search(r"\b(?:قطعتين|اتنين منه|منه اتنين)\b", text)
        else old.minimum
    )
    limit = re.search(r"(?:اقل من|تحت|ارخص من)\s*(\d+)", text)
    exclusion = re.search(
        r"(?:مش عايز|مش محتاج|ماعدا|باستثناء|بدون|من غير)\s+(?:(?:اللي|بيركب|يركب|علي|بتاع)\s+)*(.+)",
        text,
    )
    hidden = bool(re.search("(?:بدون|من غير) (?:الرصيد|المخزون|الكميه)", text))
    excluded = exclusion[1] if exclusion and not hidden else old.excluded
    selected = re.search(r"(?:اختار|هات) (?:اللي )?(.+?) (?:بدون|من غير)", text)
    return Constraints(
        minimum,
        float(limit[1]) if limit else old.below,
        old.available or "متاح" in text or "ارخص" in text,
        old.ascending or "ارخص" in text,
        hidden,
        excluded,
        selected[1] if selected else old.include,
    )


def stock_totals(quantities: list[int | None]) -> dict[str, int]:
    """Count variants and known units separately, including zero in known rows."""
    known = [q for q in quantities if q is not None]
    return dict(
        matched=len(quantities),
        units=sum(known),
        available=sum(q > 0 for q in known),
        unknown=len(quantities) - len(known),
    )


COUNTS = {
    "واحد": 1,
    "واحده": 1,
    "قطعه": 1,
    "قطعتين": 2,
    "اتنين": 2,
    "اثنين": 2,
    "تلاته": 3,
    "ثلاثه": 3,
    "اربعه": 4,
    "خمسه": 5,
    "سته": 6,
    "سبعه": 7,
    "تمانيه": 8,
    "تسعه": 9,
    "عشره": 10,
}


def requested_quantity(text: str) -> int | None:
    if not re.search(r"\b(?:منه|منها|يكفي|يكفوا|يكفيني)\b", text) or re.search(
        "بسعر|جنيه|تحت|اقل|سعر", text
    ):
        return None
    amounts = [
        int(w) if w.isdecimal() else COUNTS[w]
        for w in text.split()
        if (w.isdecimal() and len(w) < 4) or w in COUNTS
    ]
    return amounts[0] if len(amounts) == 1 else None


def split_exclusions(text: str) -> tuple[str, str]:
    """Separate negative modifiers before identifying positive vehicle and origin slots."""
    pattern = r"\b(?:سيبك من|مش قصدي|مش عايز|مش محتاج|مش|ماعدا|باستثناء)\s+(?:(?:اللي|بيركب|يركب|علي|بتاع)\s+)*(\w+)"
    excluded = re.findall(pattern, text)
    return (re.sub(pattern, " ", text).strip(), " ".join(excluded))


def calculation(text: str) -> int | None:
    if "لو" in text and "بسعر" in text:
        before, after = text.split("بسعر", 1)
        price = re.match(r"\s*(\d+)\b", after)
        quantities = [
            int(w) if w.isdecimal() else COUNTS[w]
            for w in before.split()
            if (w.isdecimal() and len(w) < 4) or w in COUNTS and w != "قطعه"
        ]
        if price and len(quantities) == 1:
            return quantities[0] * int(price[1])
    m = re.search(
        r"\bلو (?:الزبون )?(?:خد|اخد|بعت|اشتري) (\d+) (?:بسعر|الواحده ب|الواحد ب) ?(\d+)\b", text
    )
    return int(m[1]) * int(m[2]) if m else None
