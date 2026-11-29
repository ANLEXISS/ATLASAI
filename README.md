# Atlas local assistant

Atlas is a wake-word-driven desktop assistant. Speech recognition runs locally
through Whisper; weather, Wikipedia, web search, and email use external services.

## Current status

Version 0.4 is a development prototype. Its command routing, configuration,
user-profile validation, specialist-model routing, structured model protocol,
tool validation, and rain-risk logic are covered by automated tests. Microphone,
speaker, wake-word, GUI, model runtime, OAuth, SMTP, and third-party APIs still
require integration tests on the target desktop.
See `docs/STATUS.md` for the precise qualification boundary.

## Install

System prerequisites include Python 3.10+, Tk, PortAudio, FFmpeg, a microphone,
and an audio output. Create an isolated environment and install the project:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

To enable the local Google Workspace bridge, include its optional dependencies:

```bash
python -m pip install -e '.[dev,google]'
```

Copy `.env.example` to `.env`, replace the empty values, and export it:

```bash
set -a
source .env
set +a
atlas-assistant
```

At minimum, wake-word operation requires `ATLAS_PORCUPINE_ACCESS_KEY`. Weather
requires `ATLAS_WEATHER_API_KEY` plus either `ATLAS_CITY` or
`ATLAS_IPINFO_TOKEN`. Email requires `ATLAS_EMAIL_SENDER` and
`ATLAS_EMAIL_PASSWORD`.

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

Atlas uses four small local roles behind one OpenAI-compatible endpoint:

| Role | Model | Purpose |
| --- | --- | --- |
| General and tools | Qwen3-1.7B Q4_K_M | ordinary questions and Google tool planning |
| Programming | Qwen2.5-Coder-1.5B Q4_K_M | code and software questions |
| Mathematics | Qwen2.5-Math-1.5B Q4_K_M | mathematics questions |
| Profile adapter | Qwen3-0.6B Q8_0 | reformulate ordinary answers for the local profile |

The deterministic router selects a role from the request. llama.cpp keeps at
most one model loaded at a time, so the suite fits machines that cannot hold all
four models in VRAM simultaneously. Specialist answers receive the profile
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

For a minimal installation using only Qwen3-1.7B, start `--suite single`, point
the model variables at that server model, and set
`ATLAS_LLM_PROFILE_RENDERING=false`.

Check readiness with `atlas-model-server --check`. See
`docs/MODEL_ROUTING_AND_PROFILE.md` for routing and privacy details.

## Google Workspace

The Google plugins available in Codex/ChatGPT and the OAuth client used by this
local Python application are separate security domains. For HAL itself, create a
Google Desktop OAuth client, enable Drive, Sheets, Calendar, and People APIs,
place the downloaded secret at `config/google-client-secret.json`, and set
`ATLAS_GOOGLE_ENABLED=true`. The first Google tool call opens the browser for
consent and stores an owner-only token at `config/google-token.json`.

See `docs/LOCAL_MODEL_AND_GOOGLE.md` before enabling either integration.

## Tests

The unit suite has no microphone, network, or third-party service requirement:

```bash
python -m unittest discover -s tests -v
```

Architecture, operations, security, and validation notes live in `docs/`.
