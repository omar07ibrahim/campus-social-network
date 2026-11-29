"""ORM models — the as-built version of docs/diagrams/er-diagram.md.

Policy rules that the database can enforce are declared here as constraints, so a bug
in one endpoint cannot break them (NFR-5).
"""

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

ROLES = ("student", "moderator", "student_affairs")
MEMBERSHIP_ROLES = ("member", "officer")


def utcnow() -> datetime:
    """Timezone-aware current time, used as the default for all timestamps."""
    return datetime.now(UTC)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class User(Base):
    """A university account. ``role`` holds global powers; officer is per group."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="ck_users_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), default="student")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Group(Base):
    """A club or community. ``verified`` is set only by Student Affairs (FR-9)."""

    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(500), default="")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GroupMembership(Base):
    """Many-to-many link between users and groups; officer is a role on the membership."""

    __tablename__ = "group_memberships"
    __table_args__ = (CheckConstraint(_in("role", MEMBERSHIP_ROLES), name="ck_membership_role"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(10), default="member")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Post(Base):
    """Published rich-text content. Hidden posts are kept for appeals, never deleted."""

    __tablename__ = "posts"
    __table_args__ = (
        # Group posts need a group. Campus posts may name one too: an officer publishing a
        # group announcement to the whole campus (drafts, ADR-04).
        CheckConstraint(
            "visibility = 'campus' OR group_id IS NOT NULL", name="ck_posts_visibility_group"
        ),
        CheckConstraint(_in("status", ("published", "hidden")), name="ck_posts_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id"), index=True)
    visibility: Mapped[str] = mapped_column(String(10), default="campus")
    content_html: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="published")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    author: Mapped[User] = relationship(lazy="joined")
    group: Mapped[Group | None] = relationship(lazy="joined")


class Comment(Base):
    """Plain-text reply under a post."""

    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    author: Mapped[User] = relationship(lazy="joined")


class Draft(Base):
    """Shared group announcement edited by officers. ``version`` is the optimistic lock."""

    __tablename__ = "drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    content_html: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    last_edited_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    published_post_id: Mapped[int | None] = mapped_column(ForeignKey("posts.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    editor: Mapped[User] = relationship(lazy="joined")


class Report(Base):
    """A user's complaint about a post; one per user per post (FR-10)."""

    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("post_id", "reporter_id", name="uq_report_once"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id"), index=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(String(500))
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModerationRecord(Base):
    """A hide decision and its single appeal (FR-5, FR-6, FR-14)."""

    __tablename__ = "moderation_records"
    __table_args__ = (
        CheckConstraint(
            _in("appeal_status", ("none", "pending", "restored", "upheld")),
            name="ck_moderation_appeal_status",
        ),
        # The second-moderator rule from ADR-01, enforced by the database itself.
        CheckConstraint(
            "appeal_decided_by IS NULL OR appeal_decided_by <> decided_by",
            name="ck_moderation_second_moderator",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="RESTRICT"), index=True)
    decided_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(String(500))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    appeal_status: Mapped[str] = mapped_column(String(10), default="none")
    appeal_statement: Mapped[str | None] = mapped_column(String(1000))
    appeal_decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    appeal_note: Mapped[str | None] = mapped_column(String(1000))
    appeal_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ThreadSummary(Base):
    """A checked AI summary; ``points_json`` keeps the cited comment ids (FR-8, FR-15)."""

    __tablename__ = "thread_summaries"

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id"), index=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    points_json: Mapped[str] = mapped_column(Text)
    comment_count: Mapped[int] = mapped_column(Integer)
    model: Mapped[str] = mapped_column(String(200))
    flag_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SummaryFlag(Base):
    """A user's report that a summary is wrong; one per user per summary."""

    __tablename__ = "summary_flags"
    __table_args__ = (UniqueConstraint("summary_id", "user_id", name="uq_flag_once"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    summary_id: Mapped[int] = mapped_column(ForeignKey("thread_summaries.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    """Append-only history of privileged actions (NFR-12). The API never updates or deletes it."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(50))
    target_type: Mapped[str] = mapped_column(String(30))
    target_id: Mapped[int] = mapped_column(Integer)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
