# C4 — Containers (as built)

> Owner: Omar. Matches the submitted code; the Assignment 1 target version is in the Git
> history and in `docs/assignment-1/Report.pdf`.

```mermaid
C4Container
    title CampusConnect — Containers (Assignment 2, as built)

    Person(user, "Student / Officer / Moderator / Student Affairs", "Uses a web browser")
    System_Ext(llm, "LLM provider", "Any OpenAI-compatible chat API: LM Studio locally or a hosted model")

    System_Boundary(cc, "CampusConnect") {
        Container(spa, "Web App", "React 19, TypeScript, Vite, TipTap", "Feed, groups, shared drafts, moderation, AI summary panel. Holds no secrets; makes no access decisions")
        Container(api, "Backend API", "Python, FastAPI, Uvicorn", "REST API, WebSocket hub at /ws, Access Policy, nh3 sanitizer, AI summary service")
        ContainerDb(db, "Database", "SQLite file via SQLAlchemy", "Users (bcrypt hashes), groups, memberships, posts, comments, drafts, reports, moderation records, summaries, audit events")
    }

    Rel(user, spa, "Uses", "HTTP, browser (localhost:5173)")
    Rel(spa, api, "Calls", "HTTPS/JSON, Authorization: Bearer JWT")
    Rel(api, spa, "Pushes live events", "WebSocket /ws?token=JWT")
    Rel(api, db, "Reads/writes", "SQL (SQLAlchemy, sync sessions)")
    Rel(api, llm, "Sends visible comments, receives summary JSON", "HTTPS POST /chat/completions, timeout")
```

## Explanation
- **Web App** — static React app (Vite dev server locally). Renders data, sends requests and
  listens on one WebSocket. It hides buttons a user cannot use, but the backend enforces every rule.
- **Backend API** — one FastAPI process serves REST and the WebSocket hub. Its modules are in
  `c4-component.md`. Only this container talks to the database and the LLM; the model's URL,
  name and key come from environment variables.
- **Database** — one SQLite file (ADR-03), created on start-up and filled by `scripts/seed.py`.
- **LLM provider** — optional. With no model configured, everything except summaries works.

## Differences from the Assignment 1 container diagram
| Assignment 1 | As built | Why (record) |
|---|---|---|
| PostgreSQL 16 | SQLite file | Fresh-clone setup without Docker; brief allows SQLite (ADR-03) |
| University sign-in (OIDC) as external system | Email + password inside the API, JWT | No real IdP available; passwords must be hashed (ADR-05) |
| Session cookie | Bearer token in header; token query parameter on the WebSocket | Same token for REST and WebSocket (ADR-05) |
| LLM behind an adapter | Same, any OpenAI-compatible endpoint | Settings-only model switch (ADR-02) |
