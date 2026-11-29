# CampusConnect — frontend

React 19 + TypeScript single-page app, built with Vite. Owner: Omar.

## Run

```bash
npm install
npm run dev          # http://localhost:5173 — expects the backend on http://localhost:8000
```

If the backend runs elsewhere, copy `.env.example` to `.env` and set `VITE_API_URL`.
Only public values go in `.env`: everything prefixed `VITE_` ends up in browser code.

## Quality checks

```bash
npm run lint          # ESLint (TypeScript + React hooks rules)
npm run format:check  # Prettier (npm run format to fix)
npm run typecheck     # tsc, strict mode
npm run build         # production build into dist/
```

## How the code is organized

| Path                                                               | What lives there                                                                                               |
| ------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------- |
| `src/api/client.ts`                                                | `fetch` wrapper: adds the bearer token, turns error bodies into `ApiError` with the backend's `code`           |
| `src/api/types.ts`                                                 | Response types matching `docs/openapi.json`                                                                    |
| `src/auth/AuthContext.tsx`                                         | Sign-in/registration, current user and memberships, session restore after reload                               |
| `src/realtime/socket.ts`                                           | WebSocket client: token in query string, backoff reconnect, re-subscribe, ping (protocol: `docs/websocket.md`) |
| `src/realtime/hooks.ts`                                            | `useChannel`, `useRefetchOnReconnect`, `useConnectionStatus`                                                   |
| `src/components/RichTextEditor.tsx`                                | TipTap editor and toolbar (headings, bold, italic, lists, quote, http/https/mailto links)                      |
| `src/components/RichText.tsx`                                      | Safe display of stored HTML (DOMPurify allow-list on top of the backend's nh3 cleaning)                        |
| `src/components/PostCard.tsx`, `CommentsPanel.tsx`, `Composer.tsx` | Feed items, live comments, new-post form with audience picker                                                  |
| `src/components/SummaryPanel.tsx`                                  | AI thread summary, source highlighting, "flag as wrong"                                                        |
| `src/pages/FeedPage.tsx`                                           | Feed with live `post.created` / `post.hidden` / `post.restored`                                                |
| `src/pages/GroupsPage.tsx`                                         | Join/leave/create groups, officers, Student Affairs verification                                               |
| `src/pages/DraftsPage.tsx`, `DraftEditorPage.tsx`                  | Shared drafts: presence, live updates, 409 conflict view and merge, publish                                    |
| `src/pages/ModerationPage.tsx`                                     | Live report queue, appeals (moderators); decisions about my posts and appealing (everyone)                     |

## Where each feature lives

- **Sign-in:** `LoginPage.tsx` → `AuthContext.tsx`. The token is kept in `sessionStorage` (per tab, gone when the tab closes).
- **Audience control:** picker in `Composer.tsx`. The UI only offers your groups; the backend enforces the rule.
- **Live updates:** every page that shows live data calls `useChannel(...)` and refetches over REST after a reconnect.
- **Concurrent edits:** `DraftEditorPage.tsx` sends the loaded `version`. On 409 it shows _their_ and _your_ version side by side.
- **Access refused:** buttons a user may not use are hidden. When the backend still answers 403/404 (for example, when a URL is typed by hand), the page shows the server's message.
- **AI failures:** `SummaryPanel.tsx` shows the backend's message for timeouts, outages, unusable answers and AI being switched off.
