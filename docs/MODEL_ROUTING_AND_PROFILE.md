# Model routing and user profile

## Architecture decision

Atlas uses a small mixture of local specialists instead of one larger resident
model. A deterministic Python classifier selects `general`, `code`, or `math`,
reports a confidence and reason, and falls back to general below the configured
threshold. `/general`, `/code`, and `/math` provide explicit overrides. This
choice is inspectable, does not consume inference tokens, and cannot select an
arbitrary model supplied by the user.

The general role is the only role that receives the tool catalog. Code and math
roles always receive an empty catalog. The optional 0.6B profile role receives
neither tools nor raw tool access; it can only rewrite a completed ordinary
answer. If this pass fails, Atlas returns the original answer.

```mermaid
flowchart TD
    U[User request] --> R[Rule-based domain classifier]
    R -->|general| G[Qwen2.5 Instruct 3B]
    R -->|programming| C[Qwen2.5 Coder 1.5B]
    R -->|mathematics| C
    G -->|ordinary prose| P[Qwen3 0.6B profile adapter]
    G -->|tool proposal| T[Validated tool boundary]
    C --> O[Final output]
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
contract. Atlas does not infer or mutate these personal facts automatically.
Explicit answer feedback is stored separately and may be exported for reviewed
model improvement.

## Runtime and memory behavior

The adaptive launcher uses llama.cpp router mode with model presets,
`--models-max 1`, and least-recently-used unloading. The NVIDIA profile also
requests a 1 GiB device-memory margin. CPU and NVIDIA expose the same loopback
API and model aliases.

Role switches trade memory for latency: only one model remains loaded, but a
different specialist can take time to download on first use and reload later.
The single-model suite remains available for lower storage use or compatibility.

Qwen2.5-Instruct 3B serves general requests and mathematics; Qwen2.5-Coder 1.5B
serves programming. A dedicated Qwen2.5-Math 1.5B quantization was exercised but
produced unreliable French responses on this workstation. The dedicated alias
was therefore removed from the default suite rather than advertising a
lower-quality fourth role. Existing downloaded weights may remain harmlessly in
llama.cpp's persistent cache.

## Safety against output corruption

The profile adapter is used only for general prose. Atlas skips it for
mathematics, programming, and answers containing fenced code. Specialist prompts
still receive the bounded profile so their explanations can match the requested
level without a second rewrite pass. For general prose, the rewritten answer is
accepted only if all explicit URLs, numbers, units, warning markers, and code
boundaries remain intact. Otherwise Atlas returns the original answer.

## Conversation context

The selected conversation is persisted locally and its bounded recent context
is sent on every turn, because phrases such as “son œuvre” cannot be recognized
reliably by a keyword filter. The active context has turn, character, and time
limits. Old entries are reduced to short deterministic excerpts rather than
summarized by another model. A selected chat can be restored after restart or
deleted explicitly. History and compacted excerpts are untrusted model context.

See `MEMORY_AND_MODEL_IMPROVEMENT.md` for the JSON format, feedback policy, and
explicit LoRA dataset/training boundary.

The 60-case routing corpus passes automatically. Live model quality,
first-download behavior, VRAM/RAM peaks, latency, and semantic preservation
beyond the deterministic fidelity checks remain live-evaluation requirements.
