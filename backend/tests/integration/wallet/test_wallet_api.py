import csv
import io
import uuid
from decimal import Decimal

from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, User
from app.platform.rbac import Role
from tests.helpers import auth, login, other_tenant

API = "/api/v1"


def key() -> dict[str, str]:
    return {"Idempotency-Key": uuid.uuid4().hex}


async def admin_and_user(client: AsyncClient, make_user) -> tuple[dict[str, str], dict[str, str], User]:  # type: ignore[no-untyped-def]
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    user = await make_user("saver@example.com")
    return (
        auth(await login(client, "admin@example.com")),
        auth(await login(client, "saver@example.com")),
        user,
    )


async def post(
    client: AsyncClient,
    admin: dict[str, str],
    user: User,
    kind: str,
    amount: str,
    idem: dict[str, str] | None = None,
) -> Response:
    return await client.post(
        f"{API}/admin/wallets/{user.id}/entries",
        json={"kind": kind, "amount": amount, "reason": "Top-up by bank transfer"},
        headers=admin | (idem or key()),
    )


async def test_new_user_has_an_empty_wallet(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user()
    me = auth(await login(client, "user@example.com"))
    r = await client.get(f"{API}/wallet", headers=me)
    assert r.json() == {"balance": "0", "total_credits": "0", "total_debits": "0", "entry_count": 0}
    assert (await client.get(f"{API}/wallet/entries", headers=me)).json() == {"items": [], "total": 0}


async def test_credit_debit_adjust_and_overdraft(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, user = await admin_and_user(client, make_user)

    r = await post(client, admin, user, "credit", "1000")
    assert r.status_code == 201, r.text
    assert (r.json()["amount"], r.json()["balance_after"], r.json()["kind"]) == (
        "1000.00",
        "1000.00",
        "credit",
    )
    assert len(r.json()["reference"]) == 8

    r = await post(client, admin, user, "debit", "1000.01")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "insufficient_funds"

    assert (await post(client, admin, user, "debit", "250.50")).json()["balance_after"] == "749.50"
    r = await post(client, admin, user, "adjustment", "800")
    assert (r.json()["amount"], r.json()["balance_after"]) == ("50.50", "800.00")
    assert (await post(client, admin, user, "adjustment", "800")).json()["error"]["code"] == "invalid_amount"
    assert (await post(client, admin, user, "credit", "0")).status_code == 400

    summary = (await client.get(f"{API}/wallet", headers=me)).json()
    assert summary == {
        "balance": "800.00",
        "total_credits": "1050.50",
        "total_debits": "250.50",
        "entry_count": 3,
    }
    entries = (await client.get(f"{API}/wallet/entries?kind=credit", headers=me)).json()
    assert entries["total"] == 1
    assert entries["items"][0]["description"] == "Top-up by bank transfer"

    actions = set(await session.scalars(select(AuditLog.action).where(AuditLog.action.like("wallet.%"))))
    assert actions == {"wallet.credit", "wallet.debit", "wallet.adjustment"}


async def test_replayed_idempotency_key_posts_once(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    admin, me, user = await admin_and_user(client, make_user)
    same = key()
    first = await post(client, admin, user, "credit", "500", idem=same)
    again = await post(client, admin, user, "credit", "500", idem=same)
    assert again.json()["id"] == first.json()["id"]
    assert (await client.get(f"{API}/wallet", headers=me)).json()["balance"] == "500.00"

    r = await client.post(
        f"{API}/admin/wallets/{user.id}/entries",
        json={"kind": "credit", "amount": "1", "reason": "x" * 3},
        headers=admin,
    )
    assert r.status_code == 422  # the key is required


async def test_wallet_admin_rbac_and_tenant_isolation(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, user = await admin_and_user(client, make_user)
    assert (await client.get(f"{API}/admin/wallets", headers=me)).status_code == 403
    assert (await post(client, me, user, "credit", "10")).status_code == 403

    other = await other_tenant(session)
    stranger = await make_user("stranger@example.com", tenant_id=other.id)
    assert (await post(client, admin, stranger, "credit", "10")).status_code == 404
    assert (await client.get(f"{API}/admin/wallets/{stranger.id}", headers=admin)).status_code == 404
    emails = [w["email"] for w in (await client.get(f"{API}/admin/wallets", headers=admin)).json()["items"]]
    assert "stranger@example.com" not in emails
    assert {"saver@example.com", "admin@example.com"} <= set(emails)  # listed even without a wallet


async def test_admin_views_summary_and_csv_export(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, _, user = await admin_and_user(client, make_user)
    user.first_name = "=HYPERLINK(evil)"
    await session.flush()
    await post(client, admin, user, "credit", "300")
    await post(client, admin, user, "debit", "100")

    detail = (await client.get(f"{API}/admin/wallets/{user.id}", headers=admin)).json()
    assert detail["wallet"]["balance"] == "200.00"
    assert detail["summary"]["entry_count"] == 2
    assert (await client.get(f"{API}/admin/wallets/{user.id}/entries", headers=admin)).json()["total"] == 2

    s = (await client.get(f"{API}/admin/wallets/summary", headers=admin)).json()
    assert (Decimal(s["total_balance"]), s["funded_wallets"], s["entry_count"]) == (Decimal(200), 1, 2)
    funded = (await client.get(f"{API}/admin/wallets?funded_only=true", headers=admin)).json()
    assert [w["email"] for w in funded["items"]] == ["saver@example.com"]

    r = await client.get(f"{API}/admin/wallets/export.csv", headers=admin)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0][0] == "Reference"
    assert len(rows) == 3
    assert rows[1][3].startswith("'=")  # formula neutralised
    assert await session.scalar(select(AuditLog.id).where(AuditLog.action == "wallet.exported"))


async def test_admin_cannot_move_money_in_their_own_wallet(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    me = await make_user("boss@example.com", role=Role.SUPER_ADMIN)
    admin = auth(await login(client, "boss@example.com"))
    r = await post(client, admin, me, "credit", "1000")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "own_wallet"
    assert (await client.get(f"{API}/wallet", headers=admin)).json()["balance"] == "0"
