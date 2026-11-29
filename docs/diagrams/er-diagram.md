# Entity Relationship Diagram (as built)

> Owner: Makar. Matches `backend/app/models.py` on the submitted commit. Tables are created
> by SQLAlchemy at start-up in SQLite (ADR-03).

```mermaid
erDiagram
    users ||--o{ group_memberships : has
    groups ||--o{ group_memberships : has
    users ||--o{ groups : creates
    users ||--o{ posts : writes
    groups |o--o{ posts : "posted in / by"
    posts ||--o{ comments : has
    users ||--o{ comments : writes
    groups ||--o{ drafts : prepares
    users ||--o{ drafts : "last edited"
    drafts |o--o| posts : "published as"
    posts ||--o{ reports : receives
    users ||--o{ reports : files
    posts ||--o{ moderation_records : "subject of"
    users ||--o{ moderation_records : "decides / decides appeal"
    posts ||--o{ thread_summaries : summarised
    thread_summaries ||--o{ summary_flags : receives
    users ||--o{ summary_flags : files
    users ||--o{ audit_events : performs

    users {
        int id PK
        string email UK "university domain only"
        string display_name
        string password_hash "bcrypt, never plain"
        string role "student | moderator | student_affairs"
        datetime created_at
    }
    groups {
        int id PK
        string name UK
        string description
        bool verified "set by student_affairs"
        int created_by FK
        datetime created_at
    }
    group_memberships {
        int user_id PK, FK
        int group_id PK, FK
        string role "member | officer"
        datetime joined_at
    }
    posts {
        int id PK
        int author_id FK
        int group_id FK "required when visibility = group"
        string visibility "campus | group"
        text content_html "nh3-cleaned"
        string status "published | hidden"
        datetime created_at
    }
    comments {
        int id PK
        int post_id FK
        int author_id FK
        text content "plain text, 1-1000"
        datetime created_at
    }
    drafts {
        int id PK
        int group_id FK
        string title
        text content_html "nh3-cleaned"
        int version "optimistic lock"
        int last_edited_by FK
        int published_post_id FK "null until published"
        datetime created_at
        datetime updated_at
    }
    reports {
        int id PK
        int post_id FK
        int reporter_id FK
        string reason
        bool resolved
        datetime created_at
    }
    moderation_records {
        int id PK
        int post_id FK
        int decided_by FK
        string reason
        datetime decided_at
        string appeal_status "none | pending | restored | upheld"
        string appeal_statement
        int appeal_decided_by FK "must differ from decided_by"
        string appeal_note
        datetime appeal_decided_at
    }
    thread_summaries {
        int id PK
        int post_id FK
        int requested_by FK
        text points_json "points + cited comment ids"
        int comment_count
        string model
        int flag_count
        datetime created_at
    }
    summary_flags {
        int id PK
        int summary_id FK
        int user_id FK
        string reason
        datetime created_at
    }
    audit_events {
        int id PK
        int actor_id FK
        string action "hide_post, appeal, appeal_decision, role_change, verify_group"
        string target_type
        int target_id
        text details_json
        datetime created_at
    }
```

## Constraints enforced by the database

| Constraint | Rule it protects |
|---|---|
| `users.email` UNIQUE; `role` CHECK in three values | one account per address; known roles only |
| `group_memberships` PK (`user_id`, `group_id`); `role` CHECK | one membership per user and group |
| `posts`: `visibility = 'campus' OR group_id IS NOT NULL` | group-only posts always belong to a group |
| `posts.status` CHECK `published`/`hidden` | hidden posts are kept, never deleted, so they can be appealed |
| `reports` UNIQUE (`post_id`, `reporter_id`) | one report per user per post (FR-10) |
| `moderation_records`: `appeal_decided_by IS NULL OR appeal_decided_by <> decided_by` | a second moderator decides the appeal (ADR-01) |
| `summary_flags` UNIQUE (`summary_id`, `user_id`) | one flag per user per summary |
| Foreign keys on (SQLite `PRAGMA foreign_keys=ON`) | no orphaned rows |

Rules that need more than one row stay in code: membership checks (`app/policy.py`), the draft
version check (a conditional `UPDATE`, `app/routers/drafts.py`), and writing a moderation
record together with its audit event in one transaction (`app/routers/moderation.py`).

## Changes from the Assignment 1 model
- Integer ids instead of UUIDs (SQLite, simpler URLs and tests).
- `password_hash` on `users` (password sign-in, ADR-05).
- Moderation `action` (`hide`/`remove`) merged into one *hide* action; `reports.resolved` added
  so the moderation queue shows only open reports.
- `summary_flags` table added, so each user can flag a summary only once.
- Campus posts may name a group: an officer can publish a group's draft to the whole campus.
