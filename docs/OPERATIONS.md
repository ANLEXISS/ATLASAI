# Operations guide

## Configuration

Configuration is read from environment variables at startup. The complete list
and safe placeholders are in `.env.example`.

Required for the wake loop:

- `ATLAS_PORCUPINE_ACCESS_KEY`
- a compatible keyword model at `ATLAS_PORCUPINE_KEYWORD_PATH`

Optional capabilities:

- weather: `ATLAS_WEATHER_API_KEY` and either `ATLAS_CITY` or
  `ATLAS_IPINFO_TOKEN`;
- email: `ATLAS_EMAIL_SENDER` and `ATLAS_EMAIL_PASSWORD`;
- transcription tuning: `ATLAS_WHISPER_MODEL`, `ATLAS_LANGUAGE`, and
  `ATLAS_RECORDING_SECONDS`;
- adaptive language handling: a local Qwen endpoint configured with
  `ATLAS_LLM_BASE_URL` and `ATLAS_LLM_MODEL`;
- Google Workspace: optional dependencies, Desktop OAuth credentials, and
  `ATLAS_GOOGLE_ENABLED=true`.

## Startup checks

Before the first live run:

1. Run the unit suite.
2. Confirm the old credentials have been revoked.
3. Confirm the microphone and speakers work in the operating system.
4. Confirm `ffmpeg` is available for Whisper.
5. Back up `bin/calendar.ics` and check `bin/contacts.json` syntax.
6. Start Atlas from a terminal and inspect `log/app.log` after one wake cycle.
7. Start `atlas-model-server --profile auto` and test one direct model answer.
8. Use a disposable Google account before authorizing write scopes.

## Live smoke test

Exercise capabilities in increasing order of side effects:

1. Wake phrase and `what time is it`.
2. `what is the weather`.
3. `search Wikipedia Ada Lovelace`.
4. Read today's empty or populated calendar.
5. Add a disposable calendar event and confirm the resulting ICS file.
6. Send a harmless email to a test contact, checking the spoken confirmation.
7. Ask the local model one general question and one ambiguous Google question.
8. In a disposable account, read a Sheet, cancel a proposed write, then confirm
   one harmless write.

Do not claim a capability is working until its corresponding live step succeeds
on the target machine.

## Logs and recovery

Technical failures go to `log/app.log`; transcripts go to
`log/conversations.log`. Stop Atlas before editing either data file. Calendar
writes are atomic, but regular backups remain recommended because application
logic can still write an unwanted valid event.

Press `Ctrl+C`, close the window, or say `shut down` to stop the application.

## Common failures

- `ATLAS_PORCUPINE_ACCESS_KEY is required`: export the new key.
- wake-word model not found: correct `ATLAS_PORCUPINE_KEYWORD_PATH`.
- no GUI: install the operating-system Tk package and run from a graphical session.
- no audio device: check PortAudio/PyAudio and the desktop input/output selection.
- Whisper load failure: verify the Python environment, model download access, and
  FFmpeg installation.
- local model unavailable: start `atlas-model-server` and verify
  `ATLAS_LLM_BASE_URL`.
- Google dependencies missing: install `pip install -e '.[google]'`.
- Google OAuth failure: verify enabled APIs, Desktop credentials, consent user,
  and the ignored files under `config/`.

## Inference profile operations

Preview profile selection without pulling an image:

```bash
atlas-model-server --profile auto --dry-run
```

Start the recommended GPU profile with `atlas-model-server --profile nvidia`,
or the portable fallback with `atlas-model-server --profile cpu`. Keep this
server running in a separate terminal while Atlas is active. Use
`atlas-model-server --check` to test readiness.
