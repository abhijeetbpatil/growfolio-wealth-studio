"""Every calculator in one place. The API routes, the tools catalogue UI and the AI agents' tool list
are all generated from this registry, so adding a calculator here exposes it everywhere."""

import types
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, Union, cast, get_args, get_origin

from annotated_types import Ge, Gt, Le, Lt
from pydantic import BaseModel
from pydantic.fields import FieldInfo

from app.modules.calculators.domain import everyday, investing, loans, protection, retirement, savings, tax
from app.modules.calculators.domain.core import CalcInput, CalcResult
from app.modules.calculators.schemas.catalogue import CalculatorInfo, FieldSpec

Category = Literal["investing", "savings", "retirement", "loans", "protection", "tax", "everyday"]


@dataclass(frozen=True, slots=True)
class Calculator:
    key: str
    name: str
    category: Category
    summary: str
    inputs: type[CalcInput]
    run: Callable[[Any], CalcResult]


_ALL = [
    Calculator(
        "sip",
        "SIP",
        "investing",
        "What a monthly investment grows to, with an optional yearly step-up.",
        investing.SipInput,
        investing.sip,
    ),
    Calculator(
        "lumpsum",
        "Lump sum",
        "investing",
        "What a one-time investment grows to.",
        investing.LumpsumInput,
        investing.lumpsum,
    ),
    Calculator(
        "cagr",
        "CAGR",
        "investing",
        "The yearly growth rate between a start and end value.",
        investing.CagrInput,
        investing.cagr,
    ),
    Calculator(
        "goal",
        "Goal planner",
        "investing",
        "The monthly SIP that funds a goal, after inflation.",
        investing.GoalInput,
        investing.goal,
    ),
    Calculator(
        "child-education",
        "Children's education",
        "investing",
        "What a course will cost when your child starts it, and how to save for it.",
        investing.ChildEducationInput,
        investing.child_education,
    ),
    Calculator(
        "compound-interest",
        "Compound interest",
        "investing",
        "Growth of a sum at a fixed rate and compounding frequency.",
        investing.CompoundInterestInput,
        investing.compound_interest,
    ),
    Calculator(
        "investment-simulator",
        "Investment simulator",
        "investing",
        "SIP, lump sum or both, with step-ups and the value in today's money.",
        investing.SimulatorInput,
        investing.investment_simulator,
    ),
    Calculator(
        "ulip-vs-mf",
        "ULIP vs mutual fund",
        "investing",
        "After-charge, after-tax value of a ULIP against a mutual fund.",
        investing.UlipVsMfInput,
        investing.ulip_vs_mf,
    ),
    Calculator(
        "gold",
        "Gold",
        "investing",
        "Physical gold, gold ETFs and sovereign gold bonds after tax.",
        investing.GoldInput,
        investing.gold,
    ),
    Calculator("fd", "Fixed deposit", "savings", "Maturity value of a bank FD.", savings.FdInput, savings.fd),
    Calculator(
        "rd",
        "Recurring deposit",
        "savings",
        "Maturity value of monthly RD deposits.",
        savings.RdInput,
        savings.rd,
    ),
    Calculator(
        "ppf",
        "PPF",
        "savings",
        "Public Provident Fund maturity and 80C tax saved.",
        savings.PpfInput,
        savings.ppf,
    ),
    Calculator(
        "epf", "EPF", "savings", "Your provident fund corpus at retirement.", savings.EpfInput, savings.epf
    ),
    Calculator(
        "nps",
        "NPS",
        "savings",
        "National Pension System corpus, lump sum and pension.",
        savings.NpsInput,
        savings.nps,
    ),
    Calculator(
        "gratuity",
        "Gratuity",
        "savings",
        "Gratuity due when you leave, and how much is tax-free.",
        savings.GratuityInput,
        savings.gratuity,
    ),
    Calculator(
        "savings-goal",
        "Savings goal",
        "savings",
        "How long a savings target will take.",
        savings.SavingsGoalInput,
        savings.savings_goal,
    ),
    Calculator(
        "retirement",
        "Retirement",
        "retirement",
        "The corpus you need to retire and the monthly investment to get there.",
        retirement.RetirementInput,
        retirement.retirement,
    ),
    Calculator(
        "pension-gap",
        "Pension gap",
        "retirement",
        "How much your pension falls short of the income you want, and how to close it.",
        retirement.PensionGapInput,
        retirement.pension_gap,
    ),
    Calculator(
        "fire",
        "FIRE",
        "retirement",
        "When your investments could cover your expenses for good.",
        retirement.FireInput,
        retirement.fire,
    ),
    Calculator(
        "emi",
        "EMI",
        "loans",
        "Monthly instalment and repayment schedule for a loan.",
        loans.EmiInput,
        loans.emi,
    ),
    Calculator(
        "debt-repayment",
        "Debt payoff",
        "loans",
        "Avalanche vs snowball: the fastest, cheapest way out of several debts.",
        loans.DebtRepaymentInput,
        loans.debt_repayment,
    ),
    Calculator(
        "rent-vs-buy",
        "Rent vs buy",
        "loans",
        "Your net worth if you buy a home versus rent and invest.",
        loans.RentVsBuyInput,
        loans.rent_vs_buy,
    ),
    Calculator(
        "emergency-fund",
        "Emergency fund",
        "protection",
        "How big your safety net should be and how to build it.",
        protection.EmergencyFundInput,
        protection.emergency_fund,
    ),
    Calculator(
        "insurance-needs",
        "Life cover needs",
        "protection",
        "Life cover your family would need, from expenses, loans and goals.",
        protection.InsuranceNeedsInput,
        protection.insurance_needs,
    ),
    Calculator(
        "term-insurance",
        "Term insurance",
        "protection",
        "A quick term cover figure from your income and age.",
        protection.TermInsuranceInput,
        protection.term_insurance,
    ),
    Calculator(
        "financial-health",
        "Financial health score",
        "protection",
        "A 100-point check of savings, debt, safety nets and investments.",
        protection.FinancialHealthInput,
        protection.financial_health,
    ),
    Calculator(
        "tax-saving",
        "Old vs new tax regime",
        "tax",
        "Your income tax under each regime, and how much more you'd need to deduct for the old one to win.",
        tax.TaxSavingInput,
        tax.tax_saving,
    ),
    Calculator(
        "hra",
        "HRA exemption",
        "tax",
        "How much of your house rent allowance is tax-free.",
        tax.HraInput,
        tax.hra,
    ),
    Calculator(
        "capital-gains",
        "Capital gains tax",
        "tax",
        "Tax on selling shares, funds, gold or property, short-term or long-term.",
        tax.CapitalGainsInput,
        tax.capital_gains,
    ),
    Calculator(
        "budget",
        "Budget planner",
        "everyday",
        "Your spending against the 50/30/20 guide.",
        everyday.BudgetInput,
        everyday.budget,
    ),
    Calculator(
        "net-worth",
        "Net worth",
        "everyday",
        "What you own minus what you owe.",
        everyday.NetWorthInput,
        everyday.net_worth,
    ),
    Calculator(
        "percentage",
        "Percentage",
        "everyday",
        "Percent of, share of, and percent change.",
        everyday.PercentageInput,
        everyday.percentage,
    ),
    Calculator(
        "tip",
        "Tip and split",
        "everyday",
        "Tip and each person's share of a bill.",
        everyday.TipInput,
        everyday.tip,
    ),
]

