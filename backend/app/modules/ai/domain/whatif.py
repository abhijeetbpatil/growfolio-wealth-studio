"""What-if (capability C3): applying the changes a question asks for. The model only names a field, a value
and whether to set it or add it; this works the new value out. A figure is used only if the person stated it,
so the model can't invent one or do the arithmetic itself. Pure, so each rule is tested."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from app.modules.ai.domain.explain import Driver, DriverKind

FieldKind = Literal["inr", "pct", "years", "months", "number", "date", "bool", "choice"]
NUMERIC = ("inr", "pct", "years", "months", "number")


@dataclass(frozen=True)
class Field:
    """A value a scenario may change."""

    name: str
    label: str
    kind: FieldKind
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class Change:
    field: str
    value: str
    mode: Literal["set", "add"] = "set"


def _number(v: Any) -> Decimal | None:
    try:
        n = Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        return None
    return n.normalize() if n.is_finite() else None


def _bool(v: str) -> bool | None:
    return {"true": True, "yes": True, "false": False, "no": False}.get(v.strip().lower())


def plus_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February in a year that hasn't one
        return d.replace(year=d.year + years, day=28)


def apply(
    base: dict[str, Any], changes: list[Change], fields: dict[str, Field], stated: set[Decimal]
) -> tuple[dict[str, Any], list[str]]:
    """The new values (only those that differ from `base`), and a note for each change left out.

    `add` on a date moves it by whole years. Booleans and choices have no figure, so they need no stating."""
    out: dict[str, Any] = {}
    dropped: list[str] = []
    for c in changes:
        f = fields.get(c.field)
        if f is None:
            dropped.append(f"“{c.field}” can't be changed here")
            continue
        if f.name in out:
            dropped.append(f"{f.label} was changed twice; the first one is used")
            continue
        before = base.get(f.name)
        new: Any
        if f.kind == "bool":
            new = _bool(c.value)
            if new is None or c.mode == "add":
                dropped.append(f"{f.label}: “{c.value}” isn't yes or no")
                continue
        elif f.kind == "choice":
            new = c.value.strip()
            if new not in f.options or c.mode == "add":
                dropped.append(f"{f.label}: “{c.value}” isn't one of {', '.join(f.options)}")
                continue
        elif f.kind == "date":
            if c.mode == "add":
                n = _number(c.value)
                if n is None or n != n.to_integral_value() or before is None:
                    dropped.append(f"{f.label}: dates move by whole years")
                    continue
                if abs(n) not in stated:
                    dropped.append(f"{f.label}: {c.value} years isn't in your question")
                    continue
                new = plus_years(date.fromisoformat(str(before)), int(n))
            else:
                try:
                    new = date.fromisoformat(c.value.strip())
                except ValueError:
                    dropped.append(f"{f.label}: “{c.value}” isn't a date")
                    continue
                if Decimal(new.year) not in stated:
                    dropped.append(f"{f.label}: {new.year} isn't in your question")
                    continue
            new = new.isoformat()
        else:
            n = _number(c.value)
            if n is None:
                dropped.append(f"{f.label}: “{c.value}” isn't a number")
                continue
            if abs(n) not in stated:
                dropped.append(f"{f.label}: {c.value} isn't in your question")
                continue
            if c.mode == "add":
                if before is None:
                    dropped.append(f"{f.label}: there's no current value to add to")
                    continue
                n = Decimal(str(before)) + n
            new = n
        if new == before or (f.kind in NUMERIC and before is not None and new == Decimal(str(before))):
            continue  # restating the current value isn't a change
        out[f.name] = new
    return out, dropped


@dataclass(frozen=True)
class Compared:
    label: str
    value: Decimal | str
    kind: DriverKind
    change: Decimal | None
    """After minus before, for figures; None for text, dates and unchanged values."""


def compare(before: list[Driver], after: list[Driver]) -> list[Compared]:
    """The variant's figures beside the baseline's, matched by label."""
    was = {d.label: d.value for d in before}
    out = []
    for d in after:
        old = was.get(d.label)
        change = None
        if d.kind not in ("text", "date") and isinstance(d.value, Decimal) and isinstance(old, Decimal):
            change = d.value - old or None
        out.append(Compared(d.label, d.value, d.kind, change))
    return out
