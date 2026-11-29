# CampusConnect — backend

FastAPI + SQLAlchemy + SQLite. Owner: Makar (core, data, auth); access control and
moderation: Salama; realtime and drafts: Omar; AI summaries: Aro.

## Run
```bash
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                     # optional; defaults work locally
python -m scripts.seed                                   # demo data, password campus123
uvicorn app.main:app --port 8000
```
Interactive API docs: http://localhost:8000/docs. Reset the demo data with
`python -m scripts.seed --reset`.

## Checks
```bash
pytest                       # all backend tests
ruff check .                 # linter
ruff format --check .        # formatter (ruff format . to fix)
python -m scripts.export_openapi   # regenerate ../docs/openapi.json after API changes
```

## How the code is organized
Modules match the boxes in `docs/diagrams/c4-component.md`.

| Path | Responsibility | Owner |
|---|---|---|
| `app/main.py` | App factory: CORS, error handler, routers, table creation | Makar |
| `app/settings.py` | All settings from environment / `.env` (`.env.example` lists them) | Makar |
| `app/db.py`, `app/models.py` | SQLite engine, sessions, tables and constraints | Makar |
| `app/security.py`, `app/auth.py`, `app/routers/auth.py` | bcrypt hashes, JWT, current user, register/login/me | Makar |
| `app/errors.py` | `{detail, code}` error format and OpenAPI error responses | Makar |
| `app/schemas.py` | Request/response models with examples | all |
| `app/policy.py` | Access Policy: every visibility and role rule | Salama |
| `app/sanitize.py` | nh3 allow-list cleaning of rich text | Salama |
| `app/routers/groups.py`, `posts.py`, `moderation.py`, `app/audit.py` | Communities, publishing, moderation, appeals, audit log | Salama |
| `app/realtime.py`, `app/routers/ws.py` | WebSocket hub, channels, per-message access checks | Omar |
| `app/routers/drafts.py` | Shared drafts with version checks | Omar |
| `app/services/llm.py` | OpenAI-compatible model client with timeout | Aro |
| `app/services/summary.py`, `app/routers/summaries.py` | Visible-data prompts, output checks, summaries and flags | Aro |
| `scripts/seed.py`, `scripts/export_openapi.py` | Demo data, OpenAPI export | Makar |

## Where each feature lives
- **Sign-in / roles:** `routers/auth.py`, `auth.py`. Every protected endpoint depends on `get_current_user`.
- **Audience and role rules:** `policy.py` only. Routers call it, the hub calls it before every
  message, and the summary service calls it before building a prompt.
- **Rich text:** `sanitize.clean_html` runs on every post and draft save.
- **Live updates:** routers call `realtime.publish(...)` after their commit.
- **Concurrent edits:** `routers/drafts.py`, `save_draft` (conditional `UPDATE … WHERE version = ?`).
- **AI:** `services/summary.py`, `summarize_thread`. The prompt contains only id, display name and
  text of comments the user can see.

## Tests (`tests/`)
| File | Covers |
|---|---|
| `test_auth.py` | domain rule, hash-only passwords, tokens |
| `test_access.py` | hand-crafted requests against audience and role rules |
| `test_posts.py`, `test_groups.py` | rich text kept/stripped, groups and officers |
| `test_moderation.py` | reports, hiding, appeals, DB second-moderator constraint |
| `test_drafts.py`, `test_websocket.py` | version conflicts; live updates, presence, reconnect, refused/revoked channels |
| `test_ai_summary.py` | AI feature with fake models: data limits, output checks, timeouts, AI off |
