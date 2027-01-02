"""Validated commands shared by the web API and edge process."""

import re
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4
from typing import Literal
from pydantic import field_validator, BaseModel, Field, ConfigDict
from fastapi import HTTPException
from backend.domain.contracts import DIGITS


def require(ok, message="راجع البيانات", status=400):
    if not ok:
        raise HTTPException(status, message)


def cents(value):
    if value is None or value == "":
        return None
    try:
        text = str(value).translate(DIGITS).strip()
        if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?", text):
            raise ValueError()
        n = Decimal(text.replace(",", ""))
        if not n.is_finite() or n < 0 or n >= 10**10 or n.as_tuple().exponent < -2:
            raise ValueError
        return int(n * 100)
    except (InvalidOperation, ValueError):
        raise HTTPException(422, "السعر غير صالح")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Identity(Strict):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    login: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("login")
    @classmethod
    def valid_login(cls, value):
        if len(value.strip()) < 3:
            raise ValueError()
        return value.strip()

    @field_validator("password")
    @classmethod
    def valid_password(cls, value):
        if not value.strip():
            raise ValueError()
        return value


class Login(Identity):
    shop_id: UUID | None = None


class Signup(Identity):
    invitation: str = Field(default="", max_length=128)
    shop: str = Field(min_length=1, max_length=80)


class Member(Identity):
    role: Literal["manager", "seller", "viewer"]


class Product(Strict):
    name: str = Field(min_length=1, max_length=180)
    code: str = Field(default="", max_length=80)
    brand: str = Field(default="", max_length=80)
    category: str = Field(default="", max_length=80)
    price: str | None = None
    cost: str | None = None
    qty: int | None = Field(default=None, ge=0, le=100000000, strict=True)
    attrs: dict[str, str] = Field(default_factory=dict, max_length=20)


class Line(Strict):
    product: UUID
    version: int = Field(ge=1, strict=True)
    price_version: int = Field(ge=1, strict=True)
    qty: int = Field(ge=0, le=1000000, strict=True)
    cost: str | None = None


class Command(Strict):
    id: UUID
    branch: UUID
    kind: Literal[
        "sale", "purchase", "return", "count", "transfer", "price", "add", "alias", "category"
    ]
    lines: list[Line] = Field(default_factory=list, max_length=200)
    item: Product | None = None
    original: UUID | None = None
    destination: UUID | None = None
    supplier: str = Field(default="", max_length=100)
    reference: str = Field(default="", max_length=100)
    occurred_at: str = Field(default="", max_length=64)
    confirm: Literal[True]


class Chat(Strict):
    text: str = Field(min_length=1, max_length=500)
    branch: UUID
    thread: UUID = Field(default_factory=uuid4)
    selected: UUID | None = None
