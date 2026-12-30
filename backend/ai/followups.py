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


def calculation(text: str) -> int | None:
    m = re.search(
        r"\bلو (?:الزبون )?(?:خد|اخد|بعت|اشتري) (\d+) (?:بسعر|الواحده ب|الواحد ب) ?(\d+)\b", text
    )
    return int(m[1]) * int(m[2]) if m else None
