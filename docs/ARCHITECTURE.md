# Atlas architecture

## Purpose and scope

Atlas is a single-user desktop voice assistant. It waits for a local wake word,
records a short utterance, transcribes it locally, classifies the command, and
delegates work to a small service adapter. It is not designed as a network
daemon, multi-user system, or autonomous agent.

The architecture deliberately separates deterministic decision logic from
hardware and third-party integrations. This allows the core to be tested without
a microphone, display, API credentials, or network connection.

## Runtime flow

```mermaid
flowchart LR
    W[Porcupine wake word] --> A[AtlasApp]
    A --> R[Short audio recording]
    R --> T[Local Whisper transcription]
    T --> I[Intent parser]
    I --> O[Application orchestrator]
    I -->|unknown| D[Deterministic domain router]
    D --> L[Qwen3 general]
    D --> QC[Qwen2.5 Coder]
    D --> QM[Qwen2.5 Math]
    L --> G[Validated tool registry]
    L --> P[Qwen3 0.6B profile adapter]
    P --> V
    QC --> V
    QM --> V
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
| `atlas/runtime.py` | GUI, microphone, speaker, Whisper, and wake word | Local hardware |
| `atlas/calendar_store.py` | Read/query/write the local ICS calendar | Local file writes |
| `atlas/services.py` | Wikipedia, web search, contacts, and SMTP | Network and contacts file |
| `atlas/weather.py` | Weather API and rain-risk calculation | Network; pure risk function |
| `atlas/llm.py` | Local multi-model protocol, profile adaptation, and strict parsing | Loopback HTTP |
| `atlas/model_routing.py` | Deterministic general/code/math selection | None |
| `atlas/user_profile.py` | Validate bounded local response preferences | Reads one local JSON file |
| `atlas/model_server.py` | Select and launch CPU/NVIDIA llama.cpp profile | Container engine |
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

There is currently no dependency-injection framework. `AtlasApp` constructs its
adapters directly because the application is small. If integration testing grows,
constructor-injected protocols for speech, UI, and services are the next useful
architectural step.

## State and data ownership

- `bin/calendar.ics` is the authoritative calendar. Writes use a temporary file
  and atomic replacement to avoid a partially written calendar.
- `bin/contacts.json` is the authoritative contact-name mapping. Atlas reads it
  but does not modify it.
- `log/app.log` contains technical diagnostics.
- `log/conversations.log` contains transcribed user and assistant text and must be
  treated as private data.
- Credentials are runtime configuration and must never be stored in source files.
- `config/google-token.json` is a local OAuth refresh token, written with
  owner-only permissions and excluded from version control.
- `config/user-profile.json` contains bounded presentation and teaching
  preferences. It is local, optional, and excluded from version control.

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

The model endpoint is restricted to loopback by default. Only one role is kept
loaded by the adaptive llama.cpp router. Model output is
untrusted and must pass the JSON protocol, tool allowlist, schema validation, and
write confirmation before it can cause a side effect.

## Deliberate limitations

- One command is processed at a time.
- Recording uses a fixed duration rather than voice activity detection.
- Intent matching is rule-based and English-oriented.
- The Tk event loop is pumped during wake-word polling instead of using separate
  worker threads.
- There is no encrypted secret store or log retention policy yet.
