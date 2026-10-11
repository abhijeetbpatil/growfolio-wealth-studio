from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.platform.rbac import Role
from tests.helpers import auth, login

ROLES = "/api/v1/admin/roles"
EDITOR = {"name": "Content editor", "description": "Blog and FAQs", "permissions": ["content.manage"]}


async def _tokens(client: AsyncClient, make_user) -> tuple[str, str]:  # type: ignore[no-untyped-def]
    await make_user("root@example.com", Role.SUPER_ADMIN)
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    return await login(client, "root@example.com"), await login(client, "ta@example.com")


async def test_only_the_super_admin_edits_roles(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    root, ta = await _tokens(client, make_user)
    await make_user("plain@example.com")
    plain = await login(client, "plain@example.com")

    r = await client.get(ROLES, headers=auth(ta))
    assert r.status_code == 200
    assert [x["key"] for x in r.json()] == ["super_admin", "tenant_admin", "user"]
    assert not r.json()[0]["editable"]
    catalog = (await client.get(f"{ROLES}/permissions", headers=auth(ta))).json()
    assert {p["key"] for p in catalog if p["platform_only"]} == {
        "tenants.manage",
        "roles.manage",
        "ai.manage",
    }

    assert (await client.get(ROLES, headers=auth(plain))).status_code == 403
    assert (await client.post(ROLES, json=EDITOR, headers=auth(ta))).status_code == 403
    r = await client.post(ROLES, json=EDITOR, headers=auth(root))
    assert r.status_code == 201, r.text
    assert r.json()["key"] == "content_editor"
    assert (await client.post(ROLES, json=EDITOR, headers=auth(root))).status_code == 409


async def test_platform_keys_and_locked_roles(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    root, _ = await _tokens(client, make_user)
    r = await client.post(ROLES, json={**EDITOR, "permissions": ["tenants.manage"]}, headers=auth(root))
    assert r.json()["error"]["code"] == "platform_permission"
    r = await client.put(f"{ROLES}/super_admin", json={"name": "Super admin"}, headers=auth(root))
    assert r.json()["error"]["code"] == "role_locked"
    r = await client.put(f"{ROLES}/user", json={"name": "Customer"}, headers=auth(root))
    assert r.json()["error"]["code"] == "role_builtin"
    assert (await client.delete(f"{ROLES}/user", headers=auth(root))).status_code == 403


async def test_custom_role_permissions_apply_at_once(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    root, ta = await _tokens(client, make_user)
    writer = await make_user("writer@example.com")
    await client.post(ROLES, json=EDITOR, headers=auth(root))

    # A tenant admin holds content.manage, so they may hand out the editor role.
    r = await client.put(
        f"/api/v1/admin/users/{writer.id}/role", json={"role": "content_editor"}, headers=auth(ta)
    )
    assert r.status_code == 200, r.text
    token = await login(client, "writer@example.com")
    assert (await client.get("/api/v1/auth/me", headers=auth(token))).json()["permissions"] == [
        "content.manage"
    ]
    assert (await client.get("/api/v1/admin/content/posts", headers=auth(token))).status_code == 200

    # Taking the key away works on the very next request, without a new token.
    r = await client.put(f"{ROLES}/content_editor", json={**EDITOR, "permissions": []}, headers=auth(root))
    assert r.status_code == 200
    assert (await client.get("/api/v1/admin/content/posts", headers=auth(token))).status_code == 403

    # In use: can't delete until nobody holds it.
    assert (await client.delete(f"{ROLES}/content_editor", headers=auth(root))).status_code == 409
    await client.put(f"/api/v1/admin/users/{writer.id}/role", json={"role": "user"}, headers=auth(ta))
    assert (await client.delete(f"{ROLES}/content_editor", headers=auth(root))).status_code == 204

    actions = set(await session.scalars(select(AuditLog.action).where(AuditLog.entity_type == "role")))
    assert actions == {"role.created", "role.updated", "role.deleted"}
    updated = await session.scalar(select(AuditLog).where(AuditLog.action == "role.updated"))
    assert updated is not None and updated.data["removed"] == ["content.manage"]


async def test_no_escalation_through_role_assignment(
    client: AsyncClient,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    root, ta = await _tokens(client, make_user)
    target = await make_user("target@example.com")
    await client.post(ROLES, json={"name": "Treasurer", "permissions": ["wallet.manage"]}, headers=auth(root))
    # The tenant admin loses wallet.manage, so can no longer give a role that holds it...
    admin_perms = next(
        r for r in (await client.get(ROLES, headers=auth(root))).json() if r["key"] == "tenant_admin"
    )
    keep = [p for p in admin_perms["permissions"] if p != "wallet.manage"]
    await client.put(
        f"{ROLES}/tenant_admin", json={"name": "Tenant admin", "permissions": keep}, headers=auth(root)
    )
    r = await client.put(
        f"/api/v1/admin/users/{target.id}/role", json={"role": "treasurer"}, headers=auth(ta)
    )
    assert r.status_code == 403
    # ...nor change someone who already holds it.
    await client.put(f"/api/v1/admin/users/{target.id}/role", json={"role": "treasurer"}, headers=auth(root))
    r = await client.put(f"/api/v1/admin/users/{target.id}/role", json={"role": "user"}, headers=auth(ta))
    assert r.status_code == 403
    r = await client.put(f"/api/v1/admin/users/{target.id}/role", json={"role": "nope"}, headers=auth(root))
    assert r.json()["error"]["code"] == "unknown_role"
