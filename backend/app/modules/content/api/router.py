import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response

from app.core.db import DbSession
from app.modules.content.application import blog, faqs, help_search
from app.modules.content.schemas.content import (
    FaqCreate,
    FaqOut,
    FaqPublic,
    FaqUpdate,
    HelpHit,
    HelpQuestionOut,
    PostAdmin,
    PostAdminPage,
    PostCardPage,
    PostCreate,
    PostDetail,
    PostUpdate,
    ResolveIn,
    TagCount,
)
from app.platform.audit.service import record
from app.platform.deps import Authenticated, CurrentUser, require
from app.platform.rbac import Permission
from app.platform.tenancy.scope import admin_tenant

Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0)]
Search = Annotated[str | None, Query(max_length=100)]

# ---- Readers --------------------------------------------------------------------------------

router = APIRouter(prefix="/content", tags=["content"])


@router.get("/blog", response_model=PostCardPage)
async def browse(
    user: Authenticated,
    session: DbSession,
    q: Search = None,
    tag: Annotated[str | None, Query(max_length=30)] = None,
    limit: Limit = 12,
    offset: Offset = 0,
) -> PostCardPage:
    return await blog.browse(session, user, q, tag, limit, offset)


@router.get("/blog/tags", response_model=list[TagCount])
async def tags(user: Authenticated, session: DbSession) -> list[TagCount]:
    return await blog.tags(session, user)


@router.get("/blog/{slug}", response_model=PostDetail)
async def read(
    slug: Annotated[str, Path(max_length=120)], user: Authenticated, session: DbSession
) -> PostDetail:
    return await blog.read(session, user, slug)


@router.get("/faqs", response_model=list[FaqPublic])
async def help_page(user: Authenticated, session: DbSession) -> list[FaqPublic]:
    return await faqs.help_page(session, user)


@router.get("/help/search", response_model=list[HelpHit])
async def help_search_page(
    q: Annotated[str, Query(min_length=2, max_length=200)], user: Authenticated, session: DbSession
) -> list[HelpHit]:
    """Published posts and shown FAQs matching any of the words, best first."""
    return [h.out() for h in await help_search.search(session, user.tenant_id, q, 10)]


# ---- Admin ----------------------------------------------------------------------------------

admin_router = APIRouter(prefix="/admin/content", tags=["admin"])
ContentAdmin = Annotated[CurrentUser, Depends(require(Permission.CONTENT_MANAGE))]


@admin_router.get("/posts", response_model=PostAdminPage)
async def admin_posts(
    session: DbSession,
    admin: ContentAdmin,
    tenant_id: uuid.UUID | None = None,
    q: Search = None,
    status: blog.Status = "all",
    limit: Limit = 25,
    offset: Offset = 0,
) -> PostAdminPage:
    return await blog.admin_list(session, admin, tenant_id, q, status, limit, offset)


@admin_router.get("/posts/{post_id}", response_model=PostAdmin)
async def admin_post(post_id: uuid.UUID, session: DbSession, admin: ContentAdmin) -> PostAdmin:
    return PostAdmin.model_validate(await blog.admin_get(session, admin, post_id))


@admin_router.post("/posts", response_model=PostAdmin, status_code=201)
async def create_post(
    body: PostCreate, session: DbSession, admin: ContentAdmin, tenant_id: uuid.UUID | None = None
) -> PostAdmin:
    return await blog.create(session, admin, tenant_id, body)


@admin_router.patch("/posts/{post_id}", response_model=PostAdmin)
async def update_post(
    post_id: uuid.UUID, body: PostUpdate, session: DbSession, admin: ContentAdmin
) -> PostAdmin:
    return await blog.update(session, admin, post_id, body)


@admin_router.delete("/posts/{post_id}", status_code=204)
async def delete_post(post_id: uuid.UUID, session: DbSession, admin: ContentAdmin) -> Response:
    await blog.delete(session, admin, post_id)
    return Response(status_code=204)


@admin_router.get("/faqs", response_model=list[FaqOut])
async def admin_faqs(
    session: DbSession, admin: ContentAdmin, tenant_id: uuid.UUID | None = None
) -> list[FaqOut]:
    return await faqs.admin_list(session, admin, tenant_id)


@admin_router.post("/faqs", response_model=FaqOut, status_code=201)
async def create_faq(
    body: FaqCreate, session: DbSession, admin: ContentAdmin, tenant_id: uuid.UUID | None = None
) -> FaqOut:
    return await faqs.create(session, admin, tenant_id, body)


@admin_router.patch("/faqs/{faq_id}", response_model=FaqOut)
async def update_faq(faq_id: uuid.UUID, body: FaqUpdate, session: DbSession, admin: ContentAdmin) -> FaqOut:
    return await faqs.update(session, admin, faq_id, body)


@admin_router.delete("/faqs/{faq_id}", status_code=204)
async def delete_faq(faq_id: uuid.UUID, session: DbSession, admin: ContentAdmin) -> Response:
    await faqs.delete(session, admin, faq_id)
    return Response(status_code=204)


@admin_router.get("/help-questions", response_model=list[HelpQuestionOut])
async def help_questions(
    session: DbSession, admin: ContentAdmin, tenant_id: uuid.UUID | None = None
) -> list[HelpQuestionOut]:
    """Questions the help bot couldn't answer, newest first. Who asked isn't kept."""
    return await help_search.open_questions(session, admin, tenant_id)


@admin_router.post("/help-questions/clear", status_code=204)
async def clear_help_questions(
    body: ResolveIn, session: DbSession, admin: ContentAdmin, tenant_id: uuid.UUID | None = None
) -> Response:
    """Takes questions off the open list without writing an FAQ for them."""
    tid = admin_tenant(admin, tenant_id)
    cleared = await help_search.resolve(session, tid, body.ids)
    record(
        session,
        "content.help_questions_cleared",
        actor_id=admin.id,
        tenant_id=tid,
        entity_type="help_question",
        data={"count": cleared},
    )
    await session.commit()
    return Response(status_code=204)
