from httpx import AsyncClient

from tests.helpers import auth, login


async def test_profile_created_on_first_read_and_patch(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("p@example.com")
    h = auth(await login(client, "p@example.com"))

    r = await client.get("/api/v1/profile", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["completion_pct"] == 0
    assert r.json()["monthly_surplus"] is None

    r = await client.patch(
        "/api/v1/profile",
        headers=h,
        json={
            "first_name": "Priya",
            "monthly_income": "150000.50",
            "monthly_expenses": 90000,
            "risk_appetite": "moderate",
            "birth_year": 1990,
            "dependents": 2,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["first_name"] == "Priya"
    assert body["monthly_surplus"] == "60000.50"
    assert body["risk_appetite"] == "moderate"
    assert body["completion_pct"] > 0

    # Partial update leaves other fields alone; null clears an optional field.
    r = await client.patch("/api/v1/profile", headers=h, json={"dependents": None})
    assert r.json()["dependents"] is None
    assert r.json()["monthly_income"] == "150000.50"
    me = await client.get("/api/v1/auth/me", headers=h)
    assert me.json()["first_name"] == "Priya"


async def test_profile_validation(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("v@example.com")
    h = auth(await login(client, "v@example.com"))
    for bad in (
        {"monthly_income": -1},
        {"risk_appetite": "yolo"},
        {"avatar_url": "javascript:alert(1)"},
        {"first_name": None},
        {"birth_year": 3000},
        {"monthly_income": "1.001"},
    ):
        r = await client.patch("/api/v1/profile", headers=h, json=bad)
        assert r.status_code in (400, 422), (bad, r.text)


async def test_profile_requires_auth(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/profile")).status_code == 401


async def test_profile_created_by_a_parallel_request_is_reused(session, make_user) -> None:  # type: ignore[no-untyped-def]
    """Dashboard and insights load together for a new user; the second to create the profile must not fail."""
    from sqlalchemy import insert

    from app.modules.profile.application.service import get_profile
    from app.modules.profile.infrastructure.models import UserProfile

    user = await make_user("race@example.com")
    real_get = session.get

    async def get_after_other_insert(model, ident, **kw):  # type: ignore[no-untyped-def]
        if model is UserProfile and not getattr(get_after_other_insert, "done", False):
            get_after_other_insert.done = True  # type: ignore[attr-defined]
            # The other request inserts between our lookup and our insert.
            await session.execute(insert(UserProfile).values(user_id=ident))
            return None
        return await real_get(model, ident, **kw)

    session.get = get_after_other_insert
    out = await get_profile(session, user.id)
    assert out.user_id == user.id
