"""Insurance cover: recommended amounts from the user's profile, compared with active policies.

Rules of thumb (kept from the legacy planner, which matched common Indian advice):
- Life: 15x annual income.
- Health: per covered member, by city tier (treatment costs differ widely between cities).
- Personal accident: 10x annual income.
- Vehicle: depends on the vehicle's insured declared value, so there is no recommendation.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal, Protocol

from app.modules.wealth.domain.enums import PolicyType

ZERO = Decimal(0)
RENEWAL_WINDOW = timedelta(days=45)

CityTier = Literal["metro", "tier1", "tier2"]

HEALTH_PER_MEMBER: dict[CityTier, Decimal] = {
    "metro": Decimal(1000000),
    "tier1": Decimal(700000),
    "tier2": Decimal(500000),
}
_METRO = {
    "mumbai", "navi mumbai", "thane", "delhi", "new delhi", "gurugram", "gurgaon", "noida",
    "bengaluru", "bangalore", "chennai", "kolkata", "hyderabad", "pune",
}  # fmt: skip
_TIER1 = {
    "ahmedabad", "surat", "vadodara", "jaipur", "lucknow", "kanpur", "nagpur", "indore", "bhopal",
    "patna", "chandigarh", "kochi", "coimbatore", "visakhapatnam", "thiruvananthapuram", "mysuru",
    "mysore", "ludhiana", "nashik", "goa", "bhubaneswar", "dehradun", "ghaziabad", "faridabad",
}  # fmt: skip


def city_tier(city: str | None) -> CityTier | None:
    if not city:
        return None
    name = city.strip().lower()
    return "metro" if name in _METRO else "tier1" if name in _TIER1 else "tier2"


@dataclass(frozen=True)
class Recommendation:
    amount: Decimal | None
    basis: str


def recommend(
    policy_type: PolicyType,
    monthly_income: Decimal | None,
    dependents: int | None,
    city: str | None,
) -> Recommendation:
    annual = monthly_income * 12 if monthly_income else None
    match policy_type:
        case PolicyType.LIFE:
            if annual is None:
                return Recommendation(None, "Add your monthly income to your profile to see this.")
            return Recommendation(annual * 15, "15 times your annual income.")
        case PolicyType.ACCIDENT:
            if annual is None:
                return Recommendation(None, "Add your monthly income to your profile to see this.")
            return Recommendation(annual * 10, "10 times your annual income.")
        case PolicyType.HEALTH:
            tier = city_tier(city) or "tier2"
            members = 1 + (dependents or 0)
            where = {"metro": "a metro", "tier1": "a tier 1 city", "tier2": "a smaller city"}[tier]
            basis = f"{HEALTH_PER_MEMBER[tier] / 100000:.0f} lakh for each of {members} "
            basis += f"{'person' if members == 1 else 'people'} in {where}."
            if city is None:
                basis += " Add your city to your profile for a closer figure."
            return Recommendation(HEALTH_PER_MEMBER[tier] * members, basis)
        case PolicyType.VEHICLE:
            return Recommendation(None, "Set by your vehicle's insured declared value (IDV).")


class PolicyLike(Protocol):
    policy_type: str
    sum_insured: Decimal
    start_date: date
    end_date: date | None


RenewalStatus = Literal["active", "due", "expired", "upcoming"]


def renewal_status(start: date, end: date | None, today: date) -> RenewalStatus:
    if start > today:
        return "upcoming"
    if end is None:
        return "active"
    if end < today:
        return "expired"
    return "due" if end - today <= RENEWAL_WINDOW else "active"


def is_in_force(p: PolicyLike, today: date) -> bool:
    return renewal_status(p.start_date, p.end_date, today) in ("active", "due")


CoverStatus = Literal["adequate", "gap", "none", "no_target"]


@dataclass(frozen=True)
class Cover:
    policy_type: PolicyType
    existing: Decimal
    recommended: Decimal | None
    gap: Decimal | None
    coverage_pct: Decimal | None
    status: CoverStatus
    basis: str


def cover(
    policies: Sequence[PolicyLike],
    today: date,
    monthly_income: Decimal | None,
    dependents: int | None,
    city: str | None,
) -> list[Cover]:
    out = []
    for t in PolicyType:
        existing = sum(
            (p.sum_insured for p in policies if p.policy_type == t and is_in_force(p, today)), ZERO
        )
        rec = recommend(t, monthly_income, dependents, city)
        if rec.amount is None:
            out.append(Cover(t, existing, None, None, None, "no_target", rec.basis))
            continue
        gap = max(rec.amount - existing, ZERO)
        status: CoverStatus = "none" if existing == 0 else "gap" if gap else "adequate"
        pct = min(existing / rec.amount * 100, Decimal(100)).quantize(Decimal("0.01"))
        out.append(Cover(t, existing, rec.amount, gap, pct, status, rec.basis))
    return out
