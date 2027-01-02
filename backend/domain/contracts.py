"""Typed application boundaries. Runtime validation still happens at each write."""

import re
from typing import TypedDict, Literal, NotRequired


class Line(TypedDict):
    id: int
    rev: int
    qty: int
    reviewed: NotRequired[bool]
    cost: NotRequired[float]
    page: NotRequired[int]


class Order(TypedDict):
    kind: Literal["بيع", "توريد", "مرتجع", "جرد", "أسعار", "أوامر"]
    lines: list[Line]
    date: NotRequired[str]
    supplier: NotRequired[str]
    number: NotRequired[str]
    declared: NotRequired[float]


class ChatRequest(TypedDict):
    text: str
    thread: NotRequired[str]
    context: NotRequired[list[int]]
    contextIsSelection: NotRequired[bool]
    token: NotRequired[str]


DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")


def parse_amount(value: object) -> float:
    text = str(value).strip().translate(DIGITS)
    if not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", text):
        raise ValueError("Invalid amount")
    return float(text.replace(",", ""))


def canonical_code(value: object) -> str:
    return re.sub(r"[^a-z0-9ء-ي]", "", str(value or "").translate(DIGITS).casefold())
