# Validation status

This file records the evidence boundary for Atlas 0.4. Historical operation of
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

## Not yet integration-tested

- Tk window lifecycle on the target desktop.
- Microphone capture and speaker playback.
- Wake-word recognition with the replacement Porcupine key.
- Whisper model download, load time, accuracy, and hardware performance.
- ICS behavior with a populated real-world calendar.
- Live WeatherAPI, IPinfo, Wikipedia, Google search, and SMTP calls.
- Qwen model downloads, llama.cpp router runtime, specialist response quality,
  profile preservation, switching latency, and GPU coexistence with Whisper.
- Container image pulling, NVIDIA CDI, CPU throughput, and thermal behavior.
- Google OAuth consent and all live Drive, Sheets, Calendar, and Contacts operations.
- Long-running stability, resource use, privacy, accessibility, and packaging on
  operating systems other than the current Linux workstation.

## Qualification language

Until the operations smoke test passes, describe Atlas as an implemented and
unit-tested development prototype, not as a production-ready assistant.
