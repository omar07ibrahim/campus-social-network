"""Drafts service: officers co-edit a group announcement and publish it (FR-7, ADR-04).

Simultaneous edits use optimistic concurrency: a save names the version it started
from and succeeds only if the draft is still at that version (one conditional UPDATE),
otherwise 409 with the latest draft. Nothing is locked and no edit is silently lost.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import policy
from app.auth import get_current_user
from app.db import get_db
from app.errors import APIError, error_responses
from app.models import Draft, Group, Post, User
from app.realtime import publish
from app.routers.posts import post_audience, to_post_out
from app.sanitize import clean_html, plain_text
from app.schemas import ConflictResponse, DraftCreate, DraftOut, DraftPublish, DraftUpdate, PostOut

router = APIRouter(tags=["drafts"])

CONFLICT = {409: {"model": ConflictResponse, "description": "Stale version or already published"}}


def _load_draft(db: Session, user: User, draft_id: int) -> Draft:
    draft = db.get(Draft, draft_id)
    if draft is None or not policy.can_edit_draft(db, user, draft):
        # Non-officers get 404: they should not learn which drafts exist.
        raise APIError(404, "not_found", "Draft not found")
    return draft


def _conflict(db: Session, draft_id: int, code: str, detail: str) -> APIError:
    db.expire_all()
    current = DraftOut.model_validate(db.get(Draft, draft_id)).model_dump(mode="json")
    return APIError(409, code, detail, extra={"current": current})


@router.get(
    "/groups/{group_id}/drafts",
    response_model=list[DraftOut],
    responses=error_responses(401, 403, 404),
)
def list_drafts(
    group_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Unpublished drafts of a group, newest first. **Role:** officers of the group."""
    if db.get(Group, group_id) is None:
        raise APIError(404, "not_found", "Group not found")
    if not policy.is_officer(db, user.id, group_id):
        raise APIError(403, "not_officer", "Only officers can see drafts")
    return db.scalars(
        select(Draft)
        .where(Draft.group_id == group_id, Draft.published_post_id.is_(None))
        .order_by(Draft.updated_at.desc())
    ).all()


@router.post(
    "/groups/{group_id}/drafts",
    response_model=DraftOut,
    status_code=201,
    responses=error_responses(401, 403, 404),
)
def create_draft(
    group_id: int,
    body: DraftCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start a shared draft at version 1. **Role:** officers of the group."""
    if db.get(Group, group_id) is None:
        raise APIError(404, "not_found", "Group not found")
    if not policy.is_officer(db, user.id, group_id):
        raise APIError(403, "not_officer", "Only officers can create drafts")
    draft = Draft(
        group_id=group_id,
        title=body.title,
        content_html=clean_html(body.content_html),
        last_edited_by=user.id,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/drafts/{draft_id}", response_model=DraftOut, responses=error_responses(401, 404))
def get_draft(draft_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The current draft and its version. **Role:** officers of the draft's group."""
    return _load_draft(db, user, draft_id)


@router.put(
    "/drafts/{draft_id}",
    response_model=DraftOut,
    responses={**error_responses(401, 404), **CONFLICT},
)
def save_draft(
    draft_id: int,
    body: DraftUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save an edit based on ``version``. **Role:** officers of the draft's group.

    Succeeds only if nobody saved since you loaded it; otherwise 409 ``version_conflict``
    with ``current`` (the latest draft) so you can merge and save again.
    """
    draft = _load_draft(db, user, draft_id)
    if draft.published_post_id is not None:
        raise _conflict(db, draft_id, "already_published", "This draft was already published")
    result = db.execute(
        update(Draft)
        .where(
            Draft.id == draft_id, Draft.version == body.version, Draft.published_post_id.is_(None)
        )
        .values(
            title=body.title,
            content_html=clean_html(body.content_html),
            version=Draft.version + 1,
            last_edited_by=user.id,
            updated_at=datetime.now(UTC),
        )
    )
    if result.rowcount == 0:
        db.rollback()
        raise _conflict(db, draft_id, "version_conflict", "The draft changed since you loaded it")
    db.commit()
    db.expire_all()
    saved = DraftOut.model_validate(db.get(Draft, draft_id))
    publish(f"draft:{draft_id}", {"type": "draft.updated", "draft": saved.model_dump(mode="json")})
    return saved


@router.post(
    "/drafts/{draft_id}/publish",
    response_model=PostOut,
    status_code=201,
    responses={**error_responses(401, 404), **CONFLICT, 422: {"description": "Draft is empty"}},
)
def publish_draft(
    draft_id: int,
    body: DraftPublish,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Publish the draft as a post of its group. **Role:** officers of the draft's group.

    Uses the same version check, so two officers pressing Publish together create one
    post; the second gets 409.
    """
    draft = _load_draft(db, user, draft_id)
    if not 1 <= len(plain_text(draft.content_html)) <= 1000:
        raise APIError(422, "invalid_length", "Draft text must be 1-1000 characters to publish")
    post = Post(
        author_id=user.id,
        group_id=draft.group_id,
        visibility=body.visibility,
        content_html=draft.content_html,
    )
    db.add(post)
    db.flush()
    result = db.execute(
        update(Draft)
        .where(
            Draft.id == draft_id, Draft.version == body.version, Draft.published_post_id.is_(None)
        )
        .values(published_post_id=post.id, version=Draft.version + 1)
    )
    if result.rowcount == 0:
        db.rollback()  # also discards the post inserted above
        latest = db.get(Draft, draft_id)
        code = "already_published" if latest.published_post_id else "version_conflict"
        raise _conflict(db, draft_id, code, "The draft changed or was already published")
    db.commit()
    db.refresh(post)
    out = to_post_out(db, post)
    publish(
        f"draft:{draft_id}", {"type": "draft.published", "draft_id": draft_id, "post_id": post.id}
    )
    publish(
        "feed",
        {"type": "post.created", "post": out.model_dump(mode="json")},
        post_audience(post.id),
    )
    return out
