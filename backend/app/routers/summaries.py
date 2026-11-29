"""AI summary endpoints (FR-8, FR-15). The browser calls these; only the backend calls the model."""

import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.errors import APIError, error_responses
from app.models import SummaryFlag, ThreadSummary, User
from app.policy import get_visible_post
from app.schemas import ReasonBody, SummaryOut
from app.services.llm import LLMClient, get_llm_client
from app.services.summary import summarize_thread

router = APIRouter(tags=["ai"])


def to_summary_out(summary: ThreadSummary) -> SummaryOut:
    """Serialize a stored summary."""
    return SummaryOut(
        id=summary.id,
        post_id=summary.post_id,
        points=json.loads(summary.points_json),
        comment_count=summary.comment_count,
        model=summary.model,
        flag_count=summary.flag_count,
        created_at=summary.created_at,
    )


@router.post(
    "/posts/{post_id}/summary",
    response_model=SummaryOut,
    status_code=201,
    responses={
        **error_responses(401, 404, 502, 503),
        422: {"description": "Thread has fewer than SUMMARY_MIN_COMMENTS comments"},
    },
)
def create_summary(
    post_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm: LLMClient | None = Depends(get_llm_client),
):
    """Summarise the comments of a post. **Role:** anyone allowed to see the post.

    Only that post's comments (id, display name, text) are sent to the model. The answer
    is checked before it is stored: points citing unknown comments are dropped.
    Errors: 503 `ai_not_configured` / `summary_timeout` / `summary_unavailable`,
    502 `summary_unusable`, 422 `too_few_comments`.
    """
    return to_summary_out(summarize_thread(db, user, post_id, llm))


@router.get(
    "/posts/{post_id}/summary", response_model=SummaryOut, responses=error_responses(401, 404)
)
def latest_summary(
    post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """The most recent stored summary of a post. **Role:** anyone allowed to see the post."""
    get_visible_post(db, user, post_id)
    summary = db.scalar(
        select(ThreadSummary)
        .where(ThreadSummary.post_id == post_id)
        .order_by(ThreadSummary.created_at.desc(), ThreadSummary.id.desc())
    )
    if summary is None:
        raise APIError(404, "not_found", "No summary yet")
    return to_summary_out(summary)


@router.post(
    "/summaries/{summary_id}/flag",
    response_model=SummaryOut,
    status_code=201,
    responses=error_responses(401, 404, 409),
)
def flag_summary(
    summary_id: int,
    body: ReasonBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Report a wrong summary, once per user. **Role:** anyone allowed to see the post."""
    summary = db.get(ThreadSummary, summary_id)
    if summary is None:
        raise APIError(404, "not_found", "Summary not found")
    get_visible_post(db, user, summary.post_id)
    db.add(SummaryFlag(summary_id=summary_id, user_id=user.id, reason=body.reason))
    summary.flag_count += 1
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise APIError(409, "already_flagged", "You have already flagged this summary") from exc
    return to_summary_out(summary)
