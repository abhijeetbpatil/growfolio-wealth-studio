"""The user's figures as the model sees them: an allow-list, so identity (name, email, phone, address,
policy numbers, free-text notes) never leaves the server."""

from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.domain.guardrails import scrub
from app.modules.dashboard.application.service import overview
from app.modules.dashboard.domain.signals import Facts, signals
from app.modules.profile.application.service import get_profile
from app.platform.deps import CurrentUser


async def fact_sheet(session: AsyncSession, user: CurrentUser) -> tuple[dict[str, Any], Facts]:
    """The minimised figures and health signals, plus the raw facts the signals were derived from."""
    dash, facts = await overview(session, user)
    p = await get_profile(session, user.id)
    data = dash.model_dump(mode="json", exclude={"first_name"})
    for g in data["goals"]["top"]:
        g.pop("id")
        g["name"] = scrub(g["name"])  # user-typed, so it can hold anything
    data["about"] = {
        "age": p.age,
        "employment_type": p.employment_type,
        "dependents": p.dependents,
        "marital_status": p.marital_status,
        "risk_appetite": p.risk_appetite,
        "investment_style": p.investment_style,
    }
    data["signals"] = [
        {"area": s.area, "tone": s.tone, "title": s.title, "message": s.message} for s in signals(facts)
    ]
    data["as_of"] = date.today().isoformat()
    return data, facts
