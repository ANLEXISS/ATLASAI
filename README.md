# Atlas local assistant

Atlas is a wake-word-driven desktop assistant. Speech recognition runs locally
through Whisper; weather, Wikipedia, web search, and email use external services.

## Current status

Version 0.3 is a development prototype. Its command routing, configuration,
structured local-model protocol, tool validation, and rain-risk logic are covered
by automated tests. Microphone, speaker, wake-word, GUI, model runtime, OAuth,
SMTP, and third-party APIs still require integration tests on the target desktop.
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

## Local Qwen model: NVIDIA or CPU

Atlas expects a local OpenAI-compatible endpoint. Qwen3-1.7B Q4_K_M is the
default because it leaves useful GPU headroom for Whisper on a 6 GB RTX 3060.
The installation exposes two inference profiles over the same API.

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
binds the API to loopback only, and keeps the downloaded model in a persistent
container volume. The image and model are downloaded on the first real start;
`--dry-run` downloads nothing. Check readiness with `atlas-model-server --check`.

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
