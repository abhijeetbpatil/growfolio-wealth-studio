"""The demo story: the Patil household in Pune, plus enough admin-side activity to demo the console.

    python -m app.seed_demo            # builds the story once; does nothing if it's already there
    python -m app.seed_demo --reset    # deletes the demo data and builds it again

Never runs in production. The two people come from the DEMO_* settings; emails are masked in logs and
passwords are never logged. Everything goes through the real services, so validation and audit rows match
real use. Only timestamps are moved into the past afterwards, so the story has a history.
"""

import argparse
import asyncio
import logging
import random
import secrets
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from pydantic import SecretStr
from sqlalchemy import delete, exists, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import Base, SessionFactory, engine
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.models import (
    AuditLog,
    BlogPost,
    Coupon,
    CouponRedemption,
    Faq,
    NetWorthItem,
    NetWorthSnapshot,
    Order,
    OrderItem,
    Recommendation,
    RecommendationType,
    Tenant,
    User,
    WalletEntry,
)
from app.modules.calculators.application import service as calculators
from app.modules.calculators.schemas.plans import PlanCreate
from app.modules.content.application import blog, faqs
from app.modules.content.schemas.content import FaqCreate, PostCreate
from app.modules.marketplace.application import catalog, coupons, orders
from app.modules.marketplace.schemas.catalog import RecommendationCreate, RecommendationUpdate, TypeCreate
from app.modules.marketplace.schemas.coupons import CouponCreate
from app.modules.marketplace.schemas.orders import CheckoutRequest
from app.modules.profile.application.service import update_profile
from app.modules.profile.schemas.profile import ProfileUpdate
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.schemas.tax import TaxPlanIn
from app.modules.wallet.application.service import admin_post
from app.modules.wallet.schemas.wallet import AdminEntryCreate
from app.modules.wealth.application import goals, insurance, networth, portfolio
from app.modules.wealth.schemas.goals import GoalCreate
from app.modules.wealth.schemas.insurance import PolicyCreate
from app.modules.wealth.schemas.networth import ItemCreate
from app.modules.wealth.schemas.portfolio import HoldingCreate
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rbac import Role
from app.seed import SAMPLE_NOTE, seed_catalogue, seed_content, seed_default_tenant

log = logging.getLogger("app.seed_demo")

D = Decimal
CUSTOMER_DOMAIN = "customers.example.com"
FIRM_SLUG = "sahyadri-wealth"
FIRM_DOMAIN = "sahyadri-wealth.example.com"


def _days(n: int) -> date:
    return date.today() - timedelta(days=n)


def _at(days_ago: int, hour: int = 11) -> datetime:
    """`hour` o'clock India time, `days_ago` days back."""
    return datetime.combine(_days(days_ago), time(hour - 6, 30), tzinfo=UTC)


def _months_ago(d: date, k: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 - k, 12)
    return date(y, m + 1, min(d.day, 28))


def _mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


def _as(user: User) -> CurrentUser:
    return CurrentUser(id=user.id, tenant_id=user.tenant_id, role=user.role, email=user.email)


def _key() -> str:
    return f"demo-{secrets.token_hex(12)}"


# ---- The story ------------------------------------------------------------------------------
# Abhijeet (40, IT, aggressive, DIY) and Smita (37, freelance designer, moderate, guided) Patil, Pune.
# Fictional figures. Instrument names are public funds and listed companies, used as a household would.

ABHIJEET_PROFILE = {
    "first_name": "Abhijeet", "last_name": "Patil", "birth_year": date.today().year - 40, "gender": "male",
    "marital_status": "married", "dependents": 1, "city": "Pune", "state": "Maharashtra",
    "country": "India", "pincode": "411045", "preferred_language": "en", "employment_type": "salaried",
    "employer_type": "private", "industry": "Information technology", "monthly_income": 285000,
    "monthly_expenses": 120000, "risk_appetite": "aggressive", "investment_style": "diy",
}  # fmt: skip
SMITA_PROFILE = {
    "first_name": "Smita", "last_name": "Patil", "birth_year": date.today().year - 37, "gender": "female",
    "marital_status": "married", "dependents": 1, "city": "Pune", "state": "Maharashtra",
    "country": "India", "pincode": "411045", "preferred_language": "en", "employment_type": "freelancer",
    "industry": "Design", "monthly_income": 120000, "monthly_expenses": 55000,
    "risk_appetite": "moderate", "investment_style": "guided",
}  # fmt: skip

# (category, name, amount)
ABHIJEET_ITEMS = [
    ("cash", "HDFC Bank savings account", 320000),
    ("cash", "Emergency fund (sweep-in FD)", 400000),
    ("retirement", "EPF", 1840000),
    ("retirement", "PPF", 960000),
    ("retirement", "NPS Tier I", 620000),
    ("real_estate", "Flat in Baner, Pune", 11500000),
    ("vehicles", "Hyundai Creta (2022)", 900000),
    ("home_loan", "SBI home loan", 5200000),
    ("vehicle_loan", "Car loan", 480000),
]
SMITA_ITEMS = [
    ("cash", "ICICI Bank savings account", 160000),
    ("cash", "Studio current account", 180000),
    ("gold", "Gold jewellery (investment share)", 350000),
    ("retirement", "PPF", 540000),
]

