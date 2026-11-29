# ADR-06: Rich-Text Format and Safe Display

- **Status:** Accepted (new in Assignment 2, 2026-11-29)
- **Owner:** Salama
- **Feasibility/review:** Omar (editor), Makar (storage)
- **Related:** FR-1, FR-7, NFR-7, ADR-05

## Context
Posts and drafts are written in a rich-text editor (TipTap). Formatting (headings, lists, bold,
links) must survive saving and reloading, and content written by one user must never run
scripts in another user's browser. The brief allows two approaches: clean stored HTML with an
allow-list sanitizer on the backend, or store the editor's JSON format.

## Options considered
1. **Store TipTap JSON, render with TipTap read-only** — no HTML parsing, but every client must
   use the same editor schema to display it, the API returns an editor-specific format, and
   links inside the JSON still need scheme checks.
2. **Store HTML cleaned on the backend with nh3 (allow-list)** — simple to display anywhere,
   one well-tested Rust sanitizer; the allow-list matches exactly what the toolbar can produce.
3. **Store raw HTML and sanitize only in the browser** — rejected: a request crafted with curl
   would store a script, and any client that forgets to sanitize is exposed.

## Decision
Option 2, plus a second check in the browser.
- On every post/draft save the backend runs `sanitize.clean_html`: allowed tags `p br h1 h2 h3
  strong b em i u s ul ol li blockquote code pre a`; allowed attributes only `href` and `title`
  on links; URL schemes only `http`, `https`, `mailto`; links get
  `rel="noopener noreferrer nofollow"`. Everything else (scripts, event handlers, `style`,
  `iframe`, `img`, `javascript:`/`data:` links) is removed.
- Length limits apply to the visible text after cleaning (1–1000 characters).
- The frontend displays stored HTML through DOMPurify with the same allow-list
  (`RichText.tsx`), as defence in depth in case an old or hand-inserted row was never cleaned.
- Comments stay plain text and are rendered as text.

## Consequences
- **Positive:** Attacks sent directly to the API are neutralised before storage
  (`test_posts.py::test_scripts_and_handlers_are_removed`, `::test_only_http_https_mailto_links_kept`).
- **Positive:** Formatting round-trips (`test_formatting_survives_save_and_reload`).
- **Negative:** Two allow-lists (backend and frontend) must be kept identical; both are short
  and listed in one place each (`sanitize.py`, `RichText.tsx`).
- **Negative:** Images are not supported in posts (stripped); they were already out of scope.
