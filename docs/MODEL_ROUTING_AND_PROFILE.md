# Model routing and user profile

## Architecture decision

Atlas uses a small mixture of local specialists instead of one larger resident
model. A deterministic Python classifier selects `general`, `code`, or `math`.
This choice is inspectable, does not consume inference tokens, and cannot select
an arbitrary model supplied by the user.

The general role is the only role that receives the tool catalog. Code and math
roles always receive an empty catalog. The optional 0.6B profile role receives
neither tools nor raw tool access; it can only rewrite a completed ordinary
answer. If this pass fails, Atlas returns the original answer.

```mermaid
flowchart TD
    U[User request] --> R[Rule-based domain classifier]
    R -->|general| G[Qwen3 1.7B]
    R -->|programming| C[Qwen2.5 Coder 1.5B]
    R -->|mathematics| M[Qwen2.5 Math 1.5B]
    G -->|ordinary prose| P[Qwen3 0.6B profile adapter]
    G -->|tool proposal| T[Validated tool boundary]
    C --> O[Final output]
    M --> O
    P --> O
    T --> G
```

## Local profile schema

The profile is read from `config/user-profile.json`. If it is absent, neutral
defaults are used. Unknown fields, invalid levels, duplicate list items, more
than 12 items per list, instructions longer than 500 characters, and malformed
JSON stop startup with an explicit error.

Supported preferences:

- display name and preferred response language;
- concise, balanced, or detailed response style;
- beginner, intermediate, or advanced technical, math, and programming levels;
- up to 12 programming languages and interests;
- a bounded custom presentation instruction.

These values are preferences, not facts about identity or credentials. They do
not change the tool allowlist, mutation confirmation, endpoint policy, or system
contract. Atlas does not learn or mutate the profile automatically.

## Runtime and memory behavior

The adaptive launcher uses llama.cpp router mode with model presets,
`--models-max 1`, and least-recently-used unloading. The NVIDIA profile also
requests a 1 GiB device-memory margin. CPU and NVIDIA expose the same loopback
API and model aliases.

Role switches trade memory for latency: only one model remains loaded, but a
different specialist can take time to download on first use and reload later.
The single-model suite remains available for lower storage use or compatibility.

## Safety against output corruption

The profile adapter is used only for general prose. Atlas skips it for
mathematics, programming, and answers containing fenced code. Specialist prompts
still receive the bounded profile so their explanations can match the requested
level without a second rewrite pass.

This is implemented and unit-tested as routing logic. Model quality, routing
recall, first-download behavior, VRAM/RAM peaks, latency, and factual preservation
by the profile adapter remain live-evaluation requirements.
