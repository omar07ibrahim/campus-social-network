"""Registration, sign-in and the current user (FR-11)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.errors import APIError, error_responses
from app.models import Group, GroupMembership, User
from app.schemas import LoginRequest, Me, MembershipOut, RegisterRequest, TokenResponse
from app.security import create_access_token, hash_password, verify_password
from app.settings import get_settings

router = APIRouter(tags=["auth"])


def build_me(db: Session, user: User) -> Me:
    """The signed-in user's profile with their group memberships."""
    rows = db.execute(
        select(GroupMembership.group_id, Group.name, GroupMembership.role)
        .join(Group, Group.id == GroupMembership.group_id)
        .where(GroupMembership.user_id == user.id)
        .order_by(Group.name)
    ).all()
    return Me(
        id=user.id,
        display_name=user.display_name,
        role=user.role,
        email=user.email,
        memberships=[MembershipOut(group_id=g, group_name=n, role=r) for g, n, r in rows],
    )


@router.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=201,
    responses={
        **error_responses(409),
        403: {"description": "Email is not on the university domain"},
    },
)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create a student account. **Role:** anyone. Only university emails are accepted."""
    domain = get_settings().allowed_email_domain
    email = body.email.lower()
    if not email.endswith("@" + domain):
        raise APIError(403, "email_domain_not_allowed", f"Only @{domain} accounts can join")
    if db.scalar(select(User).where(User.email == email)):
        raise APIError(409, "email_taken", "An account with this email already exists")
    user = User(
        email=email,
        display_name=body.display_name,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id), user=build_me(db, user))


@router.post("/auth/login", response_model=TokenResponse, responses=error_responses(401))
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange email and password for a bearer token. **Role:** anyone."""
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    # Same message for unknown email and wrong password, so accounts cannot be probed.
    if user is None or not verify_password(body.password, user.password_hash):
        raise APIError(401, "invalid_credentials", "Wrong email or password")
    return TokenResponse(access_token=create_access_token(user.id), user=build_me(db, user))


@router.get("/me", response_model=Me, responses=error_responses(401))
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Me:
    """The signed-in user, role and memberships. **Role:** any signed-in user."""
    return build_me(db, user)