# (asset type, name, invested, current value, purchase date, platform)
ABHIJEET_HOLDINGS = [
    ("mutual_fund", "Parag Parikh Flexi Cap Fund (SIP)", 840000, 1410000, date(2018, 4, 10), "Zerodha Coin"),
    ("mutual_fund", "UTI Nifty 50 Index Fund (SIP)", 600000, 920000, date(2019, 6, 5), "Zerodha Coin"),
    ("mutual_fund", "Axis Small Cap Fund (SIP)", 360000, 605000, date(2021, 1, 8), "Zerodha Coin"),
    ("mutual_fund", "HDFC Mid-Cap Opportunities Fund (SIP)", 240000, 310000, date(2022, 8, 1), "Kuvera"),
    ("stock", "Infosys", 210000, 264000, date(2020, 3, 24), "Zerodha"),
    ("stock", "HDFC Bank", 180000, 205000, date(2021, 11, 15), "Zerodha"),
    ("stock", "Tata Motors", 90000, 76000, date(2024, 7, 15), "Zerodha"),
    ("gold", "Sovereign Gold Bond 2020-21 Series VI", 144000, 296000, date(2020, 9, 1), "RBI Retail Direct"),
    ("reit", "Embassy Office Parks REIT", 120000, 138000, date(2023, 2, 10), "Zerodha"),
]
SMITA_HOLDINGS = [
    ("fixed_deposit", "SBI fixed deposit, 2 years", 300000, 332000, date(2024, 11, 20), "SBI"),
    ("fixed_deposit", "Bajaj Finance fixed deposit", 200000, 214000, date(2025, 9, 1), "Bajaj Finance"),
    ("gold", "Nippon India Gold ETF", 80000, 118000, date(2023, 5, 2), "Groww"),
    ("mutual_fund", "ICICI Prudential Balanced Advantage Fund", 150000, 186000, date(2022, 10, 10), "Groww"),
]

# (type, name, priority, target, saved so far, monthly, expected return %, target date)
ABHIJEET_GOALS = [
    ("child_education", "Aarohi's engineering degree", "high", 4500000, 650000, 15000, 12, date(2036, 6, 1)),
    ("retirement", "Retire at 55", "high", 60000000, 5500000, 25000, 11,
     date(date.today().year + 15, 4, 1)),
    ("travel", "Europe trip with the family", "low", 600000, 340000, 30000, 7, date(2027, 5, 1)),
    ("emergency_fund", "Emergency fund (6 months)", "high", 720000, 400000, 20000, 6, _days(-365)),
]  # fmt: skip
SMITA_GOALS = [
    ("emergency_fund", "Emergency fund (6 months)", "high", 330000, 220000, 10000, 6.5, _days(-300)),
    ("other", "Own design studio", "medium", 1800000, 450000, 20000, 10, date(2029, 4, 1)),
]

# (type, insurer, plan, number, sum insured, premium, start, end, members)
ABHIJEET_POLICIES = [
    ("health", "Star Health", "Family Health Optima", "SH-DEMO-48213", 1000000, 28500, _days(190), _days(-175), 3),
    ("life", "HDFC Life", "Click 2 Protect Life", "HL-DEMO-77120", 5000000, 9800, date(2016, 8, 1),
     date(2046, 8, 1), 1),
    ("vehicle", "ICICI Lombard", "Private car package", "IL-DEMO-30981", 900000, 18200, _days(120), _days(-245), 1),
]  # fmt: skip
SMITA_POLICIES = [
    ("health", "Niva Bupa", "ReAssure 2.0", "NB-DEMO-55102", 500000, 11200, _days(80), _days(-285), 1),
]

# Old regime with home-loan interest, 80C, 80CCD(1B) and 80D. The planner shows him both regimes.
ABHIJEET_TAX = {
    "2025-26": {
        "salary": 3240000, "basic_salary": 1296000, "professional_tax": 2500, "employer_nps": 129600,
        "self_occupied_interest": 410000, "savings_interest": 16000, "dividends": 11000, "ltcg_equity": 120000,
        "sec_80c": 150000, "sec_80ccd_1b": 50000, "health_premium_self": 25000, "health_premium_parents": 32000,
        "parents_senior": True, "tds": 610000,
    },
    "2026-27": {
        "salary": 3420000, "basic_salary": 1368000, "professional_tax": 2500, "employer_nps": 136800,
        "self_occupied_interest": 400000, "savings_interest": 18000, "dividends": 12000, "ltcg_equity": 160000,
        "sec_80c": 150000, "sec_80ccd_1b": 50000, "health_premium_self": 28500, "health_premium_parents": 34000,
        "parents_senior": True, "tds": 320000,
    },
}  # fmt: skip
# Freelance income outside 44ADA, so advance tax is due in four instalments; this year she's behind.
SMITA_TAX = {
    "2025-26": {"business_income": 1380000, "deposit_interest": 32000, "savings_interest": 8000,
                "tds": 14000, "advance_tax_paid": 88000},
    "2026-27": {"business_income": 1440000, "deposit_interest": 38000, "savings_interest": 9000,
                "tds": 9000, "advance_tax_paid": 25000},
}  # fmt: skip

