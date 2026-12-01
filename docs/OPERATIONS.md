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
- local React chat: the `web` Python extra and the prebuilt `web/dist` assets.

Safe first-run workflow:

```bash
atlas-setup
atlas-setup --apply
set -a; source .env; set +a
atlas-doctor
```

The setup command never overwrites `.env` or the user profile. The doctor is
read-only and reports missing system dependencies, profile validity, NVIDIA
availability, wake-word configuration, and model-server health.

## Startup checks

Before the first live run:

1. Run the unit suite.
2. Confirm the old credentials have been revoked.
3. Confirm the microphone and speakers work in the operating system.
4. Confirm `ffmpeg` is available for Whisper.
5. Create `bin/contacts.json` from `bin/contacts.example.json`, replace the
   sample addresses, then check its JSON syntax. Back up `bin/calendar.ics`.
6. Start Atlas from a terminal and inspect `log/app.log` after one wake cycle.
7. Start `atlas-model-server --profile auto`, then run
   `atlas-model-server --prepare` in another terminal.
8. Use a disposable Google account before authorizing write scopes.

## Local text application

Start inference and the web application in separate terminals:

```bash
atlas-model-server --profile nvidia
atlas-web --open
```

Use `--profile cpu` on a machine without compatible NVIDIA support. Confirm
`http://127.0.0.1:8765/api/status` reports readiness before judging model
answers. `http://127.0.0.1:8765/api/docs` documents the local JSON API.

The power button in the application asks for confirmation, stops
`atlas-qwen-server`, and terminates the web process. This is the preferred way
to ensure inference does not remain active in the background.

For frontend development, run `npm install` and `npm run dev` in `web/` while
FastAPI is running. Run `npm run lint && npm run build` before delivery. Stop
both services with `Ctrl+C`; active inference state disappears, while saved
conversations remain under `data/conversations/` until explicitly deleted.

## User systemd service

The optional user unit at `~/.config/systemd/user/atlas.service` supervises both
the model router and the web application. It is deliberately not enabled, so it
does not start at login. The `Atlas.desktop` launcher starts it on demand, waits
for model readiness, and opens `http://127.0.0.1:8765/`.

```bash
systemctl --user start atlas.service
systemctl --user stop atlas.service
systemctl --user status atlas.service
journalctl --user -u atlas.service -e
```

The web power button also stops the full supervised runtime. Keep the unit
disabled unless automatic login startup is explicitly desired.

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

Technical failures go to rotating `log/app.log` files. Transcript logging is
off by default; enabling `ATLAS_LOG_CONVERSATIONS=true` creates rotating
`log/conversations.log` files. Rotated logs older than the configured retention
period are removed at startup. Stop Atlas before editing data files. Calendar
writes are atomic, but regular backups remain recommended because application
logic can still write an unwanted valid event.

Press `Ctrl+C`, close the window, or say `shut down` to stop the application.
Use `atlas-assistant --text` when audio, Tk, or a Porcupine key is unavailable.

## Common failures

- `ATLAS_PORCUPINE_ACCESS_KEY is required`: export the new key.
- wake-word model not found: correct `ATLAS_PORCUPINE_KEYWORD_PATH`.
- no GUI: install the operating-system Tk package and run from a graphical session.
- no audio device: check PortAudio/PyAudio and the desktop input/output selection.
- Whisper load failure: verify the Python environment, model download access, and
  FFmpeg installation.
- local model unavailable: start `atlas-model-server` and verify
  `ATLAS_LLM_BASE_URL`.
- blank or stale web page: rebuild from `web/` with `npm run build`, then reload;
  inspect `/api/status` separately to distinguish UI and inference failures.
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

Download, warm, and inspect the role suite:

```bash
atlas-model-server --prepare
atlas-model-server --status
atlas-model-server --warmup
```

## Evaluation

Run the deterministic corpus and inspect the generated report:

```bash
atlas-eval
```

After the local server is prepared, run a bounded live sample before the full
suite:

```bash
atlas-eval --live --limit 6
atlas-eval --live
```

The live report records protocol success, answer text, per-request latency,
system memory, and NVIDIA state. A human must still review correctness,
instruction following, code quality, mathematical validity, and profile fit.
