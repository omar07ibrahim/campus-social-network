# CampusConnect

A social network for the MBZUAI community — AI1220 Assignment 2 (full implementation).
Students post rich-text updates to the campus or to their groups, comment live, group
officers co-edit announcements in real time, moderators handle reports and appeals, and an
AI feature summarises long comment threads with links to the comments behind each point.

| Part | Technology | Docs |
|---|---|---|
| Backend | Python 3.11+, FastAPI, SQLAlchemy, SQLite | [`backend/README.md`](backend/README.md) |
| Frontend | React 19, TypeScript, Vite, TipTap | [`frontend/README.md`](frontend/README.md) |
| API | REST + one WebSocket endpoint | [`docs/openapi.json`](docs/openapi.json), [`docs/websocket.md`](docs/websocket.md) |
| Design | C4, ER, sequence diagrams; ADRs | [`docs/diagrams/`](docs/diagrams), [`docs/adr/`](docs/adr) |
| Status | Requirements, evidence, known limits | [`docs/requirements-status.md`](docs/requirements-status.md) |
| Summary | 3-page PDF: diagrams, changes since A1, ownership | [`docs/summary.pdf`](docs/summary.pdf) |
| Demo video | 3.5-minute walkthrough of the release, with subtitles | [`docs/demo/CampusConnect_A2_demo.mp4`](docs/demo/CampusConnect_A2_demo.mp4) |

## Requirements
- Python **3.11 or newer**
- Node.js **20 or newer** with npm
- Optional, for AI summaries: an OpenAI-compatible model server (see *AI model* below)

## 1. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # Windows: copy .env.example .env
python -m scripts.seed               # fictional demo data (see accounts below)
uvicorn app.main:app --port 8000
```
API docs: http://localhost:8000/docs · health check: http://localhost:8000/health

## 2. Frontend (second terminal)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**. For a live-update demo, open a second browser profile or a
private window and sign in as another user.

## Demo accounts (fictional)
Every account's password is **`campus123`**; emails are `<name>@mbzuai.ac.ae`.

| Account | Role | Notes |
|---|---|---|
| `salama@` | student | officer of *Robotics Club* (verified) |
| `aro@` | student | officer of *Robotics Club* |
| `omar@` | student | member of Robotics Club, officer of *Chess Society* |
| `noor@` | student | member of Chess Society only, so Robotics Club group posts are hidden from her |
| `makar@`, `layla@` | moderator | two moderators, so appeals can be decided by a second one |
| `hessa@` | student_affairs | can verify groups |

Reset the data at any time: `python -m scripts.seed --reset` (in `backend/`).

## Configuration
Every setting is listed with an explanation in [`backend/.env.example`](backend/.env.example)
(database URL, JWT secret, allowed email domain, CORS origins, AI model settings) and
[`frontend/.env.example`](frontend/.env.example) (API URL). The defaults work for a local run.
`.env` files are ignored by Git; no secret is committed or sent to the browser.

## AI model
Summaries call an **OpenAI-compatible chat-completions API from the backend only**. Set in
`backend/.env`, then restart the backend:

| Option | Settings |
|---|---|
| **Ollama (tested with `qwen2.5:3b`)** — `ollama pull qwen2.5:3b` | `LLM_BASE_URL=http://localhost:11434/v1`, `LLM_MODEL=qwen2.5:3b` |
| **LM Studio** — load e.g. *Qwen2.5 7B Instruct*, start the local server | `LLM_BASE_URL=http://localhost:1234/v1`, `LLM_MODEL=<model id shown by LM Studio>` |
| **Hosted API** (your own key) | `LLM_BASE_URL=https://api.openai.com/v1`, `LLM_MODEL=gpt-4o-mini`, `LLM_API_KEY=sk-…` |
| **Hosted reasoning model** (e.g. K2 Think, your own key) | `LLM_BASE_URL=<provider URL ending in /v1>`, `LLM_MODEL=<id from GET /v1/models>`, `LLM_API_KEY=…`, `LLM_TIMEOUT_SECONDS=60` (reasoning takes longer; `<think>` blocks in the reply are removed before the output check) |

`LLM_TIMEOUT_SECONDS` (default 20) limits every model call. The first call after a local model
starts can take longer while the model loads; click *Summarise* again or raise the timeout. With no model configured, or the
model unreachable, the product starts and works normally; the *Summarise* button then shows a
clear message. Threads need `SUMMARY_MIN_COMMENTS` comments (default 20; the demo thread
*Robotics build night* has 24).

## Tests, linters, formatters
```bash
cd backend && pytest                                  # all backend tests (one command)
cd backend && ruff check . && ruff format --check .  # Python lint + format
cd frontend && npm run lint && npm run format:check && npm run typecheck
```
Regenerate the API specification after changing endpoints:
`cd backend && python -m scripts.export_openapi`.

## Repository layout
```
backend/      FastAPI app (app/), tests (tests/), seed + OpenAPI export scripts (scripts/)
frontend/     React app (src/api, src/auth, src/realtime, src/components, src/pages)
docs/         openapi.json, websocket.md, requirements-status.md, demo.md, summary.pdf,
              adr/ (decision records), diagrams/ (Mermaid sources), assignment-1/ (A1 archive)
```

## Team
| Member | GitHub | Owns |
|---|---|---|
| Makar Ulesov | @triplepiner | Backend core: data model, auth, seed, OpenAPI; `backend/README.md`, ER + component diagrams, ADR-03, ADR-05 |
| Salama Aldhaheri | @SalamaAldhaheri | Access control, groups, posts, moderation, sanitizer; `docs/requirements-status.md`, ADR-01, ADR-06 |
| Omar Ibrahim | @omar07ibrahim | WebSocket hub, shared drafts, React frontend; `docs/websocket.md`, `frontend/README.md`, this README, container diagram, ADR-04 |
| Aro Dana | @arokurd | AI summaries (LLM adapter, output checks); `docs/demo.md`, `docs/summary.pdf`, ADR-02 |
