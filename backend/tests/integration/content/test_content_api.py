from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.platform.rbac import Role
from tests.helpers import auth, login, other_tenant

API = "/api/v1"


def post_body(**kw: Any) -> dict[str, Any]:
    return {
        "title": "SIP vs lumpsum in 2026",
        "summary": "When a monthly SIP beats a one-off investment, and when it doesn't.",
        "body": "## The short answer\n\nIt depends on <b>timing</b>.",
        "author_name": "Asha Rao",
        "tags": ["SIP", "basics"],
    } | kw


async def admin_and_reader(client: AsyncClient, make_user) -> tuple[dict[str, str], dict[str, str]]:  # type: ignore[no-untyped-def]
    await make_user("editor@example.com", role=Role.TENANT_ADMIN)
    await make_user("reader@example.com")
    return auth(await login(client, "editor@example.com")), auth(await login(client, "reader@example.com"))


async def test_drafts_stay_hidden_until_published(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me = await admin_and_reader(client, make_user)
    r = await client.post(f"{API}/admin/content/posts", json=post_body(), headers=admin)
    assert r.status_code == 201, r.text
    post = r.json()
    assert post["slug"] == "sip-vs-lumpsum-in-2026"
    assert post["tags"] == ["sip", "basics"]
    assert post["published_at"] is None

    assert (await client.get(f"{API}/content/blog", headers=me)).json()["total"] == 0
    assert (await client.get(f"{API}/content/blog/{post['slug']}", headers=me)).status_code == 404

    r = await client.patch(
        f"{API}/admin/content/posts/{post['id']}", json={"is_published": True}, headers=admin
    )
    first_published = r.json()["published_at"]
    assert first_published is not None

    page = (await client.get(f"{API}/content/blog", params={"tag": "SIP"}, headers=me)).json()
    assert page["total"] == 1
    assert page["items"][0]["reading_minutes"] == 1
    assert "body" not in page["items"][0]
    detail = (await client.get(f"{API}/content/blog/{post['slug']}", headers=me)).json()
    # Stored as written: the reader renders Markdown as text, so HTML is never executed.
    assert "<b>timing</b>" in detail["body"]
    assert (await client.get(f"{API}/content/blog/tags", headers=me)).json() == [
        {"tag": "basics", "posts": 1},
        {"tag": "sip", "posts": 1},
    ]

    # Unpublishing and republishing keeps the original date.
    await client.patch(f"{API}/admin/content/posts/{post['id']}", json={"is_published": False}, headers=admin)
    r = await client.patch(
        f"{API}/admin/content/posts/{post['id']}", json={"is_published": True}, headers=admin
    )
    assert r.json()["published_at"] == first_published

    actions = (await session.scalars(select(AuditLog.action).where(AuditLog.entity_id == post["id"]))).all()
    assert actions.count("content.post_updated") == 3
    assert "content.post_created" in actions


async def test_slug_clash_is_a_field_error(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    admin, _ = await admin_and_reader(client, make_user)
    await client.post(f"{API}/admin/content/posts", json=post_body(), headers=admin)
    r = await client.post(f"{API}/admin/content/posts", json=post_body(), headers=admin)
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    assert err["details"][0]["loc"] == ["body", "slug"]

    r = await client.post(f"{API}/admin/content/posts", json=post_body(slug="Not A Slug"), headers=admin)
    assert r.status_code == 422


async def test_readers_cannot_manage_content(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    _, me = await admin_and_reader(client, make_user)
    assert (await client.get(f"{API}/admin/content/posts", headers=me)).status_code == 403
    assert (await client.post(f"{API}/admin/content/faqs", json={}, headers=me)).status_code == 403


async def test_content_is_scoped_to_the_tenant(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me = await admin_and_reader(client, make_user)
    other = await other_tenant(session)
    await make_user("outsider@example.com", tenant_id=other.id)
    await make_user("other-admin@example.com", role=Role.TENANT_ADMIN, tenant_id=other.id)
    outsider = auth(await login(client, "outsider@example.com"))
    other_admin = auth(await login(client, "other-admin@example.com"))

    post = (
        await client.post(f"{API}/admin/content/posts", json=post_body(is_published=True), headers=admin)
    ).json()
    faq = (
        await client.post(
            f"{API}/admin/content/faqs",
            json={"question": "Is my data private?", "answer": "Yes.", "category": "Privacy"},
            headers=admin,
        )
    ).json()

    assert (await client.get(f"{API}/content/blog", headers=outsider)).json()["total"] == 0
    assert (await client.get(f"{API}/content/blog/{post['slug']}", headers=outsider)).status_code == 404
    assert (await client.get(f"{API}/content/faqs", headers=outsider)).json() == []
    assert len((await client.get(f"{API}/content/faqs", headers=me)).json()) == 1

    # Another tenant's admin can't see or touch this tenant's rows, even by id.
    assert (
        await client.get(f"{API}/admin/content/posts/{post['id']}", headers=other_admin)
    ).status_code == 404
    r = await client.patch(
        f"{API}/admin/content/faqs/{faq['id']}", json={"answer": "No."}, headers=other_admin
    )
    assert r.status_code == 404
    # A tenant admin asking for another tenant still gets their own.
    r = await client.get(f"{API}/admin/content/faqs", params={"tenant_id": str(other.id)}, headers=admin)
    assert [f["id"] for f in r.json()] == [faq["id"]]


async def test_faq_lifecycle_and_help_page_order(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    admin, me = await admin_and_reader(client, make_user)

    async def add(question: str, **kw: Any) -> str:
        r = await client.post(
            f"{API}/admin/content/faqs",
            json={"question": question, "answer": "An answer."} | kw,
            headers=admin,
        )
        assert r.status_code == 201, r.text
        return str(r.json()["id"])

    await add("Uncategorised question?")
    second = await add("Second wallet question?", category="Wallet", position=2)
    await add("First wallet question?", category="Wallet", position=1)
    hidden = await add("Hidden question here?", category="Wallet", is_active=False)

    help_page = (await client.get(f"{API}/content/faqs", headers=me)).json()
    assert [f["question"] for f in help_page] == [
        "First wallet question?",
        "Second wallet question?",
        "Uncategorised question?",
    ]
    assert "is_active" not in help_page[0]
    assert len((await client.get(f"{API}/admin/content/faqs", headers=admin)).json()) == 4

    r = await client.patch(f"{API}/admin/content/faqs/{second}", json={"category": None}, headers=admin)
    assert r.json()["category"] is None
    r = await client.patch(f"{API}/admin/content/faqs/{second}", json={"question": None}, headers=admin)
    assert r.status_code == 400
    assert (await client.delete(f"{API}/admin/content/faqs/{hidden}", headers=admin)).status_code == 204
    assert len((await client.get(f"{API}/admin/content/faqs", headers=admin)).json()) == 3