# (calculator, name, description, inputs)
Plans = list[tuple[str, str, str | None, dict[str, Any]]]
ABHIJEET_PLANS: Plans = [
    ("retirement", "Retire at 55", "Can today's SIPs fund 30 years of retirement?", {
        "current_age": 40, "retirement_age": 55, "life_expectancy": 85, "monthly_expenses": 110000,
        "inflation_pct": 6, "pre_retirement_return_pct": 11, "post_retirement_return_pct": 7,
        "current_savings": 5500000, "monthly_investment": 25000}),
    ("child-education", "Aarohi's engineering fees", "Four years of engineering from 2036", {
        "child_age": 8, "course_start_age": 18, "course_cost_today": 2500000, "education_inflation_pct": 10,
        "annual_return_pct": 12, "current_savings": 650000}),
    ("term-insurance", "How much term cover do I need?", "Income replacement plus both loans", {
        "age": 40, "annual_income": 3420000, "outstanding_loans": 5680000, "existing_cover": 5000000,
        "cover_until_age": 60}),
    ("emi", "Home loan EMI", "SBI home loan, outstanding principal", {
        "loan_amount": 5200000, "annual_rate_pct": 8.5, "tenure_months": 180}),
]  # fmt: skip
SMITA_PLANS: Plans = [
    ("emergency-fund", "Freelancer emergency fund", "Six months of essentials, built in eight", {
        "monthly_essential_expenses": 55000, "monthly_emis": 0, "income_stability": "self_employed",
        "dependents": 1, "current_fund": 220000, "months_to_build": 8}),
    ("goal", "Studio fund", "Own studio by April 2029", {
        "goal_amount": 1800000, "years": 3, "inflation_pct": 6, "annual_return_pct": 10,
        "current_savings": 450000}),
    ("sip", "Studio SIP with a 10% step-up", None, {
        "monthly_investment": 20000, "annual_return_pct": 11, "years": 3, "annual_step_up_pct": 10}),
    ("term-insurance", "Term cover for me", "I don't have any yet", {
        "age": 37, "annual_income": 1440000, "outstanding_loans": 0, "existing_cover": 0,
        "cover_until_age": 60}),
]  # fmt: skip

# Smart Picks added to the sample shelves.
# (shelf, title, category, suggested, tenure, return, list price, price, instrument, published days ago)
PICKS = [
    ("SIP picks", "Nifty Next 50 index SIP", "equity", 5000, "7+ years", "11-13% p.a.", 499, 349,
     "Nifty Next 50 index fund (direct, growth)", 240),
    ("SIP picks", "ELSS SIP to fill your 80C", "equity", 12500, "3-year lock-in", "10-12% p.a.", 399, 299,
     "ELSS tax-saver fund (direct, growth)", 220),
    ("Stock ideas", "IT services leader at a fair valuation", "equity", 30000, "2-3 years", "12-15%", 999, 749,
     "Large-cap IT services company", 200),
    ("Stock ideas", "Capital-goods compounder for the capex cycle", "equity", 25000, "3-5 years", "15-20%",
     1199, 899, "Mid-cap capital-goods manufacturer", 150),
    ("Stock ideas", "Consumer staples for a defensive core", "equity", 20000, "2-3 years", "10-12%", 799, 799,
     "Large-cap FMCG company", 100),
    ("Stock ideas", "Festive-season auto demand play", "equity", 20000, "6-12 months", "12-15%", 699, 499,
     "Two-wheeler manufacturer", 330),
    ("Gold", "Sovereign Gold Bonds from the secondary market", "commodities", 25000, "Hold to maturity",
     "Gold price + 2.5% p.a.", 299, 249, "Listed Sovereign Gold Bond series", 210),
    ("Government bonds", "RBI Floating Rate Savings Bond", "debt", 100000, "7 years", "8.05% p.a., resets",
     299, 199, "RBI Floating Rate Savings Bonds 2020 (Taxable)", 230),
    ("Government bonds", "State development loans for steady income", "debt", 50000, "5-10 years",
     "7.2-7.4% p.a.", 399, 299, "State development loans via RBI Retail Direct", 60),
    ("Asset allocation", "Retire-at-55 glide path for a 40-year-old", "hybrid", 50000, "15 years",
     "10-11% p.a.", 1499, 999, "Index funds plus target-maturity debt funds", 180),
    ("Asset allocation", "Emergency fund ladder for freelancers", "debt", 10000, "Rolling 12 months",
     "6.5-7.5% p.a.", 499, 299, "Liquid fund plus short fixed-deposit ladder", 170),
    ("IPO watch", "Upcoming IPO: specialty chemicals maker", "equity", 15000, "Listing to 1 year",
     "Speculative", 599, 399, "Mainboard IPO, specialty chemicals", 20),
]  # fmt: skip
EXPIRED_PICK = "Festive-season auto demand play"
EXPIRED_DAYS_AGO = 30
COUPON_CODES = ["DIWALI15", "FIRST50", "MONSOON20", "SMITA-STUDIO"]

