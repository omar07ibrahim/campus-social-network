"""Access Policy component — the single place that decides who may see or do what (ADR-01).

REST routers, the WebSocket hub and the AI summary service all call these functions, so
a request changed by hand (curl, browser dev tools) meets the same rules as the UI.
"""

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from app.errors import APIError
from app.models import Draft, GroupMembership, ModerationRecord, Post, User


def membership_role(db: Session, user_id: int, group_id: int) -> str | None:
    """``"member"``, ``"officer"`` or ``None`` if the user is not in the group."""
    return db.scalar(
        select(GroupMembership.role).where(
            GroupMembership.user_id == user_id, GroupMembership.group_id == group_id
        )
    )


def is_member(db: Session, user_id: int, group_id: int) -> bool:
    """True for members and officers of the group."""
    return membership_role(db, user_id, group_id) is not None


def is_officer(db: Session, user_id: int, group_id: int) -> bool:
    """True only for officers of the group."""
    return membership_role(db, user_id, group_id) == "officer"


def is_moderator(user: User) -> bool:
    """Campus moderators can hide any post and decide appeals."""
    return user.role == "moderator"


def can_view_post(db: Session, user: User, post: Post) -> bool:
    """Published campus posts: everyone. Group posts: members. Hidden posts: the author
    (needed to appeal). Moderators can open any post, because they must act on reports
    about group-only posts; group posts still do not appear in a moderator's feed."""
    if is_moderator(user) or post.author_id == user.id:
        return True
    if post.status != "published":
        return False
    if post.visibility == "campus":
        return True
    return is_member(db, user.id, post.group_id)


def visible_posts_query(user: User) -> Select:
    """Feed query that only ever selects posts the user may see, filtered in SQL."""
    my_groups = select(GroupMembership.group_id).where(GroupMembership.user_id == user.id)
    return select(Post).where(
        Post.status == "published",
        or_(Post.visibility == "campus", Post.group_id.in_(my_groups)),
    )


def get_visible_post(db: Session, user: User, post_id: int) -> Post:
    """Load a post or raise 404. Invisible posts also give 404, so their existence
    is not revealed."""
    post = db.get(Post, post_id)
    if post is None or not can_view_post(db, user, post):
        raise APIError(404, "not_found", "Post not found")
    return post


def can_hide_post(db: Session, user: User, post: Post) -> bool:
    """Moderators anywhere; officers only inside their own group (FR-5, FR-6)."""
    if is_moderator(user):
        return True
    return post.group_id is not None and is_officer(db, user.id, post.group_id)


def can_decide_appeal(user: User, record: ModerationRecord) -> bool:
    """A moderator other than the one who made the original decision (ADR-01)."""
    return is_moderator(user) and record.decided_by != user.id


def can_edit_draft(db: Session, user: User, draft: Draft) -> bool:
    """Only officers of the draft's group can read, edit or publish it (FR-7)."""
    return is_officer(db, user.id, draft.group_id)
