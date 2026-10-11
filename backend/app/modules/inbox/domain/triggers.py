"""Proactive nudges (capability C5): pure rules that look at a person's figures and say what needs doing,
in fixed wording. No model is involved, so nudges work the same with AI off.

Each nudge's key names the event it's about. A re-run updates the nudge instead of repeating it, and a new
event (the next instalment, a later renewal, a goal slipping from behind to overdue) gets a fresh key."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal

from app.modules.dashboard.domain.signals import inr

Area = Literal["goals", "tax", "insurance", "net_worth", "portfolio"]
Tone = Literal["act", "watch"]

ADVANCE_TAX_NOTICE = timedelta(days=30)
SNAPSHOT_STALE = timedelta(days=30)
MIN_HOLDINGS_FOR_DRIFT = 3
# Equity share by risk appetite: a common rule of thumb, used only to say the mix and the stated
# appetite disagree. Not a target allocation.
EQUITY_RANGE: dict[str, tuple[Decimal, Decimal]] = {
    "conservative": (Decimal(10), Decimal(40)),
    "moderate": (Decimal(30), Decimal(70)),
    "aggressive": (Decimal(50), Decimal(90)),
}

# What "fix it" asks the copilot. Fixed text: the record goes along as page context, so nothing the
# person typed (a goal's name) is ever part of the question.
FIX_GOAL = "This goal is off track. What change to the monthly amount or the date would bring it back?"
FIX_80C = "Show me a tax plan for this year that uses the rest of my 80C limit."
FIX_NET_WORTH = "Help me bring my net-worth balances up to date."


@dataclass(frozen=True, slots=True)
class GoalFact:
    id: str
    name: str
    status: str
    monthly_contribution: Decimal
    projected_value: Decimal
    shortfall: Decimal
    required_monthly: Decimal
    target_date: date


@dataclass(frozen=True, slots=True)
class PolicyFact:
    id: str
    policy_type: str
    insurer: str
    end_date: date | None
    renewal_status: str


@dataclass(frozen=True, slots=True)
class CoverFact:
    policy_type: str
    status: str
    gap: Decimal | None


@dataclass(frozen=True, slots=True)
class InstalmentFact:
    due: date
    cumulative_amount: Decimal
    status: str


@dataclass(frozen=True, slots=True)
class TaxFact:
    code: str
    label: str
    ends: date
    advance_paid: Decimal
    instalments: tuple[InstalmentFact, ...]
    """Empty when advance tax isn't required."""
    unused_80c: Decimal | None
    """Set only when the tax engine found that using the rest of 80C is worth it."""
    saving_80c: Decimal | None


@dataclass(frozen=True, slots=True)
class Facts:
    today: date
    goals: tuple[GoalFact, ...] = ()
    policies: tuple[PolicyFact, ...] = ()
    cover: tuple[CoverFact, ...] = ()
    tax: TaxFact | None = None
    """Only a plan the person saved: suggested inputs aren't their real figures."""
    net_worth_items: int = 0
    last_snapshot: date | None = None
    holdings: int = 0
    equity_pct: Decimal | None = None
    risk_appetite: str | None = None


@dataclass(frozen=True, slots=True)
class Nudge:
    key: str
    area: Area
    tone: Tone
    title: str
    body: str
    subject: dict[str, Any] | None = None
    """What the nudge is about, as the explain and ask features name it."""
    fix: str | None = None
    """A question for the copilot that can end in a change to confirm (C6). None where the fix would be
    paying, buying or rebalancing, which AI never proposes."""


def day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _goals(f: Facts) -> list[Nudge]:
    out = []
    for g in f.goals:
        subject = {"kind": "goal", "id": g.id}
        if g.status == "behind":
            out.append(
                Nudge(
                    f"goal:{g.id}:behind",
                    "goals",
                    "watch",
                    f"{g.name} is off track",
                    f"At {inr(g.monthly_contribution)} a month it reaches {inr(g.projected_value)} by "
                    f"{day(g.target_date)}, {inr(g.shortfall)} short. {inr(g.required_monthly)} a month "
                    "would get it there.",
                    subject,
                    FIX_GOAL,
                )
            )
        elif g.status == "overdue":
            out.append(
                Nudge(
                    f"goal:{g.id}:overdue",
                    "goals",
                    "act",
                    f"{g.name} is past its date",
                    f"Its target date, {day(g.target_date)}, has passed with {inr(g.shortfall)} still to "
                    "go. Set a new date to keep tracking it.",
                    subject,
                    FIX_GOAL,
                )
            )
    return out


