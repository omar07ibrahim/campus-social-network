# ADR-05: Identity — University Email + Password, Bearer Tokens

- **Status:** Accepted (new in Assignment 2, 2026-11-29)
- **Owner:** Makar
- **Feasibility/review:** Omar (frontend token handling)
- **Related:** FR-11, NFR-7, ADR-01, `docs/websocket.md`

## Context
Assignment 1 planned sign-in through the university identity provider (OIDC) with an
`HttpOnly` session cookie. For Assignment 2 there is no real identity provider we can
register with, the brief requires that **passwords are stored only as hashes**, and the
WebSocket must authenticate even though a browser cannot set headers on it.

## Options considered
1. **Mock OIDC provider + session cookie** — closest to the A1 design, but adds a second
   service to run and a fake login page that does not prove anything.
2. **Email + password, server sessions in the database** — simple, but cookies need CSRF
   protection and cross-port cookie settings between Vite (5173) and the API (8000).
3. **Email + password, signed JWT bearer tokens** — stateless, the same token works for REST
   (`Authorization` header) and WebSocket (`token` query parameter), no CSRF exposure.

## Decision
Option 3.
- Registration accepts only addresses on `ALLOWED_EMAIL_DOMAIN` (default `mbzuai.ac.ae`).
- Passwords are hashed with **bcrypt** (salted, slow by design); plain passwords are never
  stored or logged. Login errors do not reveal whether the email exists.
- Tokens are HS256 JWTs with the user id and an expiry (`JWT_EXPIRE_MINUTES`, default 8 h),
  signed with `JWT_SECRET` from the environment. If it is empty, a random secret is created on
  first start and kept in `JWT_SECRET_FILE` (default `backend/.jwt_secret`, ignored by Git), so a
  restarted backend accepts existing tokens and WebSocket clients reconnect instead of being
  signed out (found while recording the demo video).
- The browser keeps the token in `sessionStorage` (per tab, cleared when the tab closes).
- Roles are not put in the token; each request loads the user, so a role change applies at once.

## Consequences
- **Positive:** One mechanism for REST and WebSocket; easy to test (`create_access_token` in fixtures).
- **Positive:** Role and membership changes take effect immediately because they are read from
  the database per request (and per WebSocket message).
- **Negative:** A token readable by JavaScript can be stolen by an XSS bug; this is why rich text
  is sanitised twice (ADR-06) and the token lives in `sessionStorage`, not `localStorage`.
- **Negative:** Tokens cannot be revoked before expiry (no server-side session list); sign-out
  only deletes the local copy. Listed as a known limitation.
- **Negative:** No email verification — anyone who types a university address can register it.
  A real deployment would send a confirmation link or use the university's SSO.
