"""Everyday money: percentages, tips, budgets and net worth."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.calculators.domain.core import (
    MAX_RUPEES,
    ZERO,
    CalcInput,
    CalcResult,
    CalculationError,
    Label,
    Percent,
    Rupees,
    metric,
    table,
)

# ---- Percentage ------------------------------------------------------------------------------


class PercentageInput(CalcInput):
    mode: Literal["percent_of", "what_percent", "change"] = Field(
        "percent_of",
        title="Calculation",
        json_schema_extra={
            "options": {
                "percent_of": "A% of B",
                "what_percent": "A is what % of B",
                "change": "% change from A to B",
            }
        },
    )
    a: Decimal = Field(Decimal(20), title="A", ge=-MAX_RUPEES, le=MAX_RUPEES, decimal_places=4)
    b: Decimal = Field(Decimal(500), title="B", ge=-MAX_RUPEES, le=MAX_RUPEES, decimal_places=4)


def percentage(i: PercentageInput) -> CalcResult:
    if i.mode == "percent_of":
        return CalcResult(metrics=[metric("result", f"{i.a}% of {i.b}", i.a * i.b / 100, "number", True)])
    if i.mode == "what_percent":
        if i.b == 0:
            raise CalculationError("B can't be zero")
        return CalcResult(
            metrics=[metric("result", f"{i.a} as a share of {i.b}", i.a / i.b * 100, "pct", True)]
        )
    if i.a == 0:
        raise CalculationError("A can't be zero when measuring change")
    change = (i.b - i.a) / abs(i.a) * 100
    return CalcResult(
        metrics=[metric("result", "Increase" if change >= 0 else "Decrease", abs(change), "pct", True)]
    )


# ---- Tip -------------------------------------------------------------------------------------


class TipInput(CalcInput):
    bill_amount: Rupees = Field(Decimal(2_400), title="Bill amount", gt=0)
    tip_pct: Percent = Field(Decimal(10), title="Tip")
    people: int = Field(2, title="People splitting", ge=1, le=100)


def tip(i: TipInput) -> CalcResult:
    tip_amount = i.bill_amount * i.tip_pct / 100
    total = i.bill_amount + tip_amount
    return CalcResult(
        metrics=[
            metric("tip", "Tip", tip_amount),
            metric("total", "Total", total),
            metric("per_person", "Each person pays", total / i.people, emphasis=True),
        ]
    )


# ---- Budget (50/30/20) -----------------------------------------------------------------------

_TARGETS = {"needs": Decimal(50), "wants": Decimal(30), "savings": Decimal(20)}


class BudgetItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Label = Field(title="Item")
    amount: Rupees = Field(title="Monthly amount")
    bucket: Literal["needs", "wants", "savings"] = Field(title="Type")


class BudgetInput(CalcInput):
    monthly_income: Rupees = Field(Decimal(100_000), title="Monthly take-home income", gt=0)
    items: list[BudgetItem] = Field(
        default_factory=lambda: [
            BudgetItem(name="Rent", amount=Decimal(25_000), bucket="needs"),
            BudgetItem(name="Groceries and utilities", amount=Decimal(15_000), bucket="needs"),
            BudgetItem(name="Eating out and shopping", amount=Decimal(15_000), bucket="wants"),
            BudgetItem(name="SIPs", amount=Decimal(20_000), bucket="savings"),
        ],
        title="Budget items",
        min_length=1,
        max_length=40,
    )


def budget(i: BudgetInput) -> CalcResult:
    totals = {b: sum((it.amount for it in i.items if it.bucket == b), ZERO) for b in _TARGETS}
    share = {b: totals[b] / i.monthly_income * 100 for b in _TARGETS}
    unallocated = i.monthly_income - sum(totals.values(), ZERO)
    notes = []
    if share["needs"] > _TARGETS["needs"]:
        notes.append(
            f"Needs take {share['needs']:.0f}% of income, above the 50% guide. Look at rent and fixed bills."
        )
    if share["wants"] > _TARGETS["wants"]:
        notes.append(f"Wants take {share['wants']:.0f}% of income, above the 30% guide.")
    if share["savings"] < _TARGETS["savings"]:
        notes.append(f"Savings are {share['savings']:.0f}% of income, below the 20% guide.")
    if unallocated < 0:
        notes.append("You're planning to spend more than you earn.")
    return CalcResult(
        metrics=[
            metric("needs", "Needs", totals["needs"]),
            metric("wants", "Wants", totals["wants"]),
            metric("savings", "Savings", totals["savings"]),
            metric(
                "unallocated",
                "Left unplanned" if unallocated >= 0 else "Overspent",
                abs(unallocated),
                emphasis=True,
            ),
        ],
        tables=[
            table(
                "split",
                "Your split against 50/30/20",
                [("bucket", "Type", "text"), ("actual", "Yours", "pct"), ("target", "Guide", "pct")],
                [{"bucket": b.capitalize(), "actual": share[b], "target": _TARGETS[b]} for b in _TARGETS],
                chart="bar",
            )
        ],
        notes=notes or ["Your budget fits the 50/30/20 guide."],
    )


# ---- Net worth -------------------------------------------------------------------------------


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Label = Field(title="Name")
    amount: Rupees = Field(title="Value")


class NetWorthInput(CalcInput):
    assets: list[Line] = Field(
        default_factory=lambda: [
            Line(name="Savings account", amount=Decimal(200_000)),
            Line(name="Mutual funds", amount=Decimal(800_000)),
        ],
        title="What you own",
        max_length=50,
    )
    liabilities: list[Line] = Field(
        default_factory=lambda: [Line(name="Car loan", amount=Decimal(300_000))],
        title="What you owe",
        max_length=50,
    )


def net_worth(i: NetWorthInput) -> CalcResult:
    assets = sum((a.amount for a in i.assets), ZERO)
    debts = sum((d.amount for d in i.liabilities), ZERO)
    return CalcResult(
        metrics=[
            metric("assets", "Total assets", assets),
            metric("liabilities", "Total liabilities", debts),
            metric("net_worth", "Net worth", assets - debts, emphasis=True),
            metric("debt_to_asset_pct", "Debt to assets", debts / assets * 100 if assets else ZERO, "pct"),
        ],
        tables=[
            table(
                "breakdown",
                "Breakdown",
                [("name", "Item", "text"), ("type", "Type", "text"), ("amount", "Value", "inr")],
                [{"name": a.name, "type": "Asset", "amount": a.amount} for a in i.assets]
                + [{"name": d.name, "type": "Liability", "amount": d.amount} for d in i.liabilities],
            )
        ],
    )
