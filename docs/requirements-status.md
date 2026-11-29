# Requirements Status and Traceability

> Owner: Salama. Status of every Assignment 1 requirement and user story on the submitted
> commit. **Evidence** points to a backend test (`backend/tests/<file>::<test>`, run with
> `pytest`) or a step of the live demonstration (`docs/demo.md`, "Demo N").
> Requirement texts: `docs/assignment-1/requirements/`.

Legend: ✅ implemented · 🟡 partly implemented · ❌ dropped / moved to a later release

## Functional requirements

| ID | Requirement (short) | Status | Evidence / reason |
|---|---|---|---|
| FR-11 | Sign-in only with a university email | ✅ | `test_auth.py::test_register_rejects_non_university_email`, `::test_password_is_stored_only_as_hash`; Demo 1. Changed from university SSO to email + password (ADR-05) |
| FR-12 | Join/leave groups, officers appointed | ✅ | `test_groups.py::test_join_and_leave`, `::test_officer_appoints_officer`, `test_access.py::test_leaving_group_removes_access`; Demo 3 |
| FR-9 | Student Affairs verifies groups | ✅ | `test_groups.py::test_student_affairs_verifies`, `test_access.py::test_student_cannot_verify_group`; Demo 3 (Hessa) |
| FR-1 | Create a rich-text post, 1–1000 visible characters | ✅ | `test_posts.py::test_formatting_survives_save_and_reload`, `::test_scripts_and_handlers_are_removed`, `::test_too_long_text_is_rejected`; Demo 2 |
| FR-2 | Feed, newest first | ✅ | `test_posts.py::test_create_and_list_campus_post`; Demo 2. API pages with `before_id`; the UI shows the latest 50 (no "load more") |
| FR-7 | Officers co-edit and hand off drafts, stale saves refused | ✅ | `test_drafts.py::test_stale_save_gets_409_with_current_draft`, `::test_publish_once`, `test_websocket.py::test_two_officers_see_presence_edits_and_conflict`; Demo 4 |
| FR-13 | New posts/comments appear without reload | ✅ | `test_websocket.py::test_new_post_reaches_other_session_live`, `::test_comment_reaches_post_channel`; Demo 2 |
| FR-4 | Campus-wide or group-only audience, everywhere | ✅ | `test_access.py` (feed, direct link, comments, group feed, live events); `test_websocket.py::test_group_post_not_pushed_to_non_member`; Demo 3 |
| FR-3 | Comment on visible posts | ✅ | `test_posts.py::test_comments_oldest_first_and_counted`, `::test_empty_comment_rejected` |
| FR-10 | Report a post once | ✅ | `test_moderation.py::test_report_once`; Demo 6 |
| FR-5 | Moderator hides a post, content and decision kept | ✅ | `test_moderation.py::test_moderator_sees_report_and_hides`; Demo 6 |
| FR-6 | Officer removes posts in own group only | ✅ | `test_moderation.py::test_officer_can_hide_in_own_group_only`. "Remove" is the same hide action (kept for appeal) |
| FR-14 | One appeal, decided by a different moderator | 🟡 | `test_moderation.py::test_second_moderator_restores_post`, `::test_same_moderator_cannot_decide_appeal`, `::test_database_rejects_same_moderator_even_if_code_forgets`; Demo 6. **Not built:** escalation to Student Affairs when no second moderator exists (R6) — two moderators exist in the demo data |
| FR-8 | Summary of threads with ≥ 20 comments, from visible comments only | ✅ | `test_ai_summary.py::test_summary_is_checked_stored_and_cited`, `::test_model_receives_only_this_threads_visible_data`, `::test_outsider_cannot_summarise_group_post_and_model_is_not_called`; Demo 5. Threshold configurable (`SUMMARY_MIN_COMMENTS`) |
| FR-15 | Each point links to its comments; users flag wrong summaries | ✅ | `test_ai_summary.py::test_points_citing_unknown_comments_are_dropped`, `::test_flag_summary_once`; Demo 5 |

## Non-functional requirements

