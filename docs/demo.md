# Live Demonstration Script (oral examination)

> Owner: Aro. Each member presents the part they own (see the ownership table in
> `summary.pdf`). Steps are numbered so `requirements-status.md` can point to them.

## Before the exam
1. Fresh clone, follow the root README: backend running on :8000, frontend on :5173.
2. `python -m scripts.seed --reset` so the data matches this script.
3. Optional AI: start Ollama (`ollama serve`, model `qwen2.5:3b`) or LM Studio and set
   `LLM_BASE_URL` / `LLM_MODEL` in `backend/.env`.
4. Two browser windows side by side: a normal window (**A**) and a private window (**B**) —
   separate sessions.

## Demo 1 — Identity (Makar)
- B: *Create an account* with `test@gmail.com` → "Only @mbzuai.ac.ae accounts can join".
- B: sign in as `noor@mbzuai.ac.ae` / `campus123`. A: sign in as `salama@…`.
- Explain: bcrypt hash in `users.password_hash`, JWT in `Authorization` header and `?token=` on the WebSocket (ADR-05).

## Demo 2 — Rich text and live feed (Salama, Omar)
- A (Salama): write a post with a heading, **bold**, a bullet list and a link; *Everyone on campus*; Post.
- B (Noor) sees it appear **without reloading** (`post.created` on the `feed` channel).
- B: reload — formatting is still there (stored as nh3-cleaned HTML, ADR-06).
- Optional: curl a post containing `<script>` and `onerror=` → stored without them.

## Demo 3 — Communities and audience control, one access refusal (Salama)
- A: post to *Only Robotics Club*. Noor (B) does not get it, live or after reload.
- **Access refused** — Noor fetches that post directly:
  `curl -H "Authorization: Bearer <noor token>" localhost:8000/posts/<id>` → `404 not_found`;
  `GET /posts?group_id=1` → `403 not_group_member`.
- Groups page: Noor joins Robotics Club → the group post is now visible; leaves → gone again.
- Sign in as `hessa@` (Student Affairs) → *Verify group* on Chess Society → ✓ badge.

## Demo 4 — Real-time collaboration (Omar)
- A: `salama@`, B: `aro@` — both open *Drafts → Build night announcement*.
- Both see "Editing now: Aro, Salama" (presence).
- Salama edits and saves → Aro's editor updates live.
- Both type; Salama saves first; Aro sees "Salama saved version N…", saves → **409**, side-by-side
  view → *Keep mine and merge* → save → Salama receives the merged version.
- *Publish to group* → the post appears in the feed of Robotics Club members.
- Refused channel: Noor opens `/drafts/1` → "Draft not found"; her socket gets `forbidden_channel`.

## Demo 5 — AI summary (Aro)
- Open *Robotics build night* (24 comments) → *Comments* → *Summarise thread*.
- Each point has *sources (n)*: click → the cited comments are highlighted.
- Explain checks: only this thread's visible comments (id, name, text) are sent; points citing
  unknown ids are dropped; nothing is stored if no point survives (ADR-02).
- Failure: stop the model server → *Summarise* → "The AI model is not reachable right now…";
  the rest of the app keeps working. *Flag as wrong* records a flag.

## Demo 6 — Moderation and appeals (Salama)
- Noor reports a post → `makar@` (Moderation page) sees it appear live → *Hide post*.
- The author sees the decision under *Moderation → Decisions about my posts* → *Appeal*.
- Makar cannot decide his own case ("another moderator must decide"); `layla@` restores it → the post is back in the feed.

## Demo 7 — Reconnect (Omar)
- Stop the backend (Ctrl+C) → the top bar shows "● Reconnecting…".
- Start it again → "● Live"; data is refetched, live updates continue.

## Performance check
`python -m scripts.perf_check` (backend running, demo data), development laptop, 2026-11-29:

| Concurrent clients | Requests | Median | p95 |
|---|---|---|---|
| 1 | 200 | 4 ms | 5 ms |
| 20 | 200 | 100 ms | 138 ms |

Below the NFR-1 target of 500 ms at this load; the 200-user target was not tested (see
`requirements-status.md`).

## Automated checks to show if asked
`cd backend && pytest` (all tests, including access rules, WebSocket and the AI feature with a
fake model), `ruff check .`, `cd frontend && npm run lint`.
