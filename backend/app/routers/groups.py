"""Groups router: membership, officer appointment and verification (FR-9, FR-12)."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit, policy
from app.auth import get_current_user
from app.db import get_db
from app.errors import APIError, error_responses
from app.models import Group, GroupMembership, User
from app.realtime import recheck_user
from app.schemas import GroupCreate, GroupOut, MemberOut, RoleUpdate, UserPublic

router = APIRouter(prefix="/groups", tags=["groups"])


def _get_group(db: Session, group_id: int) -> Group:
    group = db.get(Group, group_id)
    if group is None:
        raise APIError(404, "not_found", "Group not found")
    return group


def _group_out(db: Session, group: Group, user: User) -> GroupOut:
    count = db.scalar(
        select(func.count())
        .select_from(GroupMembership)
        .where(GroupMembership.group_id == group.id)
    )
    return GroupOut(
        id=group.id,
        name=group.name,
        description=group.description,
        verified=group.verified,
        member_count=count or 0,
        my_role=policy.membership_role(db, user.id, group.id),
    )


@router.get("", response_model=list[GroupOut], responses=error_responses(401))
def list_groups(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """All groups with member counts and your role. **Role:** any signed-in user."""
    groups = db.scalars(select(Group).order_by(Group.name)).all()
    return [_group_out(db, g, user) for g in groups]


@router.post("", response_model=GroupOut, status_code=201, responses=error_responses(401, 409))
def create_group(
    body: GroupCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Create a group; you become its first officer. **Role:** any signed-in user."""
    group = Group(name=body.name, description=body.description, created_by=user.id)
    db.add(group)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise APIError(409, "group_name_taken", "A group with this name exists") from exc
    db.add(GroupMembership(user_id=user.id, group_id=group.id, role="officer"))
    db.commit()
    return _group_out(db, group, user)


@router.get(
    "/{group_id}/members", response_model=list[MemberOut], responses=error_responses(401, 403, 404)
)
def list_members(
    group_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Members and their roles. **Role:** members of the group."""
    _get_group(db, group_id)
    if not policy.is_member(db, user.id, group_id):
        raise APIError(403, "not_group_member", "Only members can see the member list")
    rows = db.execute(
        select(User, GroupMembership.role)
        .join(GroupMembership, GroupMembership.user_id == User.id)
        .where(GroupMembership.group_id == group_id)
        .order_by(GroupMembership.role.desc(), User.display_name)
    ).all()
    return [MemberOut(user=UserPublic.model_validate(u), role=r) for u, r in rows]


@router.post(
    "/{group_id}/join",
    response_model=GroupOut,
    status_code=201,
    responses=error_responses(401, 404, 409),
)
def join_group(
    group_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Join a group as a member. **Role:** any signed-in user."""
    group = _get_group(db, group_id)
    if policy.is_member(db, user.id, group_id):
        raise APIError(409, "already_member", "You are already a member")
    db.add(GroupMembership(user_id=user.id, group_id=group_id, role="member"))
    db.commit()
    return _group_out(db, group, user)


@router.delete("/{group_id}/members/me", status_code=204, responses=error_responses(401, 404, 409))
def leave_group(
    group_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Leave a group. Group-only posts stop being visible immediately. **Role:** members.

    The last officer cannot leave, otherwise nobody could manage the group's drafts.
    """
    _get_group(db, group_id)
    membership = db.get(GroupMembership, (user.id, group_id))
    if membership is None:
        raise APIError(404, "not_found", "You are not a member of this group")
    if membership.role == "officer":
        officers = db.scalar(
            select(func.count())
            .select_from(GroupMembership)
            .where(GroupMembership.group_id == group_id, GroupMembership.role == "officer")
        )
        if officers == 1:
            raise APIError(409, "last_officer", "Appoint another officer before leaving")
    db.delete(membership)
    db.commit()
    recheck_user(user.id)  # drop live channels (drafts, group posts) at once


@router.put(
    "/{group_id}/members/{user_id}",
    response_model=MemberOut,
    responses=error_responses(401, 403, 404, 409),
)
def set_member_role(
    group_id: int,
    user_id: int,
    body: RoleUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Appoint or remove an officer. **Role:** officers of the group."""
    _get_group(db, group_id)
    if not policy.is_officer(db, user.id, group_id):
        raise APIError(403, "not_officer", "Only officers can change roles")
    membership = db.get(GroupMembership, (user_id, group_id))
    if membership is None:
        raise APIError(404, "not_found", "That user is not a member of this group")
    if membership.role == "officer" and body.role == "member" and user_id == user.id:
        raise APIError(409, "cannot_demote_self", "Ask another officer to remove your role")
    membership.role = body.role
    audit.record(db, user.id, "role_change", "group", group_id, user_id=user_id, role=body.role)
    db.commit()
    recheck_user(user_id)  # a removed officer leaves draft channels immediately
    return MemberOut(user=UserPublic.model_validate(db.get(User, user_id)), role=membership.role)


@router.post(
    "/{group_id}/verify", response_model=GroupOut, responses=error_responses(401, 403, 404)
)
def verify_group(
    group_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Mark a group as officially verified (FR-9). **Role:** student_affairs."""
    group = _get_group(db, group_id)
    if user.role != "student_affairs":
        raise APIError(403, "not_student_affairs", "Only Student Affairs can verify groups")
    group.verified = True
    audit.record(db, user.id, "verify_group", "group", group_id)
    db.commit()
    return _group_out(db, group, user)