POSTS = [
    ("Old or new tax regime? Run your own numbers", "old-or-new-tax-regime",
     "The new regime is the default, but deductions can still tip the balance. Here's how to check.",
     ["tax"], True, 120, [
         "Since Budget 2025, the new regime's wider slabs mean a salaried income of up to ₹12.75 lakh pays no "
         "tax at all. Above that, the answer depends on your deductions.",
         "## What the old regime still rewards",
         "Home-loan interest on a self-occupied house (up to ₹2 lakh), 80C, 80D health premiums and HRA. "
         "If they add up to a large share of your income, the old regime can still win.",
         "## Check, don't guess",
         "Open **Wealth > Income tax**, enter this year's figures once and compare both regimes side by side.",
     ]),
    ("Step up your SIP every year", "step-up-your-sip",
     "A 10% yearly step-up does more for your corpus than chasing a better fund.",
     ["investing", "sip"], False, 90, [
         "Your salary grows every year. If your SIP doesn't, it shrinks as a share of what you earn.",
         "## The maths",
         "Try the **SIP calculator** with a 10% annual step-up. Over 15 years it can add more to the final "
         "value than two extra percentage points of return.",
         "## Make it automatic",
         "Most platforms let you set a top-up when you start the SIP. Set it once and forget it.",
     ]),
    ("How big should your emergency fund be?", "emergency-fund-size",
     "Six months is a starting point. Freelancers and single-income families need more.",
     ["planning"], False, 60, [
         "An emergency fund pays for life when income stops: a job loss, a hospital stay, a slow quarter.",
         "## Start with essentials",
         "Count rent or EMIs, groceries, utilities, school fees and insurance premiums. Leave out holidays.",
         "## Then adjust for how steady your income is",
         "Salaried with a second earner: 6 months. Single income: 9. Freelance or business income: 9 to 12. "
         "The **Emergency fund calculator** does this for you.",
     ]),
    ("Term insurance first, then everything else", "term-insurance-first",
     "Pure term cover is the cheapest way to protect your family. Buy it before any investment-linked plan.",
     ["insurance"], False, 25, [
         "Term insurance pays your family if you die during the term. That's all it does, which is why it's cheap.",
         "## How much cover",
         "A rough rule is 10 to 15 times your annual income, plus your loans. The **Term insurance calculator** "
         "works it out from your own numbers.",
         "## Why not a ULIP",
         "ULIPs mix insurance and investment, and charge for both. Buy cover and invest separately.",
     ]),
    ("Advance tax for freelancers: the four dates that matter", "advance-tax-for-freelancers",
     "If your tax after TDS is ₹10,000 or more, you pay it during the year, not at filing time.",
     ["tax", "freelancers"], False, None, [
         "Freelancers don't have an employer deducting tax every month, so the law asks you to pay in advance.",
         "## The instalments",
         "15% by 15 June, 45% by 15 September, 75% by 15 December, and all of it by 15 March.",
         "## Draft: add the interest you pay when you're late (234B and 234C)",
     ]),
]  # fmt: skip

FAQS = [
    ("Tax", "Which tax regime does the planner choose for me?",
     "Neither. It works out your tax under both regimes from the same figures and shows which is lower. "
     "You choose the one to file."),
    ("Tax", "When is advance tax due?",
     "If your tax for the year after TDS is ₹10,000 or more, pay it in four instalments: 15% by 15 June, "
     "45% by 15 September, 75% by 15 December and 100% by 15 March. The tax planner shows what's still due."),
    ("Goals", "Why does my goal show a shortfall?",
     "We grow what you've saved and your monthly contribution at the return you entered, then compare the "
     "result with the target. A shortfall means you need a bigger contribution, more time or a smaller target."),
    ("Net worth", "Where does my net-worth history come from?",
     "Growfolio saves your totals whenever you change an item or holding, one snapshot per day."),
    ("Wallet", "Can I withdraw my wallet balance?",
     "Not from the app. Ask your admin, who can post a debit and settle it with you."),
    ("Smart Picks", "What happens when a pick expires?",
     "It leaves the shop, so nobody new can buy it. If you bought it, its research notes stay under Purchases."),
]  # fmt: skip

CUSTOMERS = [
    ("Rohan", "Kulkarni"), ("Priya", "Deshpande"), ("Arjun", "Mehta"), ("Neha", "Joshi"), ("Vikram", "Rao"),
    ("Ananya", "Iyer"), ("Karan", "Shah"), ("Sneha", "Patwardhan"), ("Imran", "Sheikh"), ("Meera", "Nair"),
]  # fmt: skip
FIRM_ADMIN = ("Kavita", "Bhosale")
FIRM_MEMBERS = [("Suresh", "Pawar"), ("Asha", "Gaikwad"), ("Nitin", "Jadhav")]


# ---- Reset ----------------------------------------------------------------------------------


