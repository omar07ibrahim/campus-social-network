# UML Sequence — Two Officers Co-edit and Publish a Draft (as built)

> Owner: Omar. The collaborative interaction from Assignment 1, as implemented in
> `backend/app/routers/drafts.py`, `backend/app/realtime.py` and
> `frontend/src/pages/DraftEditorPage.tsx`. Message formats: `docs/websocket.md`.

```mermaid
sequenceDiagram
    actor S as Officer Salama (browser A)
    actor A as Officer Aro (browser B)
    participant API as Backend API (drafts router)
    participant P as Access Policy
    participant DB as SQLite
    participant HUB as Realtime hub (/ws)

    S->>HUB: connect /ws?token=JWT, then subscribe draft:1
    HUB->>P: can_edit_draft(Salama, draft 1)?
    P-->>HUB: yes (officer)
    HUB-->>S: subscribed, draft.presence [Salama]
    A->>HUB: connect, subscribe draft:1
    HUB-->>S: draft.presence [Aro, Salama]
    HUB-->>A: draft.presence [Aro, Salama]

    S->>API: GET /drafts/1
    API-->>S: 200 {version 2, ...}
    A->>API: GET /drafts/1
    API-->>A: 200 {version 2, ...}
    Note over S,A: Both edit text based on version 2

    S->>API: PUT /drafts/1 {content, version 2}
    API->>DB: UPDATE drafts SET ..., version=3 WHERE id=1 AND version=2
    DB-->>API: 1 row
    API-->>S: 200 {version 3}
    API->>HUB: publish draft.updated (version 3)
    HUB->>P: still an officer? (checked per recipient)
    HUB-->>A: draft.updated {version 3, editor Salama}
    Note over A: Aro has unsaved edits: banner "Salama saved version 3"

    A->>API: PUT /drafts/1 {content, version 2}
    API->>DB: UPDATE ... WHERE id=1 AND version=2
    DB-->>API: 0 rows
    API-->>A: 409 version_conflict {current: version 3}
    Note over A: Side-by-side view, "Keep mine and merge"
    A->>API: PUT /drafts/1 {merged, version 3}
    API-->>A: 200 {version 4}
    API->>HUB: publish draft.updated (version 4)
    HUB-->>S: draft.updated {version 4, editor Aro}

    S->>API: POST /drafts/1/publish {version 4, visibility group}
    API->>DB: INSERT post, UPDATE drafts ... WHERE version=4 AND published_post_id IS NULL
    alt draft unchanged since version 4
        API-->>S: 201 post
        API->>HUB: draft.published + post.created (feed, members only)
    else someone saved or published first
        API->>DB: ROLLBACK (post discarded)
        API-->>S: 409 version_conflict / already_published
    end
```

## Concurrency, failures and access
- **Simultaneous saves:** first save wins; the other gets 409 with the current draft, never a
  silent overwrite. Two simultaneous *Publish* clicks create one post.
- **Connection drops:** the browser shows "Reconnecting…", retries with backoff, re-subscribes
  and refetches the draft over REST, so no update is missed.
- **Access lost while editing:** if Aro is demoted, the hub sends
  `unsubscribed (access_revoked)` immediately, stops delivering draft events, and the editor
  closes; further saves get 404.
- **Not an officer:** subscribing to `draft:1` returns `forbidden_channel`; REST returns 404.
