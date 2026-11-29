# C4 — System Context (as built)

> Owner: Omar.

```mermaid
C4Context
    title CampusConnect — System Context (Assignment 2)

    Person(student, "Student", "Posts, comments, joins groups, asks for thread summaries, appeals")
    Person(officer, "Group officer", "Co-edits shared drafts and publishes for the group")
    Person(moderator, "Campus moderator", "Handles reports, hides posts, decides appeals")
    Person(affairs, "Student Affairs", "Verifies official groups")

    System(cc, "CampusConnect", "Campus social network: feed, groups, shared drafts, moderation, AI thread summaries")
    System_Ext(llm, "LLM provider", "OpenAI-compatible chat API (LM Studio or hosted). Optional")

    Rel(student, cc, "Uses", "Browser: HTTP + WebSocket")
    Rel(officer, cc, "Co-edits drafts", "Browser: HTTP + WebSocket")
    Rel(moderator, cc, "Moderates", "Browser: HTTP + WebSocket")
    Rel(affairs, cc, "Verifies groups", "Browser: HTTP")
    Rel(cc, llm, "Summarise visible comments", "HTTPS, from the backend only")
```

The university identity provider from Assignment 1 is no longer an external system: accounts
are university emails with passwords stored as bcrypt hashes inside CampusConnect (ADR-05).