async def _reset(session: AsyncSession, tenant: Tenant, emails: list[str]) -> None:
    """Deletes everything this module creates. The Patils' user rows stay, so a reset never deletes an
    account someone signed up with; their data goes."""
    firm_id = await session.scalar(select(Tenant.id).where(Tenant.slug == FIRM_SLUG))
    synthetic = or_(User.email.like(f"%@{CUSTOMER_DOMAIN}"), User.tenant_id == firm_id)
    ids = list(await session.scalars(select(User.id).where(or_(User.email.in_(emails), synthetic))))
    await session.execute(
        delete(AuditLog).where(
            or_(
                AuditLog.actor_id.in_(ids),
                AuditLog.entity_id.in_([str(i) for i in ids]),
                AuditLog.tenant_id == firm_id,
            )
        )
    )
    # Every per-user table, children first. Orders go before the coupons and picks they point at.
    for table in reversed(Base.metadata.sorted_tables):
        if "user_id" in table.c:
            await session.execute(delete(table).where(table.c.user_id.in_(ids)))
    await session.execute(delete(User).where(synthetic))
    await session.execute(delete(Tenant).where(Tenant.slug == FIRM_SLUG))

    titles = [p[1] for p in PICKS]
    await session.execute(
        delete(Recommendation).where(Recommendation.tenant_id == tenant.id, Recommendation.title.in_(titles))
    )
    await session.execute(
        delete(RecommendationType).where(
            RecommendationType.tenant_id == tenant.id,
            RecommendationType.name == "IPO watch",
            ~exists().where(Recommendation.type_id == RecommendationType.id),
        )
    )
    await session.execute(delete(Coupon).where(Coupon.tenant_id == tenant.id, Coupon.code.in_(COUPON_CODES)))
    # WELCOME10 comes from the base seed and outlives a reset; recount its uses.
    await session.execute(
        text(
            "UPDATE coupons SET uses = (SELECT count(*) FROM coupon_redemptions r WHERE r.coupon_id = coupons.id)"
        )
    )
    await session.execute(
        delete(BlogPost).where(BlogPost.tenant_id == tenant.id, BlogPost.slug.in_([p[1] for p in POSTS]))
    )
    await session.execute(
        delete(Faq).where(Faq.tenant_id == tenant.id, Faq.question.in_([f[1] for f in FAQS]))
    )
    await session.commit()
    log.info("removed demo data", extra={"users": len(ids)})


# ---- Building blocks ------------------------------------------------------------------------


async def _person(
    session: AsyncSession,
    tenant: Tenant,
    email: str,
    password_hash: str,
    first: str,
    last: str,
    joined_days_ago: int,
) -> User:
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(tenant_id=tenant.id, email=email, role=Role.USER, created_at=_at(joined_days_ago))
        session.add(user)
    user.tenant_id, user.password_hash, user.first_name, user.last_name = (
        tenant.id,
        password_hash,
        first,
        last,
    )
    user.is_active = True
    await session.flush()
    return user


async def _promote(session: AsyncSession, user: User, role: Role, by: User | None, days_ago: int) -> None:
    """Same audit row as PUT /admin/users/{id}/role, dated into the story."""
    if user.role == role:
        return
    before, user.role = user.role, role
    record(
        session,
        "user.role_changed",
        actor_id=by.id if by else None,
        tenant_id=user.tenant_id,
        entity_type="user",
        entity_id=user.id,
        data={"from": before, "to": role},
    )
    await session.flush()
    await _date_audit(session, user.id, _at(days_ago))


async def _date_audit(session: AsyncSession, entity_id: object, at: datetime) -> None:
    await session.execute(
        update(AuditLog)
        .where(AuditLog.entity_id == str(entity_id))
        .values(created_at=at)
        .execution_options(synchronize_session=False)
    )


# ponytail: services stamp created_at with now(), which is one value per transaction, so we can't tell rows
# apart by time. Instead each event's rows are found by the ids the service returned and moved into the past.
async def _date_entry(session: AsyncSession, entry_id: uuid.UUID, at: datetime) -> None:
    await session.execute(
        update(WalletEntry)
        .where(WalletEntry.id == entry_id)
        .values(created_at=at)
        .execution_options(synchronize_session=False)
    )
    await _date_audit(session, entry_id, at)


async def _date_order(session: AsyncSession, order_id: uuid.UUID, at: datetime) -> None:
    for model in (OrderItem, CouponRedemption):
        await session.execute(
            update(model)
            .where(model.order_id == order_id)
            .values(created_at=at)
            .execution_options(synchronize_session=False)
        )
    await session.execute(
        update(Order)
        .where(Order.id == order_id)
        .values(created_at=at)
        .execution_options(synchronize_session=False)
    )
    entry_id = await session.scalar(select(Order.wallet_entry_id).where(Order.id == order_id))
    if entry_id:
        await _date_entry(session, entry_id, at)
    await _date_audit(session, order_id, at)


async def _credit(
    session: AsyncSession, admin: User, user: User, amount: int, reason: str, days_ago: int
) -> None:
    body = AdminEntryCreate(kind="credit", amount=D(amount), reason=reason)
    entry = await admin_post(session, _as(admin), user.id, body, _key(), None)
    await _date_entry(session, entry.id, _at(days_ago, 10))
    await session.commit()


