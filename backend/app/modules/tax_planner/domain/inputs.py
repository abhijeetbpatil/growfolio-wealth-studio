"""Everything the tax maths needs for one person and one year. All amounts are yearly rupees."""

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.modules.tax_planner.domain.rules import AgeGroup

Money = Annotated[Decimal, Field(ge=0, le=Decimal("1e12"), max_digits=15, decimal_places=2)]
ZERO = Decimal(0)


class TaxInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age_group: AgeGroup = AgeGroup.UNDER_60
    resident: bool = True

    # Salary
    salary: Money = Field(ZERO, description="Gross salary including allowances, bonus and employer NPS")
    basic_salary: Money = Field(ZERO, description="Basic pay plus dearness allowance")
    hra_received: Money = ZERO
    rent_paid: Money = ZERO
    metro: bool = Field(False, description="Rents in a city where HRA can be 50% of basic")
    professional_tax: Money = ZERO
    employer_nps: Money = Field(ZERO, description="Employer's NPS contribution, 80CCD(2)")

    # Other income
    business_income: Money = Field(ZERO, description="Profit from business or profession")
    presumptive_business: bool = Field(False, description="Business taxed under 44AD or 44ADA")
    let_out_rent: Money = Field(ZERO, description="Rent received from a let-out property")
    let_out_interest: Money = Field(ZERO, description="Home loan interest on the let-out property")
    self_occupied_interest: Money = Field(ZERO, description="Home loan interest on the home you live in")
    savings_interest: Money = ZERO
    deposit_interest: Money = Field(ZERO, description="Fixed and recurring deposits, bonds")
    dividends: Money = ZERO
    other_income: Money = ZERO

    # Capital gains realised in the year
    stcg_equity: Money = Field(ZERO, description="Listed shares and equity funds held 12 months or less")
    ltcg_equity: Money = Field(ZERO, description="Listed shares and equity funds held over 12 months")
    stcg_other: Money = Field(ZERO, description="Gains taxed at slab rates, including debt funds")
    ltcg_other: Money = Field(ZERO, description="Property, gold and other long-term gains at 12.5%")

    # Old regime deductions
    sec_80c: Money = Field(ZERO, description="EPF, PPF, ELSS, life cover, tuition, home loan principal")
    sec_80ccd_1b: Money = Field(ZERO, description="Your own extra NPS contribution")
    health_premium_self: Money = Field(ZERO, description="Health cover for you, spouse and children")
    health_premium_parents: Money = ZERO
    parents_senior: bool = False
    education_loan_interest: Money = Field(ZERO, description="80E")
    donations: Money = Field(ZERO, description="80G amount you're eligible to deduct")
    other_deductions: Money = Field(ZERO, description="80DD, 80U, 80EEB and similar")

    # Already paid
    tds: Money = Field(ZERO, description="Tax deducted or collected at source for the year")
    advance_tax_paid: Money = ZERO

    @field_validator("basic_salary", "hra_received", "employer_nps")
    @classmethod
    def _within_salary(cls, v: Decimal, info: ValidationInfo) -> Decimal:
        # Declared after `salary`, so it has been validated already (absent only if it failed).
        salary = info.data.get("salary")
        if salary is not None and v > salary:
            raise ValueError("Can't be more than gross salary")
        return v
