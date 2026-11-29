"""Request and response bodies. Field examples appear in docs/openapi.json."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

Trimmed = Annotated[str, StringConstraints(strip_whitespace=True)]


class ORMModel(BaseModel):
    """Base for responses built from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


# --- identity ---------------------------------------------------------------


class RegisterRequest(BaseModel):
    """New account. The email must be on the university domain (FR-11)."""

    email: EmailStr = Field(examples=["layla@mbzuai.ac.ae"])
    display_name: Annotated[Trimmed, StringConstraints(min_length=1, max_length=100)] = Field(
        examples=["Layla"]
    )
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)] = Field(
        examples=["campus-demo-1"]
    )


class LoginRequest(BaseModel):
    """Email and password sign-in."""

    email: EmailStr = Field(examples=["omar@mbzuai.ac.ae"])
    password: str = Field(examples=["campus123"])


class UserPublic(ORMModel):
    """What other users may see about a user."""

    id: int
    display_name: str = Field(examples=["Omar"])
    role: Literal["student", "moderator", "student_affairs"]


class MembershipOut(BaseModel):
    """One of the signed-in user's groups and their role in it."""

    group_id: int
    group_name: str
    role: Literal["member", "officer"]


class Me(UserPublic):
    """The signed-in user, with email and memberships."""

    email: str
    memberships: list[MembershipOut] = []


class TokenResponse(BaseModel):
    """Bearer token for the ``Authorization`` header and the WebSocket ``token`` parameter."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: Me


class Health(BaseModel):
    """Liveness and whether an AI model is configured."""

    status: Literal["ok"] = "ok"
    ai_configured: bool


# --- communities ------------------------------------------------------------


class GroupCreate(BaseModel):
    """New group; the creator becomes its first officer."""

    name: Annotated[Trimmed, StringConstraints(min_length=2, max_length=100)] = Field(
        examples=["Photography Club"]
    )
    description: Annotated[Trimmed, StringConstraints(max_length=500)] = ""


class GroupOut(ORMModel):
    """A group as listed to any signed-in user."""

    id: int
    name: str
    description: str
    verified: bool
    member_count: int = 0
    my_role: Literal["member", "officer"] | None = None


class MemberOut(BaseModel):
    """A member of a group (visible to members of that group)."""

    user: UserPublic
    role: Literal["member", "officer"]


class RoleUpdate(BaseModel):
    """Officer appointment or removal."""

    role: Literal["member", "officer"]


# --- publishing -------------------------------------------------------------


class PostCreate(BaseModel):
    """New post. ``content_html`` is cleaned on the server; visible text 1-1000 chars."""

    content_html: str = Field(
        max_length=20000,
        examples=["<h2>Build night</h2><p>Thursday <strong>6pm</strong>, lab 1B</p>"],
    )
    visibility: Literal["campus", "group"] = "campus"
    group_id: int | None = Field(default=None, description="Required when visibility is group")

    @model_validator(mode="after")
    def _group_matches_visibility(self):
        """Group posts need a group; campus posts must not have one (mirrors the DB rule)."""
        if (self.visibility == "group") != (self.group_id is not None):
            raise ValueError(
                "group_id is required for group posts and not allowed for campus posts"
            )
        return self


class GroupRef(ORMModel):
    """Short group reference embedded in posts."""

    id: int
    name: str
    verified: bool


class PostOut(ORMModel):
    """A post as returned to someone allowed to see it."""

    id: int
    author: UserPublic
    group: GroupRef | None
    visibility: Literal["campus", "group"]
    content_html: str
    status: Literal["published", "hidden"]
    created_at: datetime
    comment_count: int = 0


class CommentCreate(BaseModel):
    """Plain-text comment."""

    content: Annotated[Trimmed, StringConstraints(min_length=1, max_length=1000)] = Field(
        examples=["Thursday works for me"]
    )


class CommentOut(ORMModel):
    """A comment under a post."""

    id: int
    post_id: int
    author: UserPublic
    content: str
    created_at: datetime


# --- moderation -------------------------------------------------------------


class ReasonBody(BaseModel):
    """A short reason (report, hide decision, summary flag)."""

    reason: Annotated[Trimmed, StringConstraints(min_length=3, max_length=500)] = Field(
        examples=["Spam link"]
    )


class ReportOut(ORMModel):
    """An open report, shown in the moderation queue."""

    id: int
    post_id: int
    reason: str
    created_at: datetime


class AppealCreate(BaseModel):
    """The author's single appeal."""

    statement: Annotated[Trimmed, StringConstraints(min_length=3, max_length=1000)] = Field(
        examples=["This was an official club announcement, not spam."]
    )


class AppealDecision(BaseModel):
    """A second moderator's decision on an appeal."""

    outcome: Literal["restored", "upheld"]
    note: Annotated[Trimmed, StringConstraints(max_length=1000)] = ""


class ModerationRecordOut(ORMModel):
    """A hide decision and the state of its appeal."""

    id: int
    post_id: int
    decided_by: int
    reason: str
    decided_at: datetime
    appeal_status: Literal["none", "pending", "restored", "upheld"]
    appeal_statement: str | None
    appeal_decided_by: int | None
    appeal_note: str | None


# --- collaboration (drafts) ---------------------------------------------------


class DraftCreate(BaseModel):
    """New shared draft in a group."""

    title: Annotated[Trimmed, StringConstraints(min_length=1, max_length=200)] = Field(
        examples=["Build night announcement"]
    )
    content_html: str = Field(default="", max_length=20000)


class DraftUpdate(BaseModel):
    """Save based on the version you loaded. A stale version is refused with 409."""

    title: Annotated[Trimmed, StringConstraints(min_length=1, max_length=200)]
    content_html: str = Field(max_length=20000)
    version: int = Field(ge=1, examples=[3], description="The version this edit is based on")


class DraftPublish(BaseModel):
    """Publish the draft as a post of its group."""

    version: int = Field(ge=1, examples=[4])
    visibility: Literal["campus", "group"] = "group"


class DraftOut(ORMModel):
    """A shared draft with its optimistic-lock version."""

    id: int
    group_id: int
    title: str
    content_html: str
    version: int
    editor: UserPublic
    published_post_id: int | None
    updated_at: datetime


class ConflictResponse(BaseModel):
    """409 body for a stale save: the current draft, so the client can merge."""

    detail: str = Field(examples=["The draft changed since you loaded it"])
    code: Literal["version_conflict", "already_published"]
    current: DraftOut


# --- AI summaries -------------------------------------------------------------


class SummaryPointOut(BaseModel):
    """One summary sentence with the comments it is based on."""

    text: str = Field(examples=["Most people prefer Thursday at 6pm."])
    source_comment_ids: list[int] = Field(examples=[[3, 4, 19]])


class SummaryOut(BaseModel):
    """A checked, stored AI summary."""

    id: int
    post_id: int
    points: list[SummaryPointOut]
    comment_count: int = Field(description="Comments in the thread when it was generated")
    model: str = Field(examples=["qwen2.5-7b-instruct"])
    flag_count: int
    created_at: datetime
    label: str = "AI-generated summary - check the linked comments"