async def _buy(
    session: AsyncSession, user: User, picks: list[uuid.UUID], coupon: str | None, days_ago: int
) -> None:
    buyer = _as(user)
    for rec_id in picks:
        await orders.add_to_cart(session, buyer, rec_id)
    cart = await orders.get_cart(session, buyer, coupon)
    body = CheckoutRequest(coupon_code=coupon, expected_total=cart.total)
    order = await orders.checkout(session, buyer, body, _key(), None)
    await _date_order(session, order.id, _at(days_ago, 20))
    await session.commit()


async def _household(
    session: AsyncSession,
    user: User,
    profile: dict[str, Any],
    items: list[tuple[str, str, int]],
    holdings: list[tuple[str, str, int, int, date, str]],
    goal_rows: list[tuple[Any, ...]],
    policies: list[tuple[Any, ...]],
    tax_plans: dict[str, dict[str, Any]],
    regime: str,
    plans: Plans,
    history_seed: int,
) -> None:
    me = _as(user)
    await update_profile(session, user.id, ProfileUpdate.model_validate(profile))
    for category, name, amount in items:
        await networth.create_item(
            session, me, ItemCreate.model_validate({"category": category, "name": name, "amount": amount})
        )
    for asset_type, name, invested, value, bought, platform in holdings:
        body = {"asset_type": asset_type, "name": name, "amount_invested": invested, "current_value": value,
                "purchase_date": bought, "platform": platform}  # fmt: skip
        await portfolio.create_holding(session, me, HoldingCreate.model_validate(body))
    for goal_type, name, priority, target, saved, monthly, ret, when in goal_rows:
        body = {"goal_type": goal_type, "name": name, "priority": priority, "target_amount": target,
                "current_amount": saved, "monthly_contribution": monthly, "expected_return_pct": ret,
                "target_date": when}  # fmt: skip
        await goals.create_goal(session, me, GoalCreate.model_validate(body))
    for policy_type, insurer, plan, number, cover, premium, start, end, members in policies:
        body = {"policy_type": policy_type, "insurer": insurer, "plan_name": plan, "policy_number": number,
                "sum_insured": cover, "annual_premium": premium, "start_date": start, "end_date": end,
                "members_covered": members}  # fmt: skip
        await insurance.create_policy(session, me, PolicyCreate.model_validate(body))
    for code, inputs in tax_plans.items():
        await tax.save_plan(session, me, code, TaxPlanIn.model_validate({"regime": regime, "inputs": inputs}))
    for calc, name, description, inputs in plans:
        plan = PlanCreate(calculator=calc, name=name, description=description, inputs=inputs)
        await calculators.create_plan(session, me, plan)
    await _history(session, me, history_seed)


async def _history(session: AsyncSession, user: CurrentUser, seed: int) -> None:
    """23 month-end snapshots before today's real one."""
    now = await session.scalar(
        select(NetWorthSnapshot).where(
            NetWorthSnapshot.user_id == user.id, NetWorthSnapshot.as_of == date.today()
        )
    )
    assert now is not None, "creating items refreshes today's snapshot"
    rng = random.Random(seed)
    for k in range(1, 24):
        # ponytail: an invented path (about 1% a month of growth, noise, a dip around ten months ago and loans
        # paid down), not market data. Good enough for a chart; real history comes from real snapshots.
        dip = 0.05 if 9 <= k <= 11 else 0.0
        growth = (1 - 0.011 * k) * (1 + rng.uniform(-0.012, 0.012) - dip)
        assets = (now.assets * D(str(round(growth, 4)))).quantize(D(1))
        liabilities = (now.liabilities * D(str(round(1 + 0.009 * k, 4)))).quantize(D(1))
        session.add(
            NetWorthSnapshot(
                user_id=user.id,
                tenant_id=user.tenant_id,
                as_of=_months_ago(date.today(), k),
                assets=assets,
                liabilities=liabilities,
                net_worth=assets - liabilities,
            )
        )
    await session.commit()


async def _catalogue(
    session: AsyncSession, admin: User, tenant: Tenant, member_email: str
) -> dict[str, uuid.UUID]:
    """More picks on the sample shelves, a new IPO shelf and four coupons. Returns pick ids by title."""
    me = _as(admin)
    shelves = {
        t.name: t.id
        for t in await session.scalars(
            select(RecommendationType).where(RecommendationType.tenant_id == tenant.id)
        )
    }
    if "IPO watch" not in shelves:
        shelf_body = TypeCreate.model_validate(
            {"kind": "ipo", "name": "IPO watch", "description": "Upcoming listings"}
        )
        shelves["IPO watch"] = (await catalog.create_type(session, me, tenant.id, shelf_body)).id
    ids = {}
    for shelf, title, category, suggested, tenure, ret, list_price, price, instrument, published in PICKS:
        body = {
            "type_id": shelves[shelf], "title": title, "summary": f"{title}. {SAMPLE_NOTE}", "category": category,
            "suggested_amount": suggested, "tenure": tenure, "expected_return": ret, "instrument": instrument,
            "research_notes": f"Why we like it, the risks, and when to exit. {SAMPLE_NOTE}",
            "list_price": list_price, "price": price, "published_on": _days(published),
            "expires_on": _days(-365),
        }  # fmt: skip
        rec = await catalog.create_recommendation(
            session, me, tenant.id, RecommendationCreate.model_validate(body)
        )
        ids[title] = rec.id
    for code, description, pct, cap, uses, expires, allowed in [
        ("DIWALI15", "Diwali offer: 15% off, up to ₹250", 15, 250, None, 30, None),
        ("FIRST50", "Half price on a first pick, for the first three buyers", 50, 300, 3, 60, None),
        ("MONSOON20", "Monsoon offer", 20, 200, None, -40, None),
        ("SMITA-STUDIO", "Personal offer for Smita", 20, 300, None, 45, [member_email]),
    ]:
        body = {"code": code, "description": description, "percent_off": pct, "max_discount": cap,
                "max_uses": uses, "expires_on": _days(-expires), "allowed_emails": allowed}  # fmt: skip
        await coupons.create_coupon(session, me, tenant.id, CouponCreate.model_validate(body))
    return ids


