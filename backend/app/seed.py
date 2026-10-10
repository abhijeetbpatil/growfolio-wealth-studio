"""Idempotent reference/bootstrap data. Run with `python -m app.seed` after `alembic upgrade head`."""

import asyncio
import logging
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import SessionFactory, engine
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.models import (
    BlogPost,
    Coupon,
    Faq,
    Recommendation,
    RecommendationType,
    Tenant,
    User,
    WalletEntry,
)
from app.modules.wallet.application.service import lock_wallet, post_entry
from app.modules.wallet.domain.ledger import EntryKind
from app.platform.rbac import Role

log = logging.getLogger("app.seed")


async def seed_default_tenant(session: AsyncSession) -> Tenant:
    slug = get_settings().default_tenant_slug
    tenant = await session.scalar(select(Tenant).where(Tenant.slug == slug))
    if tenant is None:
        tenant = Tenant(
            slug=slug,
            name="Growfolio",
            description="Default Growfolio tenant",
            theme_name="theme-default",
            owner_first_name="Growfolio",
            owner_last_name="Admin",
            owner_email="admin@growfolio.local",
            address_line1="—",
            city="Mumbai",
            state="Maharashtra",
            country="India",
            postal_code="400001",
        )
        session.add(tenant)
        await session.flush()
        log.info("created tenant", extra={"slug": slug})
    return tenant


async def seed_user(
    session: AsyncSession,
    tenant: Tenant,
    email: str | None,
    password: SecretStr | None,
    role: Role,
    first: str,
) -> None:
    if not email or not password:
        return
    email = email.strip().lower()
    if await session.scalar(select(User.id).where(User.email == email)):
        return
    session.add(
        User(
            tenant_id=tenant.id,
            email=email,
            password_hash=hash_password(password.get_secret_value()),
            first_name=first,
            last_name="User",
            role=role,
        )
    )
    log.info("created user", extra={"email": email, "role": role})


SAMPLE_NOTE = "Sample content for the demo marketplace. Not investment advice."

# (kind, shelf, title, category, suggested, tenure, expected return, list price, price, instrument)
SAMPLES = [
    ("sip", "SIP picks", "Large-cap index SIP", "equity", 5000, "5+ years", "10-12% p.a.",
     499, 299, "Nifty 50 index fund (direct, growth)"),
    ("sip", "SIP picks", "Flexi-cap SIP for first-time investors", "equity", 3000, "7+ years",
     "11-13% p.a.", 599, 399, "Flexi-cap fund (direct, growth)"),
    ("stock", "Stock ideas", "Private bank with improving asset quality", "equity", 25000,
     "2-3 years", "15-18%", 999, 799, "Large private-sector bank"),
    ("gold", "Gold", "Gold ETF for diversification", "commodities", 10000, "3+ years",
     "Tracks the gold price", 299, 199, "Gold exchange-traded fund"),
    ("gov_bond", "Government bonds", "Short-duration G-sec ladder", "debt", 50000, "1-3 years",
     "7-7.5% p.a.", 399, 399, "Treasury bills and short G-secs"),
    ("assets", "Asset allocation", "Balanced 60/40 portfolio plan", "hybrid", 20000, "5+ years",
     "9-11% p.a.", 799, 599, "Equity index fund + short-duration debt fund"),
]  # fmt: skip


async def seed_catalogue(session: AsyncSession, tenant: Tenant) -> None:
    """A sample marketplace for a fresh install. Skipped once the tenant has any recommendation type."""
    if await session.scalar(select(RecommendationType.id).where(RecommendationType.tenant_id == tenant.id)):
        return
    today = date.today()
    shelves: dict[str, RecommendationType] = {}
    for kind, shelf, title, category, suggested, tenure, ret, list_price, price, instrument in SAMPLES:
        if shelf not in shelves:
            shelves[shelf] = RecommendationType(tenant_id=tenant.id, kind=kind, name=shelf)
            session.add(shelves[shelf])
            await session.flush()
        session.add(
            Recommendation(
                tenant_id=tenant.id,
                type_id=shelves[shelf].id,
                title=title,
                summary=f"{title}. {SAMPLE_NOTE}",
                category=category,
                suggested_amount=Decimal(suggested),
                tenure=tenure,
                expected_return=ret,
                list_price=Decimal(list_price),
                price=Decimal(price),
                published_on=today,
                expires_on=today + timedelta(days=365),
                instrument=instrument,
                research_notes=f"{SAMPLE_NOTE} Replace this catalogue from Admin > Catalogue.",
                links=[],
            )
        )
    session.add(
        Coupon(
            tenant_id=tenant.id,
            code="WELCOME10",
            description="10% off your first order",
            percent_off=10,
            max_discount=Decimal(200),
            expires_on=today + timedelta(days=365),
        )
    )
    log.info("created sample catalogue", extra={"tenant": tenant.slug})


