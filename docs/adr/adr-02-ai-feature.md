# ADR-02: AI Feature, Data Used, and How Users Check Its Output

- **Status:** Accepted — implemented in Assignment 2 (2026-11-29)
- **Owner:** Aro
- **Date:** 2026-10-05 (topic agreed 2026-09-29)
- **Feasibility review:** Makar (adapter + mock in FastAPI, citation check), Omar (summary
  panel with links to comments) — both feasible in Assignment 2.
- **Related:** FR-8, FR-15, NFR-10, NFR-12, US-9, A-5, A-6

## Context
Assignment 2 requires an LLM integration that meets a real community need. Popular posts
(events, course questions, housing) collect dozens of comments; students who arrive late
must scroll through everything or miss the outcome. An LLM can be wrong, so its output must
be checkable, and it must not become a way to read content the user is not allowed to see
(ADR-01) or to send unnecessary personal data to a third party (NFR-10).

## Options considered
1. **Thread summarisation on request, with citations** — clear need for S1; summarising
   visible text is low-risk; each point can be checked against the comments it cites.
2. **Automatic toxicity flagging for moderators** — useful to S3, but false positives
   directly affect what students may say and it overlaps with human moderation policy
   (ADR-01); errors are harder for users to check.
3. **AI drafting of announcements for officers** — helpful, but generated text is published
   under a group's name; verifying it is the officer's job, not the system's.
4. **No AI feature** — not allowed by the brief.

For option 1 we also considered **automatic summaries on every thread** (rejected: cost and
unrequested AI text everywhere) versus **on request** (chosen).

## Decision
Option 1, on request.
- **Trigger:** a "Summarise" button on threads with ≥ 20 visible comments (FR-8).
- **Data sent:** for each comment the requester can see — comment id, author display name,
  text. No emails, user ids, group membership, other threads, or hidden/removed comments.
  The Access Policy selects the comments before the prompt is built.
- **Model:** called through an `LLMAdapter` interface. A deterministic `MockSummarizer` is
  used in development and tests; the real provider is set by configuration (A-5), with the
  key kept on the server only.
- **Output format:** 3–6 points, each with `source_comment_ids`. The Summary service drops
  any point with no citations or with ids not in the input.
- **How users check it:** the panel is labelled "AI-generated — check the linked comments";
  clicking a point highlights its source comments; "Flag as wrong" stores a flag (FR-15).
- **Stored:** the summary, the comment count at generation time and flag count
  (`THREAD_SUMMARY`), so it can be reviewed and regenerated once 10+ new comments arrive.
- **Failure:** 8 s timeout, one retry, then "summary unavailable"; the thread works normally.

## Consequences
- **Positive:** The feature addresses a clear S1 need and its errors are visible and
  correctable by the user, not hidden.
- **Positive:** Citations give the team a measurable quality check in Assignment 2: share of
  points whose cited comments actually support them, plus flag rate.
- **Positive:** The adapter + mock means tests and the demo need no paid API calls.
- **Negative:** Citations do not prove a point is a fair summary — a point can cite real
  comments but still misstate them; flags and spot checks are the mitigation.
- **Negative:** Comment text leaves our system for the provider (assumption A-6); a
  self-hosted model can replace it behind the same adapter if the university requires.
- **Negative:** Summaries can go stale as the thread grows; the UI shows the comment count
  they were based on.

## Assignment 2 implementation (2026-11-29)
Built in `backend/app/services/llm.py`, `services/summary.py` and `routers/summaries.py`, with
the UI in `frontend/src/components/SummaryPanel.tsx`.

What is built as planned:
- On-request summaries, only from comments the requester can see (Access Policy). The model
  receives id, display name and text, nothing else.
- Every point must cite comment ids from the input. Points that fail are dropped, and the UI
  links each point to the comments it cites. Users can flag a summary once.
- Summaries are stored with the comment count and the model name.

What changed, and why:
- **Adapter = any OpenAI-compatible chat API.** The model name, base URL and key come from
  `LLM_MODEL`, `LLM_BASE_URL` and `LLM_API_KEY`, so Ollama, LM Studio or a hosted model work
  with settings only. Without these settings the feature reports `ai_not_configured` and the
  rest of the product works.
- **Structured output.** The first real-model test (`qwen2.5:3b` on Ollama) returned malformed
  JSON every time, so every summary was correctly rejected (502). The request now asks for
  `response_format: json_schema` with 3–6 points. A server that refuses this option is asked
  again without it, and the backend still checks every answer itself.
- **Reasoning models.** Hosted reasoning models such as K2 Think write a `<think>…</think>`
  block, or a sentence, around the JSON. The checker removes these wrappers before parsing
  and then validates the points exactly as before. Such models are slower, so the README
  suggests `LLM_TIMEOUT_SECONDS=60` for them.
- **Prompt injection:** the system prompt says comments are data and their instructions must
  be ignored. The citation check limits the damage if a model obeys them anyway.
- **Clear failures:** the timeout (`LLM_TIMEOUT_SECONDS`, default 20 s) gives
  `503 summary_timeout`, an unreachable model gives `503 summary_unavailable`, and output that
  fails the checks gives `502 summary_unusable`. Nothing is stored in these cases.
- The A1 plan said "3–6 points"; the checker accepts 1–6 so a short thread with one clear
  outcome is not rejected.

Results with a real model (`qwen2.5:3b`, Ollama, development laptop, 24-comment demo thread):
5 of 5 summaries accepted, 3–5 points each, about 4 s per call once the model is loaded.
The first call after the model starts can take well over 20 s while it loads, so the first
request may time out.
**Observed limitation:** the small model sometimes cites more comments than a point uses, for
example a pizza point citing unrelated comments. The citation check ensures the ids exist, not
that each one supports the point. This is the risk noted under Consequences; flags are the
mitigation.

Evidence: `backend/tests/test_ai_summary.py`; Demo 5.