async def _content(session: AsyncSession, admin: User, tenant: Tenant) -> None:
    me = _as(admin)
    for title, slug, summary, tags, featured, days_ago, paragraphs in POSTS:
        body = PostCreate(
            title=title,
            slug=slug,
            summary=summary,
            body="\n\n".join([*paragraphs, "*Sample content. Not investment advice.*"]),
            tags=tags,
            author_name="Growfolio Research",
            is_featured=featured,
            is_published=days_ago is not None,
        )
        post = await blog.create(session, me, tenant.id, body)
        if days_ago is not None:
            await session.execute(
                update(BlogPost)
                .where(BlogPost.id == post.id)
                .values(published_at=_at(days_ago, 9), created_at=_at(days_ago + 2, 9))
                .execution_options(synchronize_session=False)
            )
    start = await session.scalar(
        select(Faq.position).where(Faq.tenant_id == tenant.id).order_by(Faq.position.desc())
    )
    for offset, (category, question, answer) in enumerate(FAQS, start=(start or 0) + 1):
        faq = FaqCreate(question=question, answer=answer, category=category, position=offset)
        await faqs.create(session, me, tenant.id, faq)
    await session.commit()


async def _firm(session: AsyncSession, abhijeet: User, unusable: str) -> None:
    """A white-label advisory firm with its own admin and members, to show tenant isolation."""
    firm = Tenant(
        id=uuid.uuid4(),
        slug=FIRM_SLUG,
        name="Sahyadri Wealth Advisors",
        description="Fee-only advisory firm in Nashik (demo tenant)",
        theme_name="theme-default",
        owner_first_name=FIRM_ADMIN[0],
        owner_last_name=FIRM_ADMIN[1],
        owner_email=f"kavita@{FIRM_DOMAIN}",
        address_line1="2nd floor, Gangapur Road",
        city="Nashik",
        state="Maharashtra",
        country="India",
        postal_code="422013",
        created_at=_at(120),
    )
    session.add(firm)
    record(
        session,
        "tenant.created",
        actor_id=abhijeet.id,
        tenant_id=firm.id,
        entity_type="tenant",
        entity_id=firm.id,
        data={"slug": firm.slug},
    )
    await session.flush()
    await _date_audit(session, firm.id, _at(120))
    kavita = await _person(session, firm, f"kavita@{FIRM_DOMAIN}", unusable, *FIRM_ADMIN, 119)
    await _promote(session, kavita, Role.TENANT_ADMIN, abhijeet, 119)
    await session.commit()
    for i, (first, last) in enumerate(FIRM_MEMBERS):
        member = await _person(
            session,
            firm,
            f"{first.lower()}.{last.lower()}@{FIRM_DOMAIN}",
            unusable,
            first,
            last,
            100 - i * 20,
        )
        await session.commit()
        await _credit(session, kavita, member, 2000, "Onboarding credit", 99 - i * 20)


