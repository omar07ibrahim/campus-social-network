"""Posts & Comments router: publishing, the feed and discussion (FR-1..FR-4).

Every read goes through the Access Policy; the browser never filters content itself.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import policy
from app.auth import get_current_user
from app.db import get_db
from app.errors import APIError, error_responses
from app.models import Comment, Group, Post, User
from app.realtime import Audience, publish
from app.sanitize import clean_html, plain_text
from app.schemas import CommentCreate, CommentOut, PostCreate, PostOut

router = APIRouter(tags=["posts"])

MAX_POST_TEXT = 1000


def to_post_out(db: Session, post: Post) -> PostOut:
    """Serialize a post with its comment count."""
    count = db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post.id))
    out = PostOut.model_validate(post)
    out.comment_count = count or 0
    return out


def post_audience(post_id: int) -> Audience:
    """Per-recipient rule for live post events: only users who may see the post now."""

    def _check(db: Session, user: User) -> bool:
        post = db.get(Post, post_id)
        return (
            post is not None and post.status == "published" and policy.can_view_post(db, user, post)
        )

    return _check


@router.get("/posts", response_model=list[PostOut], responses=error_responses(401, 403, 404))
def list_posts(
    group_id: int | None = Query(None, description="Only posts of this group (members only)"),
    before_id: int | None = Query(None, description="Paging: posts older than this id"),
    limit: int = Query(20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The feed: posts you may see, newest first. **Role:** any signed-in user.

    Group-only posts appear only for members; hidden posts never appear here.
    """
    query = policy.visible_posts_query(user)
    if group_id is not None:
        if db.get(Group, group_id) is None:
            raise APIError(404, "not_found", "Group not found")
        if not policy.is_member(db, user.id, group_id):
            raise APIError(403, "not_group_member", "Join the group to see its posts")
        query = query.where(Post.group_id == group_id)
    if before_id is not None:
        query = query.where(Post.id < before_id)
    posts = db.scalars(query.order_by(Post.created_at.desc(), Post.id.desc()).limit(limit)).all()
    return [to_post_out(db, p) for p in posts]


@router.post(
    "/posts", response_model=PostOut, status_code=201, responses=error_responses(401, 403, 404)
)
def create_post(
    body: PostCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Publish a rich-text post to the campus or to one of your groups. **Role:** any
    signed-in user; group posts require membership.

    The HTML is cleaned with an allow-list before it is stored. Visible text must be
    1-1000 characters after cleaning, otherwise 422.
    """
    if body.visibility == "group":
        if db.get(Group, body.group_id) is None:
            raise APIError(404, "not_found", "Group not found")
        if not policy.is_member(db, user.id, body.group_id):
            raise APIError(403, "not_group_member", "You can only post to groups you belong to")
    content = clean_html(body.content_html)
    text_length = len(plain_text(content))
    if not 1 <= text_length <= MAX_POST_TEXT:
        raise APIError(
            422, "invalid_length", f"Post text must be 1-{MAX_POST_TEXT} characters after cleaning"
        )
    post = Post(
        author_id=user.id,
        visibility=body.visibility,
        group_id=body.group_id,
        content_html=content,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    out = to_post_out(db, post)
    publish(
        "feed",
        {"type": "post.created", "post": out.model_dump(mode="json")},
        post_audience(post.id),
    )
    return out


@router.get("/posts/{post_id}", response_model=PostOut, responses=error_responses(401, 404))
def get_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """One post. **Role:** anyone allowed to see it; otherwise 404 (not 403)."""
    return to_post_out(db, policy.get_visible_post(db, user, post_id))


@router.get(
    "/posts/{post_id}/comments",
    response_model=list[CommentOut],
    responses=error_responses(401, 404),
)
def list_comments(
    post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Comments under a post, oldest first. **Role:** anyone allowed to see the post."""
    policy.get_visible_post(db, user, post_id)
    return db.scalars(
        select(Comment).where(Comment.post_id == post_id).order_by(Comment.created_at, Comment.id)
    ).all()


@router.post(
    "/posts/{post_id}/comments",
    response_model=CommentOut,
    status_code=201,
    responses=error_responses(401, 404, 409),
)
def create_comment(
    post_id: int,
    body: CommentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a plain-text comment (1-1000 chars). **Role:** anyone allowed to see the post."""
    post = policy.get_visible_post(db, user, post_id)
    if post.status != "published":
        raise APIError(409, "post_hidden", "Hidden posts cannot receive comments")
    comment = Comment(post_id=post_id, author_id=user.id, content=body.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    out = CommentOut.model_validate(comment)
    # The post:<id> channel itself is access-checked per recipient by the hub.
    publish(f"post:{post_id}", {"type": "comment.created", "comment": out.model_dump(mode="json")})
    return out
