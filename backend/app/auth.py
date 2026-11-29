"""Auth component: turns a bearer token into the current user."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import APIError
from app.models import User
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False, description="Token from POST /auth/login")


def user_from_token(db: Session, token: str | None) -> User | None:
    """Resolve a token to an existing user, or ``None``. Shared by REST and WebSocket."""
    if not token:
        return None
    user_id = decode_access_token(token)
    return db.get(User, user_id) if user_id is not None else None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency for every protected endpoint; raises 401 without a valid token."""
    if credentials is None:
        raise APIError(401, "not_authenticated", "Sign in first")
    user = user_from_token(db, credentials.credentials)
    if user is None:
        raise APIError(401, "invalid_token", "Your session is invalid or has expired")
    return user
