# Validation status

This file records the evidence boundary for Atlas 0.6. Historical operation of
the previous prototype does not qualify the refactored version.

## Implemented

- Environment-backed configuration with no credentials in source.
- Lazy loading for GUI, audio, Whisper, and service-specific dependencies.
- Deterministic command routing for calendar, email, web, Wikipedia, weather,
  time/date, conversation, and shutdown intents.
- Seven-day calendar query and atomic ICS writes.
- Spoken confirmation before email and calendar writes.
- HTTPS endpoints and bounded network timeouts.
- Cleanup of audio streams, temporary recordings, and Porcupine resources.
- Local OpenAI-compatible Qwen client with a loopback-only default.
- Structured model decisions and an allowlisted Google tool registry.
- Optional Drive search, Sheets read/update, Calendar list/create, and Contacts search.
- CPU and NVIDIA llama.cpp container profiles with automatic hardware selection.
- Strict local user-profile loading and deterministic general/code/math routing.
- Optional Qwen3-0.6B presentation adaptation with code/math safeguards.
- Explicit model routing, confidence reporting, and general fallback.
- Persistent local conversation history with bounded active context, deterministic compaction, and clear command.
- Explicit answer feedback and curated JSONL export for optional LoRA training.
- Profile-rewrite fidelity checks for numbers, units, URLs, warnings, and code blocks.
- Model download, warmup, status, and memory-inspection commands.
- Terminal-only input, typed desktop input, interruptible TTS, and energy-based VAD.
- Setup and read-only doctor commands.
- Optional system keyring, rotating redacted logs, and conversation logging off by default.
- Offline and live evaluation harness with a 60-prompt corpus.
- UI-independent text-chat engine with bounded sessions and separate mutation confirmation.
- Loopback FastAPI service and responsive React text-chat application.

## Tested automatically

- Configuration defaults and validation.
- Intent normalization and routing, including the former web-search bug.
- Email intent reachability.
- Rain-risk behavior and missing-field tolerance.
- Model JSON parsing, hidden-thought removal, unknown-tool rejection, and
  unsupported-field rejection.
- Tool mutation metadata, argument validation, and dispatch.
- CPU/NVIDIA command construction, loopback publication, and automatic profile selection.
- User-profile bounds and specialist-domain routing.
- All 60 routing corpus cases, session expiry/compaction, rewrite fidelity,
  voice-activity stopping, model preparation/warmup requests, log redaction, and setup rendering.
- Two mocked application flows covering specialist selection, follow-up history, and memory clearing.
- Chat-engine and HTTP API flows, including session erasure, schema rejection,
  and confirmed or cancelled mutating tools.
- React lint and production build.
- Python compilation, Ruff lint, and Ruff formatting.

## Live-tested on the current workstation

Validated on 2026-11-30 with Podman, an RTX 3060 Laptop GPU (6 GiB), and the
current official llama.cpp CPU/CUDA images:

- both container images pulled and both adaptive routers started from the same
  persistent 3.8 GiB model cache;
- NVIDIA CDI and SELinux-compatible Podman mounts worked after a cold restart;
- the historical four-alias suite downloaded, persisted, loaded, and completed
  a warmup on NVIDIA; the current default exposes three presets and reuses the
  Coder role for French mathematics after live quality comparison;
- NVIDIA balanced sample: 6/6 protocol-valid responses, with end-to-end
  per-prompt latency from 1.596 s to 2.372 s;
- CPU balanced sample with eight threads: 3/3 protocol-valid responses, from
  5.636 s to 8.190 s;
- offline routing: 60/60 expected routes;
- one live profile rewrite preserved its URL, number, unit, and warning marker
  and passed the fail-closed fidelity guard.
- the React application loaded in the in-app browser, reported model readiness,
  routed a forced code question, displayed its French response, and cleared
  browser-console checks without warnings or errors;
- the cold-started three-preset suite answered live general, code, and French
  equation requests through the FastAPI endpoint; these samples establish the
  path, not broad factual correctness.

These are smoke-test observations, not throughput benchmarks. They include
model switching/loading, were run without concurrent Whisper, and do not
qualify answer correctness over the complete corpus. Reports are stored under
`reports/` and excluded from version control.

## Not yet integration-tested

- Tk window lifecycle on the target desktop.
- Microphone capture and speaker playback.
- Wake-word recognition with the replacement Porcupine key.
- Whisper model download, load time, accuracy, and hardware performance.
- ICS behavior with a populated real-world calendar.
- Live WeatherAPI, IPinfo, Wikipedia, Google search, and SMTP calls.
- Full specialist answer-quality review, full-corpus live evaluation, and broad
  profile-preservation review.
- Sustained CPU/GPU throughput, thermal behavior, and GPU coexistence with Whisper.
- Google OAuth consent and all live Drive, Sheets, Calendar, and Contacts operations.
- Long-running stability, resource use, privacy, accessibility, and packaging on
  operating systems other than the current Linux workstation.
- Browser compatibility beyond the tested Chromium-based in-app browser and a
  formal keyboard/screen-reader accessibility review.
- TTS interruption and VAD behavior with real desktop audio hardware.

## Qualification language

Atlas is an implemented, unit-tested, and locally smoke-tested development
prototype. It is not yet a production-ready assistant.
