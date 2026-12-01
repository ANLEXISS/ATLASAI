# Atlas architecture

## Purpose and scope

Atlas is a single-user local assistant with React chat, wake-word, desktop
keyboard, and terminal input. Voice is recorded until local silence detection fires or a hard
duration limit is reached, then Whisper transcribes it locally. Atlas is not
designed as a network daemon, multi-user system, or autonomous agent.

The architecture deliberately separates deterministic decision logic from
hardware and third-party integrations. This allows the core to be tested without
a microphone, display, API credentials, or network connection.

## Runtime flow

```mermaid
flowchart LR
    W[Porcupine wake word] --> A[AtlasApp]
    K[Tk GUI or terminal text] --> A
    B[React browser] --> API[Local FastAPI]
    API --> CE[ChatEngine]
    CE --> D
    A --> R[VAD-bounded audio recording]
    R --> T[Local Whisper transcription]
    T --> I[Intent parser]
    I --> O[Application orchestrator]
    I -->|unknown| D[Deterministic domain router]
    PS[Persistent conversation JSON] --> H[Bounded active context]
    H --> L
    H --> QC
    H --> QM
    D --> L[Qwen3 general]
    D --> QC[Qwen2.5 Coder for code and math]
    L --> G[Validated tool registry]
    L --> P[Qwen3 0.6B profile adapter]
    P --> F[Fidelity guard]
    F --> V
    QC --> V
    G --> GW[Google Workspace APIs]
    O --> C[ICS calendar]
    O --> S[Web and Wikipedia]
    O --> M[SMTP email]
    O --> E[Weather API]
    O --> V[GUI and speech output]
```

## Modules and responsibilities

| Module | Responsibility | Side effects |
| --- | --- | --- |
| `main.py` | Stable executable entry point | None on import |
| `atlas/config.py` | Validate environment-backed settings and resolve paths | Reads environment |
| `atlas/intents.py` | Normalize text and classify commands | None |
| `atlas/app.py` | Coordinate conversations, confirmations, and services | Orchestration only |
| `atlas/chat.py` | UI-independent text chat, memory, routing, and confirmation workflow | Orchestration only |
| `atlas/web_api.py` | Loopback FastAPI adapter and bounded web-session store | Loopback HTTP |
| `web/src/` | React text-chat interface | Same-origin HTTP and browser session storage |
| `atlas/runtime.py` | GUI, microphone, speaker, Whisper, and wake word | Local hardware |
| `atlas/calendar_store.py` | Read/query/write the local ICS calendar | Local file writes |
| `atlas/services.py` | Wikipedia, web search, contacts, and SMTP | Network and contacts file |
| `atlas/weather.py` | Weather API and rain-risk calculation | Network; pure risk function |
| `atlas/llm.py` | Local multi-model protocol, profile adaptation, and strict parsing | Loopback HTTP |
| `atlas/model_routing.py` | Deterministic general/code/math selection | None |
| `atlas/session_memory.py` | Expiring in-memory history and deterministic compaction | Memory only |
| `atlas/conversation_store.py` | Atomically persist chats and explicit feedback | Owner-readable local JSON |
| `atlas/fine_tuning.py` | Export curated feedback and launch an explicit trainer | Local JSONL; optional external command |
| `atlas/fidelity.py` | Reject profile rewrites that alter protected facts | None |
| `atlas/user_profile.py` | Validate bounded local response preferences | Reads one local JSON file |
| `atlas/model_server.py` | Select and launch CPU/NVIDIA llama.cpp profile | Container engine |
| `atlas/evaluation.py` | Offline routing and optional live model evaluation | Optional loopback HTTP/report |
| `atlas/doctor.py` | Read-only installation diagnostics | Local inspection |
| `atlas/setup.py` | Create missing local configuration without overwriting | Local file creation |
| `atlas/secrets.py` | Store approved secret names in the system keyring | OS keyring |
| `atlas/tooling.py` | Tool schemas, validation, and dispatch | Registered handlers |
| `atlas/google_workspace.py` | OAuth and bounded Workspace operations | Google APIs and token file |
| `atlas/prompts/system.md` | Model role, safety, and JSON contract | None |

`Cal.py` remains only as a compatibility shim for older imports. New code should
use `CalendarStore`.

## Dependency direction

The pure core (`config`, `intents`, and `estimate_rain_risk`) does not import
audio, GUI, or network libraries. The application layer depends on the core and
adapter interfaces. Hardware libraries are imported lazily inside runtime
methods, so importing Atlas is safe and fast.

The deterministic router remains authoritative for established local commands.
Unknown commands and explicit Google requests can be delegated to the local
model. The model never calls adapters directly: it proposes one structured
action, which the registry validates and the application may confirm and execute.

There is no dependency-injection framework. Hardware imports remain lazy and
application-level integration tests replace the model client with a controlled
fake while using text mode, which exercises routing, history, and orchestration
without Tk, audio, network, or model downloads.

## State and data ownership

- `bin/calendar.ics` is the authoritative calendar. Writes use a temporary file
  and atomic replacement to avoid a partially written calendar.
- `bin/contacts.json` is the private contact-name mapping. It is created locally
  from `bin/contacts.example.json`, excluded from version control, and never
  modified by Atlas.
- `log/app.log` contains technical diagnostics.
- `log/conversations.log` is disabled by default. When explicitly enabled, it
  contains private transcribed text, rotates, and remains local.
- Credentials are runtime configuration and must never be stored in source files.
- `config/google-token.json` is a local OAuth refresh token, written with
  owner-only permissions and excluded from version control.
- `config/user-profile.json` contains bounded presentation and teaching
  preferences. It is local, optional, and excluded from version control.
- `data/conversations/` stores one owner-readable JSON document per chat using
  atomic replacement. The active model context remains bounded, expires from
  process memory, and can be rehydrated from the selected conversation.
- `data/fine-tuning/` contains only explicitly curated dataset exports and is
  never consumed by a background training job.

## Failure model

A command-level exception is logged and converted into a spoken error, allowing
the wake loop to continue. Startup failures, such as a missing wake-word key or
model, terminate with a non-zero exit status. Audio streams and Porcupine handles
are closed in `finally` blocks. Network calls use finite timeouts.

## Trust boundaries

Microphone input and web content are untrusted. The intent parser only selects a
fixed capability; it never executes shell commands. Calendar creation and email
sending require explicit confirmation. Email recipients must resolve through the
local contact mapping. External web pages are displayed as data and never
executed by Atlas.

The model and web endpoints are published on loopback by default. Only one role
is kept loaded by the adaptive llama.cpp router. Model output is
untrusted and must pass the JSON protocol, tool allowlist, schema validation, and
write confirmation before it can cause a side effect.

## Deliberate limitations

- One command is processed at a time.
- The web session store is process-local and intended for one local user, not a
  shared or remotely exposed deployment.
- Voice activity detection uses a configurable energy threshold, not a learned
  noise model, so unusual microphones may need calibration.
- Domain matching is rule-based and currently optimized for French and English.
- The Tk event loop is pumped during wake-word polling instead of using separate
  worker threads.
- The fidelity guard protects explicit numbers, URLs, code fences, and warning
  markers; it is not a semantic proof that every paraphrase is equivalent.
