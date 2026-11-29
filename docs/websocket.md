# WebSocket API

> Owner: Omar. Implementation: `backend/app/routers/ws.py` (protocol),
> `backend/app/realtime.py` (hub, access checks), client: `frontend/src/realtime/`.
> Tests: `backend/tests/test_websocket.py`.

One endpoint carries every live channel. Live messages are **notifications only**: all
writes go through the REST API, so validation and access rules live in one place.

## Connecting and authenticating

```
ws://localhost:8000/ws?token=<access_token>
```

A browser cannot send an `Authorization` header when it opens a WebSocket, so the bearer
token from `POST /auth/login` travels as the `token` query parameter. The server accepts
the socket, checks the token, then:

| Token | Server sends | Then |
|---|---|---|
| valid | `{"type": "ready", "user": {"id": 3, "display_name": "Omar", "role": "student"}}` | waits for messages |
| missing, forged or expired | `{"type": "error", "code": "invalid_token", "detail": "Sign in again"}` | closes with code **4401** |

The client should not reconnect after 4401 without signing in again.

## Channels

| Channel | Who may join | Events |
|---|---|---|
| `feed` | any signed-in user | `post.created`, `post.hidden`, `post.restored` — each filtered per recipient |
| `post:<post_id>` | anyone allowed to see the post (`GET /posts/{id}` = 200) | `comment.created` |
| `draft:<draft_id>` | officers of the draft's group | `draft.presence`, `draft.updated`, `draft.published` |
| `moderation` | moderators | `report.created` |

**Access is checked twice:** when the client subscribes, and again for **every message**
before it is sent. A user who leaves a group, or an officer who is demoted, stops receiving
at once; the server also sends `unsubscribed` with `reason: "access_revoked"` immediately
after the change (`recheck_user` in `realtime.py`).

## Client → server messages

| Type | Example | Reply |
|---|---|---|
| `subscribe` | `{"type": "subscribe", "channel": "draft:4"}` | `subscribed`, or `error` |
| `unsubscribe` | `{"type": "unsubscribe", "channel": "draft:4"}` | `unsubscribed` (`reason: "client"`) |
| `ping` | `{"type": "ping"}` | `{"type": "pong"}` |

## Server → client messages

Every channel event carries the `channel` it was delivered on.

| Type | Example |
|---|---|
| `ready` | `{"type": "ready", "user": {"id": 3, "display_name": "Omar", "role": "student"}}` |
| `subscribed` | `{"type": "subscribed", "channel": "feed"}` |
| `unsubscribed` | `{"type": "unsubscribed", "channel": "draft:4", "reason": "access_revoked"}` — `reason` is `client` or `access_revoked` |
| `pong` | `{"type": "pong"}` |
| `post.created` | `{"type": "post.created", "channel": "feed", "post": {"id": 12, "author": {...}, "group": null, "visibility": "campus", "content_html": "<p>Hi</p>", "status": "published", "created_at": "2026-11-29T10:00:00Z", "comment_count": 0}}` — same shape as `GET /posts/{id}` |
| `post.hidden` | `{"type": "post.hidden", "channel": "feed", "post_id": 12}` — remove it from the screen |
| `post.restored` | `{"type": "post.restored", "channel": "feed", "post": {...}}` — appeal restored it |
| `comment.created` | `{"type": "comment.created", "channel": "post:12", "comment": {"id": 40, "post_id": 12, "author": {...}, "content": "Thursday works", "created_at": "..."}}` |
| `draft.presence` | `{"type": "draft.presence", "channel": "draft:4", "draft_id": 4, "viewers": ["Aro", "Salama"]}` — sent on every join/leave |
| `draft.updated` | `{"type": "draft.updated", "channel": "draft:4", "draft": {"id": 4, "group_id": 1, "title": "...", "content_html": "...", "version": 8, "editor": {...}, "published_post_id": null, "updated_at": "..."}}` — same shape as `GET /drafts/{id}` |
| `draft.published` | `{"type": "draft.published", "channel": "draft:4", "draft_id": 4, "post_id": 31}` |
| `report.created` | `{"type": "report.created", "channel": "moderation", "report": {"id": 5, "post_id": 12, "reason": "Spam link", "created_at": "..."}}` |
| `error` | see below |

## Errors and closing

WebSocket errors use the same `detail` + `code` pair as the REST API, plus `type: "error"`
and, when relevant, the `channel`:

```json
{"type": "error", "code": "forbidden_channel", "channel": "draft:4",
 "detail": "You are not allowed to join this channel"}
```

| `code` | When | Connection |
|---|---|---|
| `invalid_token` | bad or missing token at connect | closed with **4401** |
| `forbidden_channel` | subscribing to a channel you may not join | stays open; only that channel is refused |
| `unknown_channel` | channel name does not exist | stays open |
| `bad_message` | message is not JSON or has no `type` | stays open |
| `unknown_type` | unsupported `type` | stays open |

The server closes a socket only for `invalid_token`. A send to a socket that has gone away
removes it from the hub silently.

### REST error format (for comparison)

422 errors from request validation (wrong types, missing fields, length limits declared on
the model) use FastAPI's standard shape (`{"detail": [{"type", "loc", "msg", "input"}]}`).
Every other REST error — including the business-rule 422s `invalid_length` (post text after
cleaning) and `too_few_comments` — is `{"detail": "<message>", "code": "<code>"}`, and a stale
draft save adds `current` (the latest draft). All codes are listed per endpoint in `docs/openapi.json`.

## The three situations from the brief

### 1. Users acting at the same time
Draft saves carry the `version` they were based on (`PUT /drafts/{id}`). The server runs one
conditional `UPDATE … WHERE version = :v`; the first save wins and broadcasts
`draft.updated`, the second gets **409 `version_conflict`** with the current draft in
`current`. The editor shows both versions; the officer merges and saves on the new version.
Two officers pressing *Publish* together create exactly one post; the other gets
409 `already_published`. Test: `test_two_officers_see_presence_edits_and_conflict`,
`test_stale_save_gets_409_with_current_draft`, `test_publish_once`.

### 2. A connection that drops and reconnects
The client (`frontend/src/realtime/socket.ts`) reconnects with exponential backoff
(1 s, 2 s, 4 s … max 15 s), re-sends its `subscribe` messages, then refetches the data
on screen over REST, because events sent while it was offline are not replayed. The UI shows
"Reconnecting…" meanwhile. Test: `test_reconnect_resubscribes_and_rest_shows_missed_changes`.

### 3. A user who is not allowed to join a channel
`subscribe` is refused with `forbidden_channel`; the socket stays open for other channels.
If access is lost later, the next check removes the channel and sends `unsubscribed`
(`access_revoked`), and no further messages are delivered. Tests:
`test_non_officer_refused_draft_channel_but_stays_connected`,
`test_officer_removed_while_connected_stops_receiving`,
`test_member_who_leaves_stops_getting_group_posts`, `test_group_post_not_pushed_to_non_member`.

## Limits
- One backend process holds all connections in memory (`Hub`). Running several processes
  would need a shared broker such as Redis pub/sub; not needed for the course deployment.
- Events missed while offline are not replayed; the client refetches instead.
