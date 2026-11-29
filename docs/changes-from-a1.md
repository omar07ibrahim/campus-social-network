# Changes from Assignment 1

> Owner: Aro (collected from each owner's ADR). The same list, shortened, is in `summary.pdf`.

| # | Area | Assignment 1 design | As built | Reason | Record |
|---|---|---|---|---|---|
| 1 | Data store | PostgreSQL 16, async SQLModel, Alembic | SQLite, SQLAlchemy 2.0 sync sessions, `create_all` | Teaching team must run from a fresh clone with the README only; brief allows SQLite | ADR-03 (revised) |
| 2 | Identity | University OIDC sign-in, `HttpOnly` session cookie | University-domain email + bcrypt password, JWT bearer token | No real IdP available; passwords must be hashed; one token for REST and WebSocket | ADR-05 (new) |
| 3 | WebSocket auth | Session cookie | Token as `?token=` query parameter, close code 4401 | Browsers cannot send headers on WebSockets | ADR-05, `websocket.md` |
| 4 | Live access checks | Filter events per recipient | Also recheck a user's channels immediately when membership or officer role changes | Brief: a user who loses access must stop receiving | ADR-01, ADR-04 |
| 5 | Moderator visibility | Moderators act on reports | Moderators can open any post, incl. group-only ones (not in their feed) | Otherwise reports on group posts cannot be handled (found by a test) | ADR-01 |
| 6 | Invisible posts | 404 for posts | 404 for posts, comments, reports and summaries | No existence leak through any endpoint | ADR-01 |
| 7 | Moderation actions | `hide` and `remove` | One `hide` action, content always kept | Every decision stays appealable | ADR-01 |
| 8 | Campus posts | Campus posts have no group | Campus posts may name a group | Officers publish group announcements to the whole campus | ADR-04, ER |
| 9 | Rich text | React editor, server-side sanitising (unspecified) | TipTap HTML cleaned with nh3 allow-list, DOMPurify on display | Brief requires allow-list sanitising and http/https/mailto only | ADR-06 (new) |
| 10 | LLM integration | Adapter + mock | OpenAI-compatible HTTP client, model/URL/key from env, 20 s timeout, 502 for unusable output | Any model by settings only; local models are slower than planned | ADR-02 (updated) |
| 11 | Error format | 401/403/404/409/429/503 | 429 rate limiting dropped; 502 `summary_unusable` added | Rate limiting not needed for the course release; clear result for bad AI output | `requirements-status.md` |
| 12 | Hub deployment | Inside the API, Redis later | Same; in-memory, single process | — | ADR-04 |
| 13 | Ids | UUIDs | Integers | SQLite, simpler URLs and tests | ER diagram |
| 14 | Dropped NFR checks | Load test, uptime, PITR, hallway test, CI secret scan | Not done | Course release runs locally; see status file | `requirements-status.md` |
