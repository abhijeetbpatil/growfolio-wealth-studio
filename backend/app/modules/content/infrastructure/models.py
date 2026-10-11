"""Content tables. Every row belongs to a tenant; readers only ever see their own tenant's content."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Timestamps, UUIDPk


class BlogPost(UUIDPk, Timestamps, Base):
    """A blog post. `body` is Markdown; it is rendered as text-only Markdown, never as raw HTML."""

    __tablename__ = "blog_posts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "slug", name="uq_blog_posts_tenant_slug"),
        Index("ix_blog_posts_tenant_published", "tenant_id", "is_published", "published_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    slug: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500))
    body: Mapped[str] = mapped_column(Text)
    cover_image_url: Mapped[str | None] = mapped_column(String(500))
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(30)), default=list, server_default="{}")
    author_name: Mapped[str] = mapped_column(String(100))
    is_featured: Mapped[bool] = mapped_column(default=False)
    is_published: Mapped[bool] = mapped_column(default=False)
    # Set the first time the post is published and kept after that, so republishing keeps its date.
    published_at: Mapped[datetime | None]


class Faq(UUIDPk, Timestamps, Base):
    __tablename__ = "faqs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(String(300))
    answer: Mapped[str] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(60))
    position: Mapped[int] = mapped_column(SmallInteger, default=0)
    is_active: Mapped[bool] = mapped_column(default=True)


class HelpQuestion(UUIDPk, Base):
    """A question the help bot couldn't answer from the help content. Kept per tenant with no link to who
    asked, and scrubbed of identifiers, so admins can turn the common ones into FAQs."""

    __tablename__ = "help_questions"
    __table_args__ = (Index("ix_help_questions_tenant_open", "tenant_id", "resolved_at", "created_at"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Set when an FAQ that answers it is saved, or the admin clears it.
    resolved_at: Mapped[datetime | None]