REGISTRY: dict[str, Calculator] = {c.key: c for c in _ALL}


# ---- Field specs for the catalogue -----------------------------------------------------------


def _bounds(f: FieldInfo) -> tuple[float | None, float | None]:
    lo: float | None = None
    hi: float | None = None
    for m in f.metadata:
        if isinstance(m, Ge | Gt):
            v = float(m.ge if isinstance(m, Ge) else m.gt)  # type: ignore[arg-type]
            lo = v if lo is None else max(lo, v)
        elif isinstance(m, Le | Lt):
            v = float(m.le if isinstance(m, Le) else m.lt)  # type: ignore[arg-type]
            hi = v if hi is None else min(hi, v)
    return lo, hi


def field_specs(model: type[BaseModel]) -> list[FieldSpec]:
    specs = []
    for name, f in model.model_fields.items():
        ann = f.annotation
        if get_origin(ann) in (Union, types.UnionType):
            raise TypeError(f"{model.__name__}.{name}: optional fields aren't supported by the form kit")
        extra = f.json_schema_extra if isinstance(f.json_schema_extra, dict) else {}
        lo, hi = _bounds(f)
        spec: dict[str, Any] = {
            "name": name,
            "label": f.title or name,
            "help": f.description,
            "unit": extra.get("unit"),
            "min": lo,
            "max": hi,
        }
        if ann is bool:
            spec["type"] = "boolean"
        elif ann is int:
            spec["type"] = "integer"
        elif ann is str:
            spec["type"] = "text"
        elif ann is Decimal:
            spec["type"] = "number"
        elif get_origin(ann) is Literal:
            labels = cast(dict[str, str], extra.get("options") or {})
            spec["type"] = "enum"
            spec["options"] = [
                {"value": v, "label": labels.get(v, v.replace("_", " ").replace("-", " ").capitalize())}
                for v in get_args(ann)
            ]
        elif get_origin(ann) is list:
            spec["type"] = "list"
            spec["min"], spec["max"] = None, None
            item = get_args(ann)[0]
            spec["item_fields"] = field_specs(item)
            spec["max_items"] = next((m.max_length for m in f.metadata if hasattr(m, "max_length")), None)
        else:
            raise TypeError(f"{model.__name__}.{name}: unsupported field type {ann!r}")
        specs.append(FieldSpec.model_validate(spec))
    return specs


def describe(c: Calculator) -> CalculatorInfo:
    return CalculatorInfo(
        key=c.key,
        name=c.name,
        category=c.category,
        summary=c.summary,
        fields=field_specs(c.inputs),
        defaults=c.inputs().model_dump(mode="json"),
    )


CATALOGUE: list[CalculatorInfo] = [describe(c) for c in _ALL]
