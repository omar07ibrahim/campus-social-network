# C4 — Components of the Backend API (as built)

> Owner: Makar. Each box is a module in `backend/app/`; arrows are the imports and calls
> actually present in the code.

```mermaid
flowchart LR
    spa["<b>Web App</b><br/>[Container: React + Vite]"]
    llm["<b>LLM provider</b><br/>[External: OpenAI-compatible API<br/>LM Studio / hosted]"]
    db[("<b>Database</b><br/>[Container: SQLite file]")]

    subgraph api["Backend API — FastAPI container (backend/app)"]
        direction LR
        authr["<b>Auth router</b><br/>routers/auth.py<br/>register, login, /me"]
        subgraph routers["REST routers"]
            direction TB
            posts["<b>Posts & comments</b><br/>routers/posts.py"]
            groups["<b>Groups</b><br/>routers/groups.py"]
            drafts["<b>Drafts</b><br/>routers/drafts.py<br/>version check"]
            moderation["<b>Moderation</b><br/>routers/moderation.py"]
            summaries["<b>AI summaries</b><br/>routers/summaries.py"]
        end
        ws["<b>WebSocket endpoint</b><br/>routers/ws.py"]
        hub["<b>Realtime hub</b><br/>realtime.py<br/>per-message access check"]
        deps["<b>Auth dependency</b><br/>auth.py + security.py<br/>JWT, bcrypt"]
        policy["<b>Access Policy</b><br/>policy.py"]
        sanitize["<b>Sanitizer</b><br/>sanitize.py (nh3)"]
        summary["<b>Summary service</b><br/>services/summary.py<br/>output checks"]
        llmc["<b>LLM adapter</b><br/>services/llm.py<br/>timeout"]
        orm["<b>Models & DB</b><br/>models.py, db.py<br/>SQLAlchemy"]
    end

    spa -- "HTTPS/JSON + Bearer token" --> authr
    spa -- "HTTPS/JSON + Bearer token" --> routers
    spa -- "WebSocket ?token=" --> ws
    routers --> deps
    ws --> deps
    routers -- "may this user see/do this?" --> policy
    hub -- "filter every message" --> policy
    routers -- "publish events" --> hub
    ws -- "subscribe / presence" --> hub
    posts --> sanitize
    drafts --> sanitize
    summaries --> summary
    summary --> policy
    summary --> llmc
    llmc -- "POST /chat/completions" --> llm
    routers --> orm
    orm -- "SQL" --> db
```

## Responsibilities

| Component | Code | Responsible for |
|---|---|---|
| Auth router + dependency | `routers/auth.py`, `auth.py`, `security.py` | Registration limited to the university domain, bcrypt hashes, JWT issue/check, current user (FR-11) |
| Access Policy | `policy.py` | Every visibility and role decision; used by REST, the hub and the summary service (ADR-01) |
| Posts & comments | `routers/posts.py` | Feed filtered in SQL, rich-text posts, comments (FR-1..FR-4) |
| Groups | `routers/groups.py` | Join/leave, officers, verification; triggers a live access recheck (FR-9, FR-12) |
| Drafts | `routers/drafts.py` | Versioned saves, 409 with the current draft, publish once (FR-7, ADR-04) |
| Moderation | `routers/moderation.py`, `audit.py` | Reports, hiding, one appeal by a second moderator, audit rows (FR-5/6/10/14) |
| Sanitizer | `sanitize.py` | nh3 allow-list on every rich-text save (ADR-06) |
| WebSocket endpoint + hub | `routers/ws.py`, `realtime.py` | Token check, channels, presence, delivering events only to allowed users (FR-13) |
| Summary service + LLM adapter | `services/summary.py`, `services/llm.py` | Visible-data prompt, model call with timeout, output checks (FR-8, FR-15, ADR-02) |
| Models & DB | `models.py`, `db.py` | Tables and constraints (see `er-diagram.md`), sessions |
