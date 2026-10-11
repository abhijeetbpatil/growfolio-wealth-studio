"""Help search: Postgres full-text search over the tenant's published posts and shown FAQs. It's the Help
page's search box, and what the help bot (C8) answers from. Plus the questions the bot couldn't answer,
which admins turn into FAQs."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import (
    ColumnElement,
    SQLColumnExpression,
    Text,
    cast,
    func,
    literal,
    literal_column,
    select,
    union_all,
    update,
)
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.content.infrastructure.models import BlogPost, Faq, HelpQuestion
from app.modules.content.schemas.content import HelpHit, HelpQuestionOut
from app.platform.deps import CurrentUser
from app.platform.tenancy.scope import admin_tenant

LANG = literal_column("'english'::regconfig", Text)
SNIPPET = 220
MODEL_TEXT = 3000
"""How much of a post the help bot reads; FAQs are read whole."""
OPEN_QUESTIONS = 200


@dataclass(frozen=True)
class Hit:
    kind: Literal["faq", "post"]
    id: uuid.UUID
    title: str
    text: str
    slug: str | None
    rank: float

    def out(self) -> HelpHit:
        snippet = " ".join(self.text.split())
        if len(snippet) > SNIPPET:
            snippet = snippet[: SNIPPET - 1].rsplit(" ", 1)[0] + "…"
        return HelpHit(kind=self.kind, id=self.id, title=self.title, snippet=snippet, slug=self.slug)


def _any_word(q: str) -> ColumnElement[str]:
    """Matches any of the question's words, not all of them: people ask in sentences, and an FAQ rarely
    repeats every word. Ranking puts the ones that match most on top."""
    words = cast(func.plainto_tsquery(LANG, q), Text)
    return cast(func.replace(words, "&", "|"), TSQUERY)


def _doc(title: SQLColumnExpression[str], body: SQLColumnExpression[str]) -> ColumnElement[str]:
    return func.setweight(func.to_tsvector(LANG, title), literal_column("'A'")).op("||")(
        func.setweight(func.to_tsvector(LANG, body), literal_column("'B'"))
    )


async def search(session: AsyncSession, tenant_id: uuid.UUID, q: str, limit: int) -> list[Hit]:
    # ponytail: no stored tsvector or GIN index; a tenant's help content is hundreds of rows, not
    # thousands. Add a generated column and index if search gets slow.
    query = _any_word(q)
    faq_doc = _doc(Faq.question, Faq.answer)
    post_doc = _doc(BlogPost.title, BlogPost.summary + " " + BlogPost.body)
    faqs = select(
        literal("faq").label("kind"),
        Faq.id,
        Faq.question.label("title"),
        Faq.answer.label("text"),
        literal(None, Text).label("slug"),
        func.ts_rank_cd(faq_doc, query).label("rank"),
    ).where(Faq.tenant_id == tenant_id, Faq.is_active.is_(True), faq_doc.op("@@")(query))
    posts = select(
        literal("post").label("kind"),
        BlogPost.id,
        BlogPost.title,
        (BlogPost.summary + "\n\n" + func.left(BlogPost.body, MODEL_TEXT)).label("text"),
        BlogPost.slug,
        func.ts_rank_cd(post_doc, query).label("rank"),
    ).where(BlogPost.tenant_id == tenant_id, BlogPost.is_published.is_(True), post_doc.op("@@")(query))
    both = union_all(faqs, posts).subquery()
    rows = await session.execute(select(both).order_by(both.c.rank.desc(), both.c.title).limit(limit))
    return [Hit(r.kind, r.id, r.title, r.text, r.slug, float(r.rank)) for r in rows]


async def record_unanswered(session: AsyncSession, tenant_id: uuid.UUID, question: str) -> None:
    """Keeps a question for the admins' FAQ suggestions. The caller scrubs it; who asked isn't kept."""
    session.add(HelpQuestion(tenant_id=tenant_id, question=question[:500]))


async def open_questions(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None
) -> list[HelpQuestionOut]:
    rows = await session.scalars(
        select(HelpQuestion)
        .where(HelpQuestion.tenant_id == admin_tenant(admin, tenant_id), HelpQuestion.resolved_at.is_(None))
        .order_by(HelpQuestion.created_at.desc())
        .limit(OPEN_QUESTIONS)
    )
    return [HelpQuestionOut.model_validate(r) for r in rows]


async def resolve(session: AsyncSession, tenant_id: uuid.UUID, ids: list[uuid.UUID]) -> int:
    """Marks questions answered. Only the given tenant's: ids from elsewhere are ignored."""
    if not ids:
        return 0
    result = await session.execute(
        update(HelpQuestion)
        .where(
            HelpQuestion.tenant_id == tenant_id,
            HelpQuestion.id.in_(ids),
            HelpQuestion.resolved_at.is_(None),
        )
        .values(resolved_at=datetime.now(UTC))
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]
