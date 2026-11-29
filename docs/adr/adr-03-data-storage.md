# ADR-03: Data Storage Approach

- **Status:** Accepted — revised 2026-11-29 for Assignment 2 (supersedes the 2026-10-05 PostgreSQL decision)
- **Owner:** Makar
- **Related:** NFR-2, NFR-5, NFR-9, NFR-12, ADR-01, ADR-04, `docs/diagrams/er-diagram.md`

## Context
Assignment 1 chose PostgreSQL 16 with async SQLModel and Alembic. Building Assignment 2 added
a constraint we had not weighed enough: the teaching team must start the product **from a
fresh clone by following the README alone**, and the brief states that SQLite is sufficient.
A Postgres requirement means Docker or a local server install on every grader's machine,
which is a likely point of failure during the oral exam. The data is still relational, and the
integrity rules (visibility ⇔ group, second moderator, one report per user, versioned drafts)
still matter.

## Options considered
1. **Keep PostgreSQL (Docker Compose)** — production-like, but adds Docker to setup and to the
   oral-exam demo; nothing in our pilot-scale requirements needs it yet.
2. **SQLite through SQLAlchemy 2.0** — a single file, no install; supports foreign keys (when
   switched on), CHECK and UNIQUE constraints and transactions — everything our rules use.
3. **Document store** — already rejected in Assignment 1: the data is relational.

## Decision
Option 2. SQLite file `backend/campusconnect.db`, SQLAlchemy 2.0 ORM with **synchronous**
sessions (FastAPI runs sync endpoints in a thread pool), `PRAGMA foreign_keys=ON` on every
connection, tables created at start-up with `create_all`. `DATABASE_URL` is a setting, so
moving to PostgreSQL later is a configuration change plus a driver.

## Consequences
- **Positive:** `pip install` + `python -m scripts.seed` is the whole database setup; data
  survives restarts (A2 requirement); every test gets a fresh database file.
- **Positive:** All Assignment 1 integrity rules are kept as database constraints (ER diagram).
- **Negative:** SQLite allows one writer at a time — fine for a demo and a pilot, not for
  thousands of concurrent writers. NFR-1/NFR-2 are therefore verified only at demo scale
  (`docs/requirements-status.md`).
- **Negative:** No migration tool: schema changes need `python -m scripts.seed --reset`.
  Acceptable for a course release; Alembic is the next step before real users.
- **Negative:** No point-in-time recovery (NFR-9); recovery means copying the database file.