FAQS = [
    ("Getting started", "Is my financial data private?",
     "Yes. Only you can see your figures. Admins manage the catalogue and wallets, but they can't read "
     "your net worth, goals or tax plans."),
    ("Getting started", "Do the calculators give financial advice?",
     "No. They show the maths for the numbers you enter. For advice on your situation, talk to a "
     "registered adviser."),
    ("Smart Picks", "How do I pay for a Smart Pick?",
     "From your Growfolio wallet. An admin adds money to it; you can see every entry under Wallet."),
    ("Smart Picks", "What do I get when I buy a pick?",
     "The full research notes, the exact instrument and the source links. You keep access after the pick "
     "stops being sold."),
    ("Wallet", "Why can't I see a payment button?",
     "Growfolio doesn't take card or UPI payments yet. Ask your admin to add money to your wallet."),
]  # fmt: skip

WELCOME_POST = "\n\n".join(
    [
        "Growfolio brings your money into one place: what you own, what you owe, and where you're heading.",
        "## Start with your net worth",
        "Add your bank balances, investments and loans under **Wealth > Net worth**. "
        "Growfolio keeps snapshots, so you can see the trend.",
        "## Then set a goal",
        "Under **Wealth > Goals**, pick a template, such as a home deposit or your child's education, "
        "and see how much to invest each month.",
        "## Check your tax",
        "**Wealth > Income tax** compares the old and new regimes for this financial year, "
        "using your own figures.",
        "*This post is sample content. Not investment advice.*",
    ]
)


async def seed_content(session: AsyncSession, tenant: Tenant) -> None:
    """Sample help content for a fresh install. Skipped once the tenant has any FAQ or post."""
    if await session.scalar(select(Faq.id).where(Faq.tenant_id == tenant.id)) or await session.scalar(
        select(BlogPost.id).where(BlogPost.tenant_id == tenant.id)
    ):
        return
    for position, (category, question, answer) in enumerate(FAQS):
        session.add(
            Faq(tenant_id=tenant.id, category=category, question=question, answer=answer, position=position)
        )
    session.add(
        BlogPost(
            tenant_id=tenant.id,
            slug="welcome-to-growfolio",
            title="Welcome to Growfolio",
            summary="Three places to start: your net worth, a first goal, and this year's tax.",
            body=WELCOME_POST,
            tags=["getting started"],
            author_name="The Growfolio team",
            is_published=True,
            published_at=datetime.now(UTC),
        )
    )
    log.info("created sample content", extra={"tenant": tenant.slug})


async def seed_demo_funds(session: AsyncSession, email: str | None) -> None:
    """Starter wallet balance for the demo user, once. Real funding is an admin credit."""
    user = await session.scalar(select(User).where(User.email == (email or "").strip().lower()))
    if user is None or await session.scalar(select(WalletEntry.id).where(WalletEntry.user_id == user.id)):
        return
    wallet = await lock_wallet(session, user.id, user.tenant_id)
    post_entry(session, wallet, EntryKind.CREDIT, Decimal(5000), "Demo starter balance")


async def run() -> None:
    s = get_settings()
    async with SessionFactory() as session:
        tenant = await seed_default_tenant(session)
        await seed_user(session, tenant, s.seed_admin_email, s.seed_admin_password, Role.SUPER_ADMIN, "Admin")
        await seed_user(session, tenant, s.seed_demo_email, s.seed_demo_password, Role.USER, "Demo")
        await seed_catalogue(session, tenant)
        await seed_content(session, tenant)
        await session.flush()
        await seed_demo_funds(session, s.seed_demo_email)
        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    configure_logging(get_settings().log_level)
    asyncio.run(run())
