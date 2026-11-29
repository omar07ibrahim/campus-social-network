"""Identity (FR-11): registration domain rule, hashed passwords, token checks."""

from sqlalchemy import select

from app.models import User


def test_register_university_email_returns_token(client):
    res = client.post(
        "/auth/register",
        json={"email": "Layla@MBZUAI.ac.ae", "display_name": "Layla", "password": "longpass1"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "layla@mbzuai.ac.ae"
    assert body["user"]["role"] == "student"


def test_register_rejects_non_university_email(client):
    res = client.post(
        "/auth/register",
        json={"email": "x@gmail.com", "display_name": "X", "password": "longpass1"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "email_domain_not_allowed"


def test_register_duplicate_email_conflicts(client):
    data = {"email": "a@mbzuai.ac.ae", "display_name": "A", "password": "longpass1"}
    assert client.post("/auth/register", json=data).status_code == 201
    res = client.post("/auth/register", json=data)
    assert res.status_code == 409
    assert res.json()["code"] == "email_taken"


def test_password_is_stored_only_as_hash(client, session):
    client.post(
        "/auth/register",
        json={"email": "h@mbzuai.ac.ae", "display_name": "H", "password": "secretpass"},
    )
    user = session.scalar(select(User).where(User.email == "h@mbzuai.ac.ae"))
    assert "secretpass" not in user.password_hash
    assert user.password_hash.startswith("$2")


def test_login_and_me(client, make_user):
    make_user("Omar")
    res = client.post("/auth/login", json={"email": "omar@mbzuai.ac.ae", "password": "campus123"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    me = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["display_name"] == "Omar"


def test_login_wrong_password(client, make_user):
    make_user("Omar")
    res = client.post("/auth/login", json={"email": "omar@mbzuai.ac.ae", "password": "nope-nope"})
    assert res.status_code == 401
    assert res.json()["code"] == "invalid_credentials"


def test_protected_endpoint_without_token(client):
    res = client.get("/me")
    assert res.status_code == 401
    assert res.json() == {"detail": "Sign in first", "code": "not_authenticated"}


def test_protected_endpoint_with_forged_token(client):
    res = client.get("/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert res.status_code == 401
    assert res.json()["code"] == "invalid_token"


def test_health_works_without_ai(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
