from enum import StrEnum


class RecommendationKind(StrEnum):
    SIP = "sip"
    STOCK = "stock"
    IPO = "ipo"
    GOLD = "gold"
    GOV_BOND = "gov_bond"
    ASSETS = "assets"


class Category(StrEnum):
    EQUITY = "equity"
    DEBT = "debt"
    HYBRID = "hybrid"
    COMMODITIES = "commodities"
