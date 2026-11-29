"""Moderation service: reports, hiding, appeals and their audit trail (FR-5, FR-6, FR-10, FR-14).

Each decision changes the post, writes a moderation record and an audit event in one
transaction, so a decision is never half-written (NFR-5, NFR-12).
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit, policy
from app.auth import get_current_user
from app.db import get_db
from app.errors import APIError, error_responses
from app.models import ModerationRecord, Post, Report, User
from app.realtime import publish
from app.schemas import (
    AppealCreate,
    AppealDecision,
    ModerationRecordOut,
    ReasonBody,
    ReportOut,
)

router = APIRouter(tags=["moderation"])


def _require_moderator(user: User) -> None:
    if not policy.is_moderator(user):
        raise APIError(403, "not_moderator", "Only moderators can do this")


def _get_record(db: Session, record_id: int) -> ModerationRecord:
    record = db.get(ModerationRecord, record_id)
    if record is None:
        raise APIError(404, "not_found", "Moderation record not found")
    return record


@router.post(
    "/posts/{post_id}/reports",
    response_model=ReportOut,
    status_code=201,
    responses=error_responses(401, 404, 409),
)
def report_post(
    post_id: int,
    body: ReasonBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Report a post to moderators, once per post. **Role:** anyone who can see the post."""
    policy.get_visible_post(db, user, post_id)
    report = Report(post_id=post_id, reporter_id=user.id, reason=body.reason)
    db.add(report)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise APIError(409, "already_reported", "You have already reported this post") from exc
    db.refresh(report)
    out = ReportOut.model_validate(report)
    publish("moderation", {"type": "report.created", "report": out.model_dump(mode="json")})
    return out


@router.get(
    "/moderation/reports", response_model=list[ReportOut], responses=error_responses(401, 403)
)
def open_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Unresolved reports, oldest first. **Role:** moderator."""
    _require_moderator(user)
    return db.scalars(
        select(Report).where(Report.resolved.is_(False)).order_by(Report.created_at)
    ).all()


@router.post(
    "/posts/{post_id}/hide",
    response_model=ModerationRecordOut,
    responses=error_responses(401, 403, 404, 409),
)
def hide_post(
    post_id: int,
    body: ReasonBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Hide a post with a reason. Content is kept for appeal. **Role:** moderator (any
    post) or officer of the post's group."""
    post = policy.get_visible_post(db, user, post_id)
    if not policy.can_hide_post(db, user, post):
        raise APIError(403, "not_allowed", "Only moderators or this group's officers can hide it")
    if post.status == "hidden":
        raise APIError(409, "already_hidden", "This post is already hidden")
    post.status = "hidden"
    record = ModerationRecord(post_id=post.id, decided_by=user.id, reason=body.reason)
    db.add(record)
    for report in db.scalars(select(Report).where(Report.post_id == post.id)):
        report.resolved = True
    db.flush()
    audit.record(db, user.id, "hide_post", "post", post.id, record_id=record.id, reason=body.reason)
    db.commit()
    # Tell clients that showed this post to drop it. Audience = who could see it before.
    group_id, visibility = post.group_id, post.visibility
    publish(
        "feed",
        {"type": "post.hidden", "post_id": post.id},
        lambda db_, u: visibility == "campus" or policy.is_member(db_, u.id, group_id),
    )
    return record


@router.get(
    "/moderation/records",
    response_model=list[ModerationRecordOut],
    responses=error_responses(401, 403),
)
def list_records(
    appeal_status: str | None = Query(None, examples=["pending"]),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Moderation decisions, optionally filtered by appeal status. **Role:** moderator."""
    _require_moderator(user)
    query = select(ModerationRecord).order_by(ModerationRecord.decided_at.desc())
    if appeal_status:
        query = query.where(ModerationRecord.appeal_status == appeal_status)
    return db.scalars(query).all()


@router.get(
    "/moderation/mine", response_model=list[ModerationRecordOut], responses=error_responses(401)
)
def my_records(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decisions about your own posts, so you can appeal. **Role:** any signed-in user."""
    return db.scalars(
        select(ModerationRecord)
        .join(Post, Post.id == ModerationRecord.post_id)
        .where(Post.author_id == user.id)
        .order_by(ModerationRecord.decided_at.desc())
    ).all()


@router.post(
    "/moderation/{record_id}/appeal",
    response_model=ModerationRecordOut,
    responses=error_responses(401, 403, 404, 409),
)
def appeal(
    record_id: int,
    body: AppealCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Appeal a decision once. **Role:** author of the hidden post."""
    record = _get_record(db, record_id)
    if db.get(Post, record.post_id).author_id != user.id:
        raise APIError(403, "not_author", "Only the author can appeal")
    if record.appeal_status != "none":
        raise APIError(409, "appeal_exists", "Only one appeal is allowed per decision")
    record.appeal_status = "pending"
    record.appeal_statement = body.statement
    audit.record(db, user.id, "appeal", "moderation_record", record.id)
    db.commit()
    return record


@router.post(
    "/moderation/{record_id}/appeal/decision",
    response_model=ModerationRecordOut,
    responses=error_responses(401, 403, 404, 409),
)
def decide_appeal(
    record_id: int,
    body: AppealDecision,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Restore or uphold. **Role:** a moderator other than the one who hid the post."""
    record = _get_record(db, record_id)
    _require_moderator(user)
    if not policy.can_decide_appeal(user, record):
        raise APIError(403, "same_moderator", "A different moderator must decide this appeal")
    if record.appeal_status != "pending":
        raise APIError(409, "no_pending_appeal", "There is no pending appeal")
    record.appeal_status = body.outcome
    record.appeal_note = body.note
    record.appeal_decided_by = user.id
    record.appeal_decided_at = datetime.now(UTC)
    if body.outcome == "restored":
        db.get(Post, record.post_id).status = "published"
    audit.record(
        db, user.id, "appeal_decision", "moderation_record", record.id, outcome=body.outcome
    )
    db.commit()
    return record
