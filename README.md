# Atlas

**A private, local-first AI assistant with voice, terminal and React interfaces.**

Atlas combines local Whisper speech recognition, adaptive Qwen specialists,
persistent conversation memory and explicitly confirmed tools. Weather,
Wikipedia, web search, email and optional Google Workspace features use external
services only when configured.

> **Status:** development prototype, locally smoke-tested on Linux. It is not a
> production-ready personal agent and does not perform background tool writes.

**[Architecture](docs/ARCHITECTURE.md) · [Status](docs/STATUS.md) · [Security](docs/SECURITY.md) · [Operations](docs/OPERATIONS.md)**

## Current status

Version 0.6 is a development prototype with a local React chat application,
local specialist models, persistent local conversation history, text and voice input,
model lifecycle tools, privacy-safe logging defaults, and a reproducible
evaluation corpus. The web chat and NVIDIA inference profile pass local smoke
tests on the current workstation. Microphone, speaker, wake-word, full
answer-quality review, OAuth, SMTP, and third-party APIs still require
integration tests on the target desktop.
See `docs/STATUS.md` for the precise qualification boundary.

## Install

System prerequisites include Python 3.10+, Tk, PortAudio, FFmpeg, a microphone,
and an audio output. Create an isolated environment and install the project:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,keyring,web]'
```

To enable the local Google Workspace bridge, include its optional dependencies:

```bash
python -m pip install -e '.[dev,google]'
```

Preview the recommended CPU/NVIDIA and input configuration, then create only
missing local files:

```bash
atlas-setup
atlas-setup --apply
atlas-doctor
```

Edit `.env`, then export it:

```bash
set -a
source .env
set +a
```

At minimum, wake-word operation requires `ATLAS_PORCUPINE_ACCESS_KEY`. Weather
requires `ATLAS_WEATHER_API_KEY` plus either `ATLAS_CITY` or
`ATLAS_IPINFO_TOKEN`. Email requires `ATLAS_EMAIL_SENDER` and
`ATLAS_EMAIL_PASSWORD`.

Generate or download your own Porcupine keyword model and set
`ATLAS_PORCUPINE_KEYWORD_PATH` to its local path. Keyword models are
account/platform-specific and are intentionally not distributed by this
repository. See [`docs/ASSETS.md`](docs/ASSETS.md) for the asset boundary.

## Local user profile

Atlas can adapt language, detail, technical depth, mathematics explanations, and
programming explanations without sending the profile to a cloud service. Create
the private profile from the documented example:

```bash
cp config/user-profile.example.json config/user-profile.json
```

Edit only the values you need. The profile supports `beginner`, `intermediate`,
or `advanced` levels for general technical material, mathematics, and
programming. The real file is excluded from version control, validated at
startup, and cannot grant tools or bypass confirmations.

## Adaptive local Qwen suite: NVIDIA or CPU

Atlas uses three small local roles behind one OpenAI-compatible endpoint:

| Role | Model | Purpose |
| --- | --- | --- |
| General and tools | Qwen2.5-3B-Instruct Q4_K_M | ordinary questions, factual explanations, and Google tool planning |
| Programming and mathematics | Qwen2.5-Coder-1.5B Q4_K_M | code, software, and French mathematics questions |
| Profile adapter | Qwen3-0.6B Q8_0 | reformulate ordinary answers for the local profile |

The deterministic router selects a role from the request. llama.cpp keeps at
most one model loaded at a time, so the suite fits machines that cannot hold all
three models in VRAM simultaneously. Specialist answers receive the profile
directly; the 0.6B adapter is deliberately skipped for code blocks and
mathematics to avoid changing exact content.

NVIDIA profile, recommended on this machine:

```bash
atlas-model-server --profile nvidia
```

CPU-only profile, slower but portable and independent of CUDA:

```bash
atlas-model-server --profile cpu
```

Automatic selection and non-destructive preview:

```bash
atlas-model-server --profile auto --dry-run
```

The launcher uses the official llama.cpp server or server-cuda container image,
binds the API to loopback only, and keeps downloaded models in a persistent
container volume. The image and each selected role are downloaded when first
needed; `--dry-run` downloads nothing. Model changes may make the first response
slower because the previous role is unloaded before the next one loads.

For a minimal installation using only Qwen2.5-3B-Instruct, start `--suite single`, point
the model variables at that server model, and set
`ATLAS_LLM_PROFILE_RENDERING=false`.

Check readiness with `atlas-model-server --check`. See
`docs/MODEL_ROUTING_AND_PROFILE.md` for routing and privacy details.

For a first installation, keep the server running in one terminal and prepare
the complete suite from another:

```bash
# terminal 1
atlas-model-server --profile nvidia

