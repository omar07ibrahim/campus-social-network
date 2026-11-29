"""FastAPI application: wires settings, database, error format and routers together."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.errors import install_error_handlers
from app.routers import auth, drafts, groups, moderation, posts, summaries, ws
from app.schemas import Health
from app.settings import get_settings

API_DESCRIPTION = """
CampusConnect REST API (AI1220 Assignment 2).

**Authentication:** `POST /auth/login` returns a bearer token. Send it as
`Authorization: Bearer <token>`. The WebSocket channel takes the same token as the
`token` query parameter (see `docs/websocket.md`).

**Errors:** 422 uses FastAPI's validation format. Every other error is
`{"detail": "...", "code": "..."}`; `code` is stable and safe to branch on.
"""


def create_app() -> FastAPI:
    """Build the application. Tests call this after pointing ``db`` at a temporary database."""
    settings = get_settings()
    if db.engine is None:
        db.configure(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        db.init_db()
        yield

    app = FastAPI(
        title="CampusConnect API", version="2.0.0", description=API_DESCRIPTION, lifespan=lifespan
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    for module in (auth, groups, posts, drafts, moderation, summaries, ws):
        app.include_router(module.router)

    @app.get("/health", response_model=Health, tags=["meta"])
    def health() -> Health:
        """Liveness check. **Role:** anyone. Works even when no AI model is configured."""
        return Health(ai_configured=bool(settings.llm_base_url and settings.llm_model))

    return app


app = create_app()
