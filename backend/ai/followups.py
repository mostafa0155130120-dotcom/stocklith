"""Parse read-only refinements separately from the identity and write commands."""

import re
from dataclasses import dataclass
from decimal import Decimal

from typing import TYPE_CHECKING

# Release builds use flat module names. The web application imports the package.
if TYPE_CHECKING or not __package__:
    from chat_contract import WORDS
    from contracts import DIGITS
else:
    from .chat_contract import WORDS
    from ..domain.contracts import DIGITS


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


COUNTS = {**WORDS, "ثلاث": 3, "ست": 6, "سبع": 7, "تمنيه": 8, "تسع": 9}


def numbers(text: str) -> list[int]:
    """Ignore unit nouns next to explicit counts, and years or SKU-sized digits."""
    found = []
    for token in text.split():
        if token.isdecimal() and len(token) < 4:
            found.append(int(token))
        elif token.removeprefix("ال") in COUNTS and token.removeprefix("ال") != "قطعه":
            found.append(COUNTS[token.removeprefix("ال")])
    return found


def requested_quantity(text: str) -> int | None:
    if not re.search(
        r"\b(?:منه|منها|منهم|يكفي|يكفوا|يكفيني|يكفوني|تكفي|هيكفي|يكفونا)\b", text
    ) or re.search("بسعر|جنيه|تحت|اقل|سعر", text):
        return None
    amounts = numbers(text)
    return amounts[0] if len(amounts) == 1 else None


def priced_quantity(text: str) -> int | None:
    if not re.search(
        r"\b(?:بكام|بكم|(?:ال)?(?:تمن|ثمن|سعر|تكلفه|اجمالي|حساب)(?:هم|ه|ها)?|ه?يتكلفوا?|هيدفع|هيعملوا|يعملوا)\b",
        text,
    ):
        return None
    if re.search(r"\b(?:قارن|فرق|بين|الفرق|ارخص|تحت|اقل|خصم|جنيه)\b", text):
        return None
    amounts = numbers(text)
    return amounts[0] if len(amounts) == 1 and amounts[0] > 0 else None


def opposite_side(text: str) -> bool:
    return bool(
        re.search(r"\b(?:الناحيه|الجهه|الجانب|الطرف) (?:التانيه?|الثانيه?|المقابله?|العكس)\b", text)
    )


def available_only(text: str) -> bool:
    if re.search(r"\b(?:الموجود|المتاح) (?:بس|فقط)\b", text):
        return True
    return bool(
        re.search(
            r"\b(?:بلاش|شيل|سيب|من غير|ما ?تجيبليش|متجيبليش|مش عا(?:ي|و)ز|استبعد|ماعدا) (?:اللي )?(?:خلص\w*|نفد|نافد|النافد|رصيده صفر|مش موجود)\b",
            text,
        )
    )


def split_exclusions(text: str) -> tuple[str, str]:
    """Separate negative modifiers before identifying positive vehicle and origin slots."""
    pattern = r"\b(?:سيبك من|بلاش|مش قصدي|مش عايز|مش عاوز|مش محتاج|مش|ماعدا|باستثناء)\s+(?:(?:اللي|بيركب|يركب|علي|بتاع)\s+)*(\w+)"
    excluded = re.findall(pattern, text)
    return (re.sub(pattern, " ", text).strip(), " ".join(excluded))


def calculation(text: str, raw: str | None = None) -> Decimal | None:
    """Keep decimal punctuation from the original message, not its lexical tokens."""
    if "لو" not in text:
        return None
    parts = re.split(r"\b(?:بسعر|الواحده ب|الواحد ب)", text, maxsplit=1)
    if len(parts) != 2:
        return None
    quantities = numbers(parts[0])
    price = re.search(
        r"\b(?:بسعر|الواحد[هة]? ب)\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)(?![\d,.])",
        (raw or text).translate(DIGITS),
    )
    if (
        price
        and len(quantities) == 1
        and not re.search(r"\d\s*[.٫,٬]\s*\d.*(?:بسعر|الواحد[هة]? ب)", raw or text)
    ):
        return quantities[0] * Decimal(price[1].replace(",", ""))
    return None
