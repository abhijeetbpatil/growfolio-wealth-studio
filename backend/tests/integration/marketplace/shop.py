"""Helpers that build a small catalogue through the admin API."""

import uuid
from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient

API = "/api/v1"
TODAY = date.today()


def key() -> dict[str, str]:
    return {"Idempotency-Key": uuid.uuid4().hex}


async def make_type(client: AsyncClient, admin: dict[str, str], name: str = "Monthly SIP picks") -> str:
    r = await client.post(f"{API}/admin/marketplace/types", json={"kind": "sip", "name": name}, headers=admin)
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def make_rec(client: AsyncClient, admin: dict[str, str], type_id: str, **kw: Any) -> str:
    body = {
        "type_id": type_id,
        "title": "Large-cap index SIP",
        "summary": "A low-cost index fund for long-term SIP investors.",
        "category": "equity",
        "suggested_amount": "5000",
        "tenure": "5+ years",
        "expected_return": "11-13%",
        "list_price": "500",
        "price": "400",
        "published_on": str(TODAY - timedelta(days=1)),
        "expires_on": str(TODAY + timedelta(days=30)),
        "instrument": "Nifty 50 Index Fund - Direct Growth",
        "research_notes": "Tracking error under 0.1% over 3 years.",
        "links": ["https://example.com/factsheet"],
    } | kw
    r = await client.post(f"{API}/admin/marketplace/recommendations", json=body, headers=admin)
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def make_coupon(client: AsyncClient, admin: dict[str, str], **kw: Any) -> str:
    body = {"code": "save10", "percent_off": 10, "expires_on": str(TODAY + timedelta(days=7))} | kw
    r = await client.post(f"{API}/admin/marketplace/coupons", json=body, headers=admin)
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def fund(client: AsyncClient, admin: dict[str, str], user_id: object, amount: str) -> None:
    r = await client.post(
        f"{API}/admin/wallets/{user_id}/entries",
        json={"kind": "credit", "amount": amount, "reason": "Test funds"},
        headers=admin | key(),
    )
    assert r.status_code == 201, r.text


async def buy(client: AsyncClient, me: dict[str, str], coupon: str | None = None) -> Any:
    """Checks out at whatever the cart currently quotes."""
    cart = (
        await client.get(f"{API}/marketplace/cart", params={"coupon": coupon} if coupon else {}, headers=me)
    ).json()
    return await client.post(
        f"{API}/marketplace/checkout",
        json={"coupon_code": coupon, "expected_total": cart["total"]},
        headers=me | key(),
    )
