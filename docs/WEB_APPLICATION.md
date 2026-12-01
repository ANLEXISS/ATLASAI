# Local web application

## User flow

Atlas provides a small React application for text conversation. Start the local
model endpoint first, then run `atlas-web --open`. Both services bind to the
local machine; no account or cloud frontend is required.

The interface can choose routing automatically or force `general`, `code`, or
`math`. Each response shows the selected domain. Code is rendered in fenced
blocks with a copy action. The history drawer creates, restores, and deletes
local conversations. Clearing the conversation removes its persisted JSON file.
Useful/not-useful feedback is attached to a specific assistant message.

## Runtime architecture

The static Vite build is served by FastAPI from `web/dist`. React talks only to
the same-origin `/api` routes. `atlas/chat.py` contains the UI-independent chat
workflow, so the terminal, desktop runtime, tests, and web adapter share model
routing, profile handling, tools, memory, and confirmation rules.

```mermaid
flowchart LR
    B[React in local browser] -->|same-origin JSON| API[FastAPI on 127.0.0.1:8765]
    API --> P[Persistent JSON conversations]
    P --> S[Bounded active context]
    S --> C[ChatEngine]
    C --> R[Deterministic domain router]
    C --> T[Validated tool registry]
    R --> L[llama.cpp on 127.0.0.1:8080]
    T --> G[Optional Google APIs]
```

## API

- `GET /api/status` reports local model readiness and enabled capabilities.
- `POST /api/chat` accepts a message, optional session identifier, and domain.
- `POST /api/confirm` approves or cancels one pending mutating tool action.
- `GET /api/conversations` lists local chats; `GET /api/conversations/{id}`
  restores one; `POST /api/conversations` creates an empty one.
- `POST /api/conversations/{id}/feedback` records explicit message feedback.
- `POST /api/fine-tuning/prepare` exports only reviewed training examples.
- `POST /api/shutdown` requires explicit confirmation, stops the fixed Atlas
  model container, then terminates the local web process.
- `DELETE /api/sessions/{id}` erases a conversation.
- `GET /api/docs` exposes the generated OpenAPI documentation locally.

Unknown JSON fields are rejected. Messages are limited to 12,000 characters.
The process keeps at most 100 active contexts, applies expiry and compaction to
the context sent to the model, and serializes concurrent operations within one
session. Persistent history is not subject to that process limit.

## Development

Install the Python `web` extra and the frontend dependencies. During frontend
development, Vite runs on port 5173 and proxies `/api` to FastAPI. The API allows
only the two local Vite development origins. Build artifacts are deliberately
ignored and must be regenerated with `npm run build` for a release or local
checkout.

This is a single-user local interface, not a hardened multi-user service. Do not
publish either port through a router, reverse proxy, or container host without
adding authentication, CSRF review, TLS, rate limits, and a new threat model.
