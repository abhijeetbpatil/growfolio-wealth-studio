"""Blog posts: reading (published posts of the reader's tenant) and the admin editor."""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import exists, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.content.domain.text import reading_minutes, slugify
from app.modules.content.infrastructure.models import BlogPost
from app.modules.content.schemas.content import (
    PostAdmin,
    PostAdminPage,
    PostCard,
    PostCardPage,
    PostCreate,
    PostDetail,
    PostRow,
    PostUpdate,
    TagCount,
)
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.tenancy.scope import admin_tenant, check_tenant
from app.shared.errors import AppError, Conflict, NotFound
from app.shared.patching import patch

Status = Literal["all", "published", "draft"]


def _card(p: BlogPost) -> dict[str, Any]:
    return {
        "id": p.id,
        "slug": p.slug,
        "title": p.title,
        "summary": p.summary,
        "cover_image_url": p.cover_image_url,
        "tags": p.tags,
        "author_name": p.author_name,
        "is_featured": p.is_featured,
        "published_at": p.published_at,
        "reading_minutes": reading_minutes(p.body),
    }


# ---- Readers --------------------------------------------------------------------------------


async def browse(
    session: AsyncSession, user: CurrentUser, q: str | None, tag: str | None, limit: int, offset: int
) -> PostCardPage:
    stmt = select(BlogPost).where(BlogPost.tenant_id == user.tenant_id, BlogPost.is_published.is_(True))
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(BlogPost.title).like(like), func.lower(BlogPost.summary).like(like)))
    if tag:
        stmt = stmt.where(BlogPost.tags.contains([tag.lower()]))
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(
        stmt.order_by(BlogPost.is_featured.desc(), BlogPost.published_at.desc()).limit(limit).offset(offset)
    )
    return PostCardPage(items=[PostCard(**_card(p)) for p in rows], total=total)


async def tags(session: AsyncSession, user: CurrentUser) -> list[TagCount]:
    inner = (
        select(func.unnest(BlogPost.tags).label("tag"))
        .where(BlogPost.tenant_id == user.tenant_id, BlogPost.is_published.is_(True))
        .subquery()
    )
    posts = func.count().label("posts")
    rows = await session.execute(
        select(inner.c.tag, posts).group_by(inner.c.tag).order_by(posts.desc(), inner.c.tag).limit(30)
    )
    return [TagCount(tag=t, posts=n) for t, n in rows]


async def read(session: AsyncSession, user: CurrentUser, slug: str) -> PostDetail:
    post = await session.scalar(
        select(BlogPost).where(
            BlogPost.tenant_id == user.tenant_id, BlogPost.slug == slug, BlogPost.is_published.is_(True)
        )
    )
    if post is None:
        raise NotFound("Post not found")
    return PostDetail(**_card(post), body=post.body)


# ---- Admin ----------------------------------------------------------------------------------


def _audit(session: AsyncSession, admin: CurrentUser, action: str, post: BlogPost, **data: Any) -> None:
    record(
        session,
        action,
        actor_id=admin.id,
        tenant_id=post.tenant_id,
        entity_type="blog_post",
        entity_id=post.id,
        data={"slug": post.slug, **data},
    )


async def _slug_free(session: AsyncSession, tenant_id: uuid.UUID, slug: str, own: uuid.UUID | None) -> None:
    taken = await session.scalar(
        select(
            exists().where(
                BlogPost.tenant_id == tenant_id,
                BlogPost.slug == slug,
                BlogPost.id != own if own else true(),
            )
        )
    )
    if taken:
        msg = "Another post already uses this web address"
        # Shaped like a validation error so the form can show it on the field.
        raise Conflict(
            msg, code="validation_error", details=[{"loc": ["body", "slug"], "msg": msg, "type": "taken"}]
        )


def _stamp(post: BlogPost) -> None:
    if post.is_published and post.published_at is None:
        post.published_at = datetime.now(UTC)


async def admin_list(
    session: AsyncSession,
    admin: CurrentUser,
    tenant_id: uuid.UUID | None,
    q: str | None,
    status: Status,
    limit: int,
    offset: int,
) -> PostAdminPage:
    stmt = select(BlogPost).where(BlogPost.tenant_id == admin_tenant(admin, tenant_id))
    if q:
        stmt = stmt.where(func.lower(BlogPost.title).like(f"%{q.lower()}%"))
    if status != "all":
        stmt = stmt.where(BlogPost.is_published.is_(status == "published"))
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(stmt.order_by(BlogPost.updated_at.desc()).limit(limit).offset(offset))
    return PostAdminPage(items=[PostRow.model_validate(p) for p in rows], total=total)


async def admin_get(session: AsyncSession, admin: CurrentUser, post_id: uuid.UUID) -> BlogPost:
    post = await session.get(BlogPost, post_id)
    if post is None:
        raise NotFound("Post not found")
    check_tenant(admin, post.tenant_id, "Post")
    return post


async def create(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None, body: PostCreate
) -> PostAdmin:
    tid = admin_tenant(admin, tenant_id)
    slug = body.slug or slugify(body.title)
    if not slug:
        raise AppError("Add a web address using letters or numbers", code="invalid_slug")
    await _slug_free(session, tid, slug, None)
    post = BlogPost(id=uuid.uuid4(), tenant_id=tid, slug=slug, **body.model_dump(exclude={"slug"}))
    _stamp(post)
    session.add(post)
    _audit(session, admin, "content.post_created", post, published=post.is_published)
    await session.commit()
    await session.refresh(post)
    return PostAdmin.model_validate(post)


async def update(
    session: AsyncSession, admin: CurrentUser, post_id: uuid.UUID, body: PostUpdate
) -> PostAdmin:
    post = await admin_get(session, admin, post_id)
    if body.slug is not None and body.slug != post.slug:
        await _slug_free(session, post.tenant_id, body.slug, post.id)
    fields = patch(post, body, nullable={"cover_image_url"})
    _stamp(post)
    _audit(session, admin, "content.post_updated", post, fields=fields)
    await session.commit()
    await session.refresh(post)
    return PostAdmin.model_validate(post)


async def delete(session: AsyncSession, admin: CurrentUser, post_id: uuid.UUID) -> None:
    post = await admin_get(session, admin, post_id)
    await session.delete(post)
    _audit(session, admin, "content.post_deleted", post, title=post.title)
    await session.commit()
