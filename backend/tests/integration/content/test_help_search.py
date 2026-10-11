"""Help search over the tenant's shown FAQs and published posts, and the unanswered-question queue admins
turn into FAQs."""

import uuid

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, HelpQuestion
from app.platform.rbac import Role
from tests.helpers import auth, login, other_tenant
from tests.integration.content.test_content_api import admin_and_reader, post_body

API = "/api/v1"


async def _faq(client: AsyncClient, admin: dict[str, str], **kw: object) -> dict:
    r = await client.post(f"{API}/admin/content/faqs", json=kw, headers=admin)
    assert r.status_code == 201, r.text
    return dict(r.json())


async def test_search_finds_shown_faqs_and_published_posts_only(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me = await admin_and_reader(client, make_user)
    shown = await _faq(client, admin, question="How do I top up my wallet?", answer="Open Wallet, Add money.")
    await _faq(client, admin, question="Wallet limits", answer="Hidden for now.", is_active=False)
    await client.post(
        f"{API}/admin/content/posts",
        json=post_body(title="Wallet basics", slug="wallet-basics", is_published=True),
        headers=admin,
    )
    await client.post(
        f"{API}/admin/content/posts", json=post_body(title="Wallet draft", slug="wallet-draft"), headers=admin
    )
    other = await other_tenant(session)
    await make_user("outsider@example.com", tenant_id=other.id)

    assert (await client.get(f"{API}/content/help/search", params={"q": "wallet"})).status_code == 401
    r = await client.get(
        f"{API}/content/help/search", params={"q": "how do I add money to my wallet"}, headers=me
    )
    assert r.status_code == 200
    hits = r.json()
    assert hits[0]["id"] == shown["id"] and hits[0]["kind"] == "faq"
    assert {(h["kind"], h["slug"]) for h in hits} == {("faq", None), ("post", "wallet-basics")}

    outsider = auth(await login(client, "outsider@example.com"))
    assert (
        await client.get(f"{API}/content/help/search", params={"q": "wallet"}, headers=outsider)
    ).json() == []
    assert (await client.get(f"{API}/content/help/search", params={"q": "x"}, headers=me)).status_code == 422


async def test_unanswered_questions_are_cleared_by_hand_or_by_the_faq_that_answers_them(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me = await admin_and_reader(client, make_user)
    tenant_id = (await make_user("x@example.com")).tenant_id
    other = await other_tenant(session)
    rows = [HelpQuestion(id=uuid.uuid4(), tenant_id=tenant_id, question=f"Question {i}") for i in range(3)]
    elsewhere = HelpQuestion(id=uuid.uuid4(), tenant_id=other.id, question="Not yours")
    session.add_all([*rows, elsewhere])
    await session.flush()

    assert (await client.get(f"{API}/admin/content/help-questions", headers=me)).status_code == 403
    r = await client.get(f"{API}/admin/content/help-questions", headers=admin)
    assert {q["id"] for q in r.json()} == {str(q.id) for q in rows}

    # Clearing another tenant's question is a no-op, not an error.
    r = await client.post(
        f"{API}/admin/content/help-questions/clear",
        json={"ids": [str(rows[0].id), str(elsewhere.id)]},
        headers=admin,
    )
    assert r.status_code == 204
    await session.refresh(elsewhere)
    assert elsewhere.resolved_at is None

    await _faq(client, admin, question="Answered?", answer="Yes.", resolves=[str(rows[1].id)])
    r = await client.get(f"{API}/admin/content/help-questions", headers=admin)
    assert [q["id"] for q in r.json()] == [str(rows[2].id)]

    actions = list(await session.scalars(select(AuditLog.action).where(AuditLog.tenant_id == tenant_id)))
    assert "content.help_questions_cleared" in actions
    created = await session.scalar(select(AuditLog).where(AuditLog.action == "content.faq_created"))
    assert created is not None and created.data["resolved"] == 1


async def test_super_admin_picks_the_tenant(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    await make_user("root@example.com", role=Role.SUPER_ADMIN)
    root = auth(await login(client, "root@example.com"))
    other = await other_tenant(session)
    session.add(HelpQuestion(id=uuid.uuid4(), tenant_id=other.id, question="Over there"))
    await session.flush()
    r = await client.get(
        f"{API}/admin/content/help-questions", params={"tenant_id": str(other.id)}, headers=root
    )
    assert [q["question"] for q in r.json()] == ["Over there"]
