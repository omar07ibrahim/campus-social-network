# CampusConnect — Assignment 2 video: voiceover script

~4 minutes at a calm pace (~560 words). Read the **bold "SAY"** lines; the "SCREEN" lines are
what I'll show while that segment plays. Pause 1–2 seconds between segments. That makes it
easy to cut the audio and line it up with the slides.

---

### 1. Intro (≈20 s)
SCREEN: title slide "CampusConnect: Assignment 2, full release" + team names

**SAY:** Hi, we're team CampusConnect: Salama, Aro, Makar and Omar. In Assignment 1 we showed a
proof of concept. Now we've built the first real release of our social network for the
MBZUAI community.

### 2. Then vs now (≈35 s)
SCREEN: two-column slide "POC (A1)" vs "Release (A2)"

**SAY:** Here's how it compares. The proof of concept was one page in plain HTML. It had one
endpoint, no sign-in, and posts kept in memory, so they were gone after a restart. Now we
have a React app with rich text, a FastAPI backend with a SQLite database, sign-in with
hashed passwords, groups with audience control, live updates over WebSockets, real-time
co-editing of drafts, moderation with appeals, and AI thread summaries.

### 3. Sign-in and rich text (≈35 s)
SCREEN: login page → error for a gmail address → feed → writing a post with a heading, bold, list, link

**SAY:** Only university emails can join. A Gmail address is refused. Passwords are stored
only as bcrypt hashes. Here Salama writes a post in the TipTap editor with a heading, bold
text, a list and a link. The backend cleans the HTML with an allow-list sanitizer, so the
formatting survives a reload but scripts never reach another user's browser.

### 4. Live feed and access control (≈40 s)
SCREEN: two windows side by side → post appears live for Noor → group-only post does not → curl returns 404 / 403

**SAY:** In the second window, Noor sees the post appear without reloading. Now Salama posts
only to the Robotics Club. Noor isn't a member, so she doesn't see it, either live or after a
reload. Even if she asks the API directly with curl, the backend answers 404, so it doesn't
even reveal that the post exists. Every request is checked on the backend, not just in the
interface.

### 5. Real-time collaboration (≈45 s)
SCREEN: Drafts → both users in "Build night announcement" → presence → save → 409 conflict → merge → publish

**SAY:** Group officers co-write announcements. Both see who's editing right now. When Salama
saves, Aro's editor updates live. If they both edit at the same time, the second save is
based on an old version, so the server refuses it with a conflict. Aro sees both versions side
by side and merges them. If the connection drops, the app shows "Reconnecting" and catches up
automatically. A user without access is refused when they try to join the channel.

### 6. AI summaries (≈40 s)
SCREEN: thread with 24 comments → "Summarise thread" → points with sources → click highlights comments → model stopped → clear error

**SAY:** Long threads can be summarised by AI. Only the backend calls the model, and it sends
only comments the user is allowed to see. Each point links to the comments it came from. We
check the output, and points citing unknown comments are dropped. The model, URL and key come
from environment variables, so any OpenAI-compatible model works. If the model is slow or
down, there's a timeout and a clear message, and the rest of the app keeps working.

### 7. Moderation (≈25 s)
SCREEN: report a post → moderator sees it live → hide → author appeals → second moderator restores

**SAY:** Users can report posts. A moderator sees the report live and can hide the post. The
author can appeal, and a different moderator has to decide the appeal.

### 8. Quality and docs (≈30 s)
SCREEN: terminal running pytest (all green) → docs/ folder: openapi.json, websocket.md, ADRs, requirements-status.md, summary.pdf

**SAY:** We have eighty-four backend tests covering access rules, WebSockets, and the AI
feature with a fake model. They run with one command. Ruff, ESLint and Prettier run in CI.
Every endpoint is in the exported OpenAPI spec, the WebSocket protocol is documented, and
every change from Assignment 1 has a reason and a decision record.

### 9. Outro (≈10 s)
SCREEN: GitHub repo + README

**SAY:** Setup instructions are in the README on GitHub. Thank you!
