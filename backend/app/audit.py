"""Append-only audit log for privileged actions (NFR-12)."""

import json

from sqlalchemy.orm import Session

from app.models import AuditEvent


def record(
    db: Session, actor_id: int, action: str, target_type: str, target_id: int, **details
) -> None:
    """Add an audit row to the current transaction; it commits together with the action."""
    db.add(
        AuditEvent(
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details_json=json.dumps(details),
        )
    )