async def _sales(
    session: AsyncSession, abhijeet: User, tenant: Tenant, picks: dict[str, uuid.UUID], unusable: str
) -> int:
    """Ten customers over six months: top-ups from Abhijeet, then 0-3 orders each. FIRST50 runs out."""
    rng = random.Random(2024)
    published = {p[1]: p[9] for p in PICKS}
    first50_left, count = 3, 0
    for i, (first, last) in enumerate(CUSTOMERS):
        joined = 200 - i * 15
        customer = await _person(
            session,
            tenant,
            f"{first.lower()}.{last.lower()}@{CUSTOMER_DOMAIN}",
            unusable,
            first,
            last,
            joined,
        )
        await session.commit()
        await _credit(session, abhijeet, customer, 5000, "Wallet top-up (bank transfer received)", joined - 1)
        purchases = [2, 3, 1, 2, 0, 3, 1, 2, 1, 2][i]
        owned: set[str] = set()
        for n in range(purchases):
            day = max(3, joined - 3 - n * (joined // (purchases + 1)))
            if n == 2:
                await _credit(
                    session, abhijeet, customer, 3000, "Wallet top-up (bank transfer received)", day + 1
                )
            # On sale that day: published by then, and the expired pick only before it expired.
            on_sale = sorted(
                t for t, p in published.items()
                if p >= day and t not in owned and not (t == EXPIRED_PICK and day <= EXPIRED_DAYS_AGO)
            )  # fmt: skip
            chosen = rng.sample(on_sale, k=min(len(on_sale), rng.choice([1, 1, 2])))
            owned.update(chosen)
            coupon = None
            if n == 0 and first50_left:
                coupon, first50_left = "FIRST50", first50_left - 1
            elif day <= 20:
                coupon = "DIWALI15"
            await _buy(session, customer, [picks[t] for t in chosen], coupon, day)
            count += 1
    return count


async def _smita_shops(
    session: AsyncSession, abhijeet: User, smita: User, picks: dict[str, uuid.UUID]
) -> None:
    """Three orders (the first with WELCOME10) and one pick left in the cart, with her personal coupon unused."""
    await _credit(session, abhijeet, smita, 5000, "Wallet top-up for Smart Picks", 150)
    await _buy(session, smita, [picks["Emergency fund ladder for freelancers"]], "WELCOME10", 148)
    await _buy(
        session,
        smita,
        [picks["ELSS SIP to fill your 80C"], picks["Sovereign Gold Bonds from the secondary market"]],
        None,
        95,
    )
    await _credit(session, abhijeet, smita, 3000, "Wallet top-up for Smart Picks", 62)
    await _buy(session, smita, [picks["State development loans for steady income"]], None, 40)
    await orders.add_to_cart(session, _as(smita), picks["Nifty Next 50 index SIP"])


# ---- Entry point ----------------------------------------------------------------------------


async def seed(session: AsyncSession, *, reset: bool = False) -> bool:
    """Builds the story. Returns False when it was skipped."""
    s = get_settings()
    if s.environment == "production":
        raise SystemExit("The demo story never runs in production.")
    people: list[tuple[str | None, SecretStr | None]] = [
        (s.demo_admin_email, s.demo_admin_password),
        (s.demo_member_email, s.demo_member_password),
    ]
    if not all(email and password for email, password in people):
        log.warning("demo story skipped: set DEMO_ADMIN_EMAIL/PASSWORD and DEMO_MEMBER_EMAIL/PASSWORD")
        return False
    admin_email, member_email = (str(e).strip().lower() for e, _ in people)
    admin_password, member_password = (p.get_secret_value() for _, p in people if p)

    tenant = await seed_default_tenant(session)
    await seed_catalogue(session, tenant)  # the base shelves and WELCOME10, if app.seed hasn't run
    await seed_content(session, tenant)
    await session.commit()

    if reset:
        await _reset(session, tenant, [admin_email, member_email])
    elif await session.scalar(
        select(exists().where(NetWorthItem.user_id == User.id, User.email == admin_email))
    ):
        log.info("demo story already there; run with --reset to rebuild it")
        return False

    abhijeet = await _person(
        session, tenant, admin_email, hash_password(admin_password), "Abhijeet", "Patil", 700
    )
    smita = await _person(
        session, tenant, member_email, hash_password(member_password), "Smita", "Patil", 690
    )
    await _promote(session, abhijeet, Role.SUPER_ADMIN, None, 700)
    if smita.role != Role.USER:
        await _promote(session, smita, Role.USER, abhijeet, 690)
    await session.commit()

    await _content(session, abhijeet, tenant)
    picks = await _catalogue(session, abhijeet, tenant, member_email)
    await _household(session, abhijeet, ABHIJEET_PROFILE, ABHIJEET_ITEMS, ABHIJEET_HOLDINGS, ABHIJEET_GOALS,
                     ABHIJEET_POLICIES, ABHIJEET_TAX, "old", ABHIJEET_PLANS, history_seed=40)  # fmt: skip
    await _household(session, smita, SMITA_PROFILE, SMITA_ITEMS, SMITA_HOLDINGS, SMITA_GOALS, SMITA_POLICIES,
                     SMITA_TAX, "new", SMITA_PLANS, history_seed=37)  # fmt: skip
    unusable = hash_password(secrets.token_urlsafe(32))  # synthetic people can't sign in
    await _firm(session, abhijeet, unusable)
    orders_placed = await _sales(session, abhijeet, tenant, picks, unusable)
    await _smita_shops(session, abhijeet, smita, picks)

    # Sold until a month ago, now off the shelf.
    expired = RecommendationUpdate(expires_on=_days(EXPIRED_DAYS_AGO))
    await catalog.update_recommendation(session, _as(abhijeet), picks[EXPIRED_PICK], expired)

    log.info(
        "demo story ready",
        extra={
            "super_admin": _mask(admin_email),
            "member": _mask(member_email),
            "customers": len(CUSTOMERS),
            "customer_orders": orders_placed,
            "tenant": FIRM_SLUG,
        },
    )
    return True


async def _main(reset: bool) -> None:
    async with SessionFactory() as session:
        await seed(session, reset=reset)
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the Patil household demo story. Never in production.")
    parser.add_argument("--reset", action="store_true", help="delete the demo data first, then rebuild it")
    args = parser.parse_args()
    configure_logging(get_settings().log_level)
    asyncio.run(_main(args.reset))
