import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

from app.shared.types import HttpsUrl

Slug = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000)]
Author = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
# Lowercased before the pattern check, so "SIP" is accepted and stored as "sip".
Tag = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
    StringConstraints(pattern=r"^[a-z0-9][a-z0-9 -]{0,29}$"),
]
Tags = Annotated[list[Tag], Field(max_length=8)]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
Answer = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Position = Annotated[int, Field(ge=0, le=9999)]


# ---- Blog posts -----------------------------------------------------------------------------


class PostCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    slug: Slug | None = None
    """Left out: made from the title."""
    summary: Summary
    body: Body
    cover_image_url: HttpsUrl | None = None
    tags: Tags = []
    author_name: Author
    is_featured: bool = False
    is_published: bool = False


class PostUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    slug: Slug | None = None
    summary: Summary | None = None
    body: Body | None = None
    cover_image_url: HttpsUrl | None = None
    tags: Tags | None = None
    author_name: Author | None = None
    is_featured: bool | None = None
    is_published: bool | None = None


class PostRow(BaseModel):
    """An admin list row: everything but the body."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    summary: str
    cover_image_url: str | None
    tags: list[str]
    author_name: str
    is_featured: bool
    is_published: bool
    published_at: datetime | None
    updated_at: datetime


class PostAdmin(PostRow):
    body: str


class PostAdminPage(BaseModel):
    items: list[PostRow]
    total: int


class PostCard(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    summary: str
    cover_image_url: str | None
    tags: list[str]
    author_name: str
    is_featured: bool
    published_at: datetime
    reading_minutes: int


class PostDetail(PostCard):
    body: str


class PostCardPage(BaseModel):
    items: list[PostCard]
    total: int


class TagCount(BaseModel):
    tag: str
    posts: int


# ---- FAQs -----------------------------------------------------------------------------------


class FaqCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question
    answer: Answer
    category: Category | None = None
    position: Position = 0
    is_active: bool = True
    resolves: list[uuid.UUID] = Field(default_factory=list, max_length=200)
    """Unanswered help questions this FAQ answers; they leave the open list once it's saved."""


class FaqUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question | None = None
    answer: Answer | None = None
    category: Category | None = None
    position: Position | None = None
    is_active: bool | None = None


class FaqOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question: str
    answer: str
    category: str | None
    position: int
    is_active: bool


class FaqPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question: str
    answer: str
    category: str | None


# ---- Help search ----------------------------------------------------------------------------


class HelpHit(BaseModel):
    kind: Literal["faq", "post"]
    id: uuid.UUID
    title: str
    """The FAQ's question or the post's title."""
    snippet: str
    slug: str | None
    """Posts only: where to read it."""


class HelpQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question: str
    created_at: datetime


class ResolveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
