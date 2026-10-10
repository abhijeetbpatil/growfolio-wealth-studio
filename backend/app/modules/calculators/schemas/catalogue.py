from typing import Any, Literal

from pydantic import BaseModel


class Option(BaseModel):
    value: str
    label: str


class FieldSpec(BaseModel):
    """Enough to render a form field and to describe a tool parameter to an agent."""

    name: str
    label: str
    help: str | None = None
    type: Literal["number", "integer", "boolean", "text", "enum", "list"]
    unit: Literal["inr", "pct", "years", "months", "age"] | None = None
    min: float | None = None
    max: float | None = None
    options: list[Option] | None = None
    item_fields: list["FieldSpec"] | None = None
    max_items: int | None = None


class CalculatorInfo(BaseModel):
    key: str
    name: str
    category: Literal["investing", "savings", "retirement", "loans", "protection", "tax", "everyday"]
    summary: str
    fields: list[FieldSpec]
    defaults: dict[str, Any]
