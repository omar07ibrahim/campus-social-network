"""One error format for the whole REST API (documented in OpenAPI and docs/websocket.md).

Validation errors keep FastAPI's standard 422 shape; every other error is
``{"detail": "<message for people>", "code": "<stable machine code>"}``.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Body of every non-422 error response."""

    detail: str = Field(examples=["You are not a member of this group"])
    code: str = Field(examples=["not_group_member"])


class APIError(Exception):
    """Raise from any endpoint to return ``ErrorResponse`` with the given status."""

    def __init__(self, status_code: int, code: str, detail: str, extra: dict | None = None):
        self.status_code = status_code
        self.code = code
        self.detail = detail
        self.extra = extra or {}


def error_responses(*codes: int) -> dict[int | str, dict]:
    """``responses=`` argument for route decorators, so OpenAPI lists each error status."""
    descriptions = {
        401: "Missing, invalid or expired token",
        403: "Signed in, but your role or membership does not allow this",
        404: "Not found, or not visible to you",
        409: "Conflicts with the current state (duplicate, stale version, ...)",
        502: "The AI model returned output that failed our checks",
        503: "The AI model is not configured, unreachable or timed out",
    }
    return {c: {"model": ErrorResponse, "description": descriptions[c]} for c in codes}


def install_error_handlers(app: FastAPI) -> None:
    """Register the ``APIError`` handler on the app."""

    @app.exception_handler(APIError)
    async def _handle_api_error(_request: Request, exc: APIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code, **exc.extra},
        )
