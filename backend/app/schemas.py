"""Request and response bodies. Field examples appear in docs/openapi.json."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

Trimmed = Annotated[str, StringConstraints(strip_whitespace=True)]


class ORMModel(BaseModel):
    """Base for responses built from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


# --- identity ---------------------------------------------------------------


class RegisterRequest(BaseModel):
    """New account. The email must be on the university domain (FR-11)."""

    email: EmailStr = Field(examples=["layla@mbzuai.ac.ae"])
    display_name: Annotated[Trimmed, StringConstraints(min_length=1, max_length=100)] = Field(
        examples=["Layla"]
    )
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)] = Field(
        examples=["campus-demo-1"]
    )


class LoginRequest(BaseModel):
    """Email and password sign-in."""

    email: EmailStr = Field(examples=["omar@mbzuai.ac.ae"])
    password: str = Field(examples=["campus123"])


class UserPublic(ORMModel):
    """What other users may see about a user."""

    id: int
    display_name: str = Field(examples=["Omar"])
    role: Literal["student", "moderator", "student_affairs"]


class MembershipOut(BaseModel):
    """One of the signed-in user's groups and their role in it."""

    group_id: int
    group_name: str
    role: Literal["member", "officer"]


class Me(UserPublic):
    """The signed-in user, with email and memberships."""

    email: str
    memberships: list[MembershipOut] = []


class TokenResponse(BaseModel):
    """Bearer token for the ``Authorization`` header and the WebSocket ``token`` parameter."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: Me


class Health(BaseModel):
    """Liveness and whether an AI model is configured."""

    status: Literal["ok"] = "ok"
    ai_configured: bool
