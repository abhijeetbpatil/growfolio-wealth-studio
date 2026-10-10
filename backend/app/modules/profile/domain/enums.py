from enum import StrEnum


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class MaritalStatus(StrEnum):
    SINGLE = "single"
    MARRIED = "married"
    DIVORCED = "divorced"
    WIDOWED = "widowed"


class EmploymentType(StrEnum):
    SALARIED = "salaried"
    FREELANCER = "freelancer"
    BUSINESS_OWNER = "business_owner"
    RETIRED = "retired"
    STUDENT = "student"
    OTHER = "other"


class EmployerType(StrEnum):
    GOVT = "govt"
    PSU = "psu"
    STARTUP = "startup"
    PRIVATE = "private"


class RiskAppetite(StrEnum):
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    AGGRESSIVE = "aggressive"


class InvestmentStyle(StrEnum):
    DIY = "diy"
    GUIDED = "guided"
    AUTOMATIC = "automatic"