def _tax(f: Facts) -> list[Nudge]:
    t = f.tax
    if t is None:
        return []
    out = []
    subject = {"kind": "tax", "id": t.code}
    nxt = next((i for i in t.instalments if i.status == "next"), None)
    if nxt and nxt.due - f.today <= ADVANCE_TAX_NOTICE and t.advance_paid < nxt.cumulative_amount:
        out.append(
            Nudge(
                f"advance_tax:{t.code}:{nxt.due}",
                "tax",
                "act",
                f"Advance tax due by {day(nxt.due)}",
                f"By then {inr(nxt.cumulative_amount)} of your {t.label} tax should be paid in total. "
                f"You've entered {inr(t.advance_paid)} so far, so "
                f"{inr(nxt.cumulative_amount - t.advance_paid)} is due.",
                subject,
            )
        )
    # 80C only matters while there's still time to invest this year: the last quarter.
    if t.unused_80c and t.saving_80c and f.today >= date(t.ends.year, 1, 1):
        out.append(
            Nudge(
                f"80c:{t.code}",
                "tax",
                "watch",
                f"{inr(t.unused_80c)} of your 80C limit is unused",
                f"Using it by {day(t.ends)} could lower your {t.label} tax by {inr(t.saving_80c)}.",
                subject,
                FIX_80C,
            )
        )
    return out


def _insurance(f: Facts) -> list[Nudge]:
    out = []
    for p in f.policies:
        if p.end_date is None or p.renewal_status not in ("due", "expired"):
            continue
        name = f"Your {p.insurer} {p.policy_type} policy"
        ended = p.renewal_status == "expired"
        out.append(
            Nudge(
                f"renewal:{p.id}:{p.end_date}",
                "insurance",
                "act",
                f"{name} {'ended' if ended else 'ends'} on {day(p.end_date)}",
                "Renew it, or update the end date if you already have."
                if ended
                else "Renew before then so your cover doesn't lapse.",
                {"kind": "insurance"},
            )
        )
    for c in f.cover:
        if c.policy_type not in ("life", "health"):  # the only kinds with a suggested amount
            continue
        if c.status == "none":
            out.append(
                Nudge(
                    f"cover:{c.policy_type}:none",
                    "insurance",
                    "act",
                    f"No {c.policy_type} cover recorded",
                    f"Add your {c.policy_type} policy if you have one, or see how much cover suits you.",
                    {"kind": "insurance"},
                )
            )
        elif c.status == "gap" and c.gap:
            out.append(
                Nudge(
                    f"cover:{c.policy_type}:gap",
                    "insurance",
                    "watch",
                    f"Your {c.policy_type} cover is {inr(c.gap)} short",
                    "That's the gap to the cover suggested for your income, loans and family. The insurance "
                    "page shows how it's worked out.",
                    {"kind": "insurance"},
                )
            )
    return out


def _net_worth(f: Facts) -> list[Nudge]:
    if not f.net_worth_items or (f.last_snapshot and f.today - f.last_snapshot <= SNAPSHOT_STALE):
        return []
    since = f"last updated on {day(f.last_snapshot)}" if f.last_snapshot else "never been recorded"
    return [
        Nudge(
            f"net_worth_stale:{f.last_snapshot or 'never'}",
            "net_worth",
            "watch",
            "Update your net worth",
            f"Your balances were {since}. Updating them keeps your net-worth trend accurate.",
            {"kind": "net_worth"},
            FIX_NET_WORTH,
        )
    ]


def _portfolio(f: Facts) -> list[Nudge]:
    band = EQUITY_RANGE.get(f.risk_appetite or "")
    if band is None or f.equity_pct is None or f.holdings < MIN_HOLDINGS_FOR_DRIFT:
        return []
    lo, hi = band
    if lo <= f.equity_pct <= hi:
        return []
    side = "high" if f.equity_pct > hi else "low"
    return [
        Nudge(
            f"drift:{f.risk_appetite}:{side}",
            "portfolio",
            "watch",
            f"{f.equity_pct.normalize():f}% of your portfolio is in equity",
            f"For a {f.risk_appetite} risk appetite, {lo}–{hi}% is a common range, so your mix is "
            f"{'riskier' if side == 'high' else 'more cautious'} than you said you'd like. Whether to change "
            "it is your call.",
            {"kind": "portfolio"},
        )
    ]


def evaluate(f: Facts) -> list[Nudge]:
    """Every nudge that applies now, most urgent first."""
    out = [*_goals(f), *_tax(f), *_insurance(f), *_net_worth(f), *_portfolio(f)]
    return sorted(out, key=lambda n: n.tone != "act")