| ID | Target (short) | Status | Evidence / reason |
|---|---|---|---|
| NFR-1 | p95 feed < 500 ms at 200 concurrent users | 🟡 | Not load-tested at 200 users. Measured locally with the demo data: see "Measurements" below. SQLite (ADR-03) is the limit at higher load |
| NFR-2 | 5,000 accounts, 200 groups | 🟡 | Schema and indexed queries support it; not tested at that size (demo data only) |
| NFR-3 | 99% uptime 08:00–22:00 | ❌ | Product runs locally (hosting is optional in A2); no uptime monitoring |
| NFR-4 | Live events within 2 s | ✅ | `test_websocket.py` (events delivered immediately in-process); in the browser test every live check passed within its 5 s limit, observed under 1 s |
| NFR-5 | Moderation decisions never half-written | ✅ | Post update, record and audit row in one transaction (`routers/moderation.py`); DB constraints `test_moderation.py::test_database_rejects_same_moderator_even_if_code_forgets`. The planned "kill mid-request" test was not written |
| NFR-6 | WCAG 2.1 AA on core screens | 🟡 | Labelled controls, keyboard-usable toolbar (`aria-pressed`), live regions for status. No axe-core audit run |
| NFR-7 | Unauthenticated/unauthorised writes rejected; no secrets in repo/browser | 🟡 | `test_access.py::test_every_protected_endpoint_requires_token` and the 403/404 tests; secrets only in `.env` (ignored), LLM key used only by the backend. CI secret scanning (gitleaks) not set up |
| NFR-8 | No silent draft overwrite | ✅ | `test_drafts.py::test_stale_save_gets_409_with_current_draft`; Demo 4 |
| NFR-9 | RPO 15 min / RTO 4 h | ❌ | SQLite has no point-in-time recovery; backup = copy `campusconnect.db` (ADR-03) |
| NFR-10 | No group-post leaks; minimal LLM data; deletion on request | 🟡 | Leaks: `test_access.py`, `test_websocket.py::test_member_who_leaves_stops_getting_group_posts`. LLM data: `test_ai_summary.py::test_model_receives_only_this_threads_visible_data`. **Account deletion not built** |
| NFR-11 | 4 of 5 new users post + comment in < 2 min | ❌ | Hallway test not done; moved to the next release |
| NFR-12 | Privileged actions in an append-only audit log | ✅ | `audit_events` rows for hide, appeal, appeal decision, role change, verification; no API updates or deletes them; `test_moderation.py::test_moderator_sees_report_and_hides` |

## User stories

| Story | Status | Evidence / reason |
|---|---|---|
| US-1 Sign in and create a post | ✅ | `test_auth.py`, `test_posts.py`; Demo 1–2 |
| US-2 View the feed | ✅ | `test_posts.py::test_create_and_list_campus_post`; Demo 2. "20 per page": API yes, UI shows 50 at once |
| US-3 Report and hide a harmful post | ✅ | `test_moderation.py`, `test_websocket.py::test_report_reaches_moderators_only`; Demo 6 |
| US-4 Officer removes a post in their group | ✅ | `test_moderation.py::test_officer_can_hide_in_own_group_only` |
| US-5 Comment and see replies live, reconnect | ✅ | `test_websocket.py::test_comment_reaches_post_channel`, `::test_reconnect_resubscribes_and_rest_shows_missed_changes`; Demo 2, Demo 7 |
| US-6 Choose who sees my post | ✅ | `test_access.py`; Demo 3 |
| US-7 Student Affairs verifies a group | ✅ | `test_groups.py::test_student_affairs_verifies`; Demo 3 |
| US-8 Two officers prepare an announcement | ✅ | `test_websocket.py::test_two_officers_see_presence_edits_and_conflict`, `test_drafts.py::test_publish_once`; Demo 4 |
| US-9 Summarise a thread and check it | 🟡 | `test_ai_summary.py` (all); Demo 5. Differences: the *Summarise* button is shown on every thread and the server explains when there are too few comments; the default timeout is 20 s, not 10 s, because local models are slower |
| US-10 Appeal a moderation decision | ✅ | `test_moderation.py::test_only_author_can_appeal_and_only_once`, `::test_second_moderator_restores_post`; Demo 6 |

## Measurements
Local check of NFR-1 with the demo database, 200 sequential `GET /posts` requests from one
client on the development laptop: see the numbers recorded in `docs/demo.md` → "Performance
check". This is evidence for single-user latency only, not for the 200-user target.

## Known defects and limitations
1. **Tokens cannot be revoked** before they expire (8 h); signing out only deletes the browser copy (ADR-05).
2. **No email verification:** anyone who types an `@mbzuai.ac.ae` address can register it.
3. **No rate limiting** (A1 planned 429 for flooding) — dropped for this release.
4. **One backend process:** the WebSocket hub is in memory; several processes would need Redis pub/sub.
5. **Missed live events are not replayed;** clients refetch over REST after reconnecting.
6. **Moderators can open any group-only post** (needed to act on reports) — a deliberate privacy trade-off (ADR-01).
7. **No database migrations:** schema changes require `python -m scripts.seed --reset`.
8. **AI citations can be too broad:** with a small local model (`qwen2.5:3b`) every summary was
   accepted after we switched to structured output, but some points cite more comments than they
   use. The check proves cited comments exist, not that each one supports the point (ADR-02).
9. **Feed pagination** exists in the API only; the UI loads the newest 50 posts.
10. The rich-text editor logs a harmless TipTap console warning ("TextSelection endpoint not
    pointing into a node with inline content") when its content is replaced programmatically.
