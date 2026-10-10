from enum import StrEnum


class NetWorthCategory(StrEnum):
    # Assets
    CASH = "cash"
    INVESTMENTS = "investments"
    RETIREMENT = "retirement"
    REAL_ESTATE = "real_estate"
    VEHICLES = "vehicles"
    GOLD = "gold"
    OTHER_ASSET = "other_asset"
    # Liabilities
    HOME_LOAN = "home_loan"
    VEHICLE_LOAN = "vehicle_loan"
    PERSONAL_LOAN = "personal_loan"
    EDUCATION_LOAN = "education_loan"
    CREDIT_CARD = "credit_card"
    OTHER_LIABILITY = "other_liability"


LIABILITY_CATEGORIES = frozenset(
    {
        NetWorthCategory.HOME_LOAN,
        NetWorthCategory.VEHICLE_LOAN,
        NetWorthCategory.PERSONAL_LOAN,
        NetWorthCategory.EDUCATION_LOAN,
        NetWorthCategory.CREDIT_CARD,
        NetWorthCategory.OTHER_LIABILITY,
    }
)


class ItemKind(StrEnum):
    ASSET = "asset"
    LIABILITY = "liability"


def kind_of(category: NetWorthCategory) -> ItemKind:
    return ItemKind.LIABILITY if category in LIABILITY_CATEGORIES else ItemKind.ASSET


class AssetType(StrEnum):
    MUTUAL_FUND = "mutual_fund"
    STOCK = "stock"
    FIXED_DEPOSIT = "fixed_deposit"
    PPF_NPS = "ppf_nps"
    BOND = "bond"
    GOLD = "gold"
    REAL_ESTATE = "real_estate"
    REIT = "reit"
    ULIP = "ulip"
    CRYPTO = "crypto"
    OTHER = "other"


class GoalType(StrEnum):
    EMERGENCY_FUND = "emergency_fund"
    RETIREMENT = "retirement"
    CHILD_EDUCATION = "child_education"
    HOUSE = "house"
    CAR = "car"
    MARRIAGE = "marriage"
    TRAVEL = "travel"
    WEALTH_BUILDING = "wealth_building"
    OTHER = "other"


class GoalPriority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PolicyType(StrEnum):
    LIFE = "life"
    HEALTH = "health"
    ACCIDENT = "accident"
    VEHICLE = "vehicle"