# terminal 2
atlas-model-server --prepare
atlas-model-server --status
```

`--prepare` downloads every configured GGUF and loads each role once. It can be
resumed because llama.cpp keeps partial and completed downloads in the persistent
container volume.

On Bazzite/SELinux, Podman uses disabled label separation for this loopback-only
disposable inference container so NVIDIA CDI and the CPU/NVIDIA shared cache can
both work. Do not expose port 8080 beyond the local machine without adding
authentication and reviewing this boundary.

## Interaction and session memory

### Local React application

Keep the model server running, then start the application in another terminal:

```bash
# terminal 1: choose nvidia or cpu
atlas-model-server --profile nvidia

# terminal 2
atlas-web --open
```

The application is available at `http://127.0.0.1:8765`. It supports
conversation history, automatic or explicit general/code/math routing, readable
code blocks, session clearing, a complete local-runtime stop button, and a
separate confirmation step for any Google write proposed by the model. Chat history is stored as owner-readable local JSON and the
opaque session identifier remains in browser session storage.

The production frontend is already built under `web/dist`. To modify it, use
Node.js 20 or later:

```bash
cd web
npm install
npm run dev
# before packaging a change
npm run lint
npm run build
```

See `docs/WEB_APPLICATION.md` for the API and development boundary.

### Voice, desktop, and terminal

Run the full desktop assistant with `atlas-assistant`, or use a microphone-free
terminal with `atlas-assistant --text`. The desktop window also accepts typed
commands and provides a button to interrupt speech. Voice capture uses a maximum
duration plus local silence detection.

Use `/code`, `/math`, or `/general` to override automatic routing. Say or type
`oublie cette conversation` to erase the active context. The React history
drawer restores or deletes persisted chats. The bounded context is sent on every
turn, which allows references such as “son œuvre” to resolve correctly.

Responses can be marked useful or corrected. Only this explicitly reviewed
material is exported by `atlas-fine-tune prepare`; no background training occurs.
See `docs/MEMORY_AND_MODEL_IMPROVEMENT.md` for the data and LoRA workflow.

## Privacy and secrets

Conversation logging is disabled by default. Technical logs rotate, expire, and
redact common email/token patterns. Secrets can stay in environment variables or
be stored in the operating-system keyring:

```bash
atlas-secret set ATLAS_WEATHER_API_KEY
atlas-secret status
# then set ATLAS_KEYRING_ENABLED=true
```

## Google Workspace

The Google plugins available in Codex/ChatGPT and the OAuth client used by this
local Python application are separate security domains. For Atlas itself, create a
Google Desktop OAuth client, enable Drive, Sheets, Calendar, and People APIs,
place the downloaded secret at `config/google-client-secret.json`, and set
`ATLAS_GOOGLE_ENABLED=true`. The first Google tool call opens the browser for
consent and stores an owner-only token at `config/google-token.json`.

See `docs/LOCAL_MODEL_AND_GOOGLE.md` before enabling either integration.

## Tests

The unit suite has no microphone, network, or third-party service requirement:

```bash
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
atlas-eval
```

`atlas-eval` checks all 60 routing cases without a model. `atlas-eval --live`
runs the same corpus through the local specialists and records answers, latency,
RAM, and NVIDIA state in `reports/latest-evaluation.json` for manual quality
review. A limited live run is deterministically balanced across general, code,
and mathematics prompts rather than taking only the first corpus entries.

Architecture, operations, security, and validation notes live in `docs/`.

## License

Original Atlas code is available under the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial use, including paid products or services built on the software, requires a separate license from the copyright holder.

Third-party libraries, models, model runtimes and bundled assets remain subject to their own licenses and terms. Review those terms before redistributing a complete installation.
