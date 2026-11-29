"""Shared fixtures: a fresh SQLite database per test and helpers to sign users in."""

import pytest
from fastapi.testclient import TestClient

from app import db
from app.models import Group, GroupMembership, User
from app.security import create_access_token, hash_password

PASSWORD = "campus123"
# bcrypt is slow on purpose; hash once and reuse it for every test user.
PASSWORD_HASH = hash_password(PASSWORD)


@pytest.fixture
def client(tmp_path):
    """A TestClient on a brand-new database file."""
    db.configure(f"sqlite:///{tmp_path / 'test.db'}")
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def session(client):
    """Direct database session for arranging test data."""
    with db.session_scope() as s:
        yield s


@pytest.fixture
def make_user(session):
    """Create a user and return ``(user, auth_headers)``."""

    def _make(name: str, role: str = "student"):
        user = User(
            email=f"{name.lower()}@mbzuai.ac.ae",
            display_name=name,
            password_hash=PASSWORD_HASH,
            role=role,
        )
        session.add(user)
        session.commit()
        return user, {"Authorization": f"Bearer {create_access_token(user.id)}"}

    return _make


@pytest.fixture
def make_group(session):
    """Create a group with the given officers and members; returns the group."""

    def _make(name: str, officers=(), members=()):
        creator = officers[0] if officers else members[0]
        group = Group(name=name, created_by=creator.id)
        session.add(group)
        session.flush()
        for u in officers:
            session.add(GroupMembership(user_id=u.id, group_id=group.id, role="officer"))
        for u in members:
            session.add(GroupMembership(user_id=u.id, group_id=group.id, role="member"))
        session.commit()
        return group

    return _make
