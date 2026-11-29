# CampusConnect — Assignment 2 Summary

AI1220 · MBZUAI · Repository `omar07ibrahim/campus-social-network`, tag `assignment-2`.
Setup: root `README.md`. Everything else is documented in the repository: `docs/openapi.json`,
`docs/websocket.md`, `docs/requirements-status.md`, `docs/adr/`, `docs/diagrams/`, `docs/demo.md`.

## Ownership

| Member | GitHub | Parts of the system | Documentation owned | Main pull requests |
|---|---|---|---|---|
| Makar Ulesov | @triplepiner | Backend core: data model and DB constraints, password hashing and JWT auth, error format, seed and OpenAPI export, CI | `backend/README.md`, `docs/openapi.json`, ER + component diagrams, ADR-03, ADR-05 | [#8](https://github.com/omar07ibrahim/campus-social-network/pull/8), [#13](https://github.com/omar07ibrahim/campus-social-network/pull/13) |
| Salama Aldhaheri | @SalamaAldhaheri | Access Policy, groups and audience control, posts and comments, rich-text sanitizer, moderation, appeals and audit log | `docs/requirements-status.md`, ADR-01, ADR-06 | [#9](https://github.com/omar07ibrahim/campus-social-network/pull/9), [#13](https://github.com/omar07ibrahim/campus-social-network/pull/13) |
| Omar Ibrahim | @omar07ibrahim | WebSocket hub and live events, shared drafts with version checks, React frontend (TipTap, live feed, draft editor, moderation UI) | `docs/websocket.md`, `frontend/README.md`, root `README.md`, container/context/sequence diagrams, ADR-04 | [#10](https://github.com/omar07ibrahim/campus-social-network/pull/10), [#12](https://github.com/omar07ibrahim/campus-social-network/pull/12) |
| Aro Dana | @arokurd | AI feature: OpenAI-compatible LLM client with timeout, visible-data prompt, output checks, summaries and flags | `docs/demo.md`, `docs/changes-from-a1.md`, this summary, ADR-02 | [#11](https://github.com/omar07ibrahim/campus-social-network/pull/11), [#13](https://github.com/omar07ibrahim/campus-social-network/pull/13) |

## Changes from Assignment 1 (full list with reasons: `docs/changes-from-a1.md`)

| Change | Reason | Record |
|---|---|---|
| PostgreSQL → **SQLite** (sync SQLAlchemy, no Alembic) | Must run from a fresh clone with the README alone; brief allows SQLite | ADR-03 (revised) |
| University OIDC + cookie → **email + bcrypt password, JWT** (header for REST, `?token=` for WebSocket) | No real identity provider; passwords must be hashed; browsers cannot set WebSocket headers | ADR-05 (new) |
| Live channels **rechecked on every message** and right after membership/role changes | A user who loses access must stop receiving | ADR-01, ADR-04 |
| Moderators may **open any post** (not in their feed); invisible posts are **404 on every endpoint** | Reports on group posts must be actionable; no existence leaks | ADR-01 |
| `hide`/`remove` merged into one **hide**; campus posts may name a group | Every decision stays appealable; officers publish group drafts campus-wide | ADR-01, ADR-04 |
| Rich text: TipTap HTML cleaned with **nh3 allow-list** (http/https/mailto), DOMPurify on display | Brief requires allow-list cleaning; defence in depth | ADR-06 (new) |
| LLM via any **OpenAI-compatible** API from env, 20 s timeout, **502** for unusable output | Model switch by settings only; clear result on failures | ADR-02 (updated) |
| Dropped: rate limiting (429), load/uptime/recovery/usability checks, account deletion | Course release runs locally; listed as partial/dropped with reasons | `requirements-status.md` |

## Container diagram (as built)

MERMAID:c4-container.md

## Backend API — component diagram (as built)

MERMAID:c4-component.md

## Entity relationship diagram (as built)

MERMAID:er-diagram.md
