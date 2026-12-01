# Security model

## Immediate credential action

The earlier prototype stored service credentials directly in `main.py`. Those
values have been removed, but removal does not make previously exposed secrets
safe. Revoke and replace the former Gmail application password, Porcupine access
key, WeatherAPI key, and IPinfo token before running this version.

## Secret handling

Atlas reads secrets from environment variables or, when
`ATLAS_KEYRING_ENABLED=true`, from the operating-system keyring. `.env` is
ignored by Git and `.env.example` contains names only. `atlas-setup --apply`
creates it with owner-only permissions and never overwrites it. Use
`atlas-secret set NAME` to populate only one of the approved secret names;
secret values are requested without terminal echo and are never printed.

Google OAuth client secrets and refresh tokens live under `config/`, are ignored
by Git, and the token is written with owner-only permissions. They belong to
Atlas's local OAuth client; Codex/ChatGPT plugin credentials are never copied
into Atlas.

## Sensitive data

The contacts file may contain personal data. Raw conversation logging is off by
default. When explicitly enabled, logs rotate at a bounded size and old rotated
files expire; common email, token, API-key, and password patterns are redacted.
Redaction is defense in depth, not a guarantee against every kind of personal
data, so backups and filesystem permissions remain part of the boundary.

`config/user-profile.json` may describe interests and skill levels. It remains
local, is excluded from version control, and is never modified automatically.
Profile text is bounded and cannot expand the tool catalog or bypass a write
confirmation.

Conversation history is persisted as owner-readable JSON under
`data/conversations/`; it can be listed and erased from the interface. Only a
bounded recent context is loaded into inference memory. It is not written to the
profile or used for training without explicit per-answer feedback. A compacted
history is still treated as untrusted model input and cannot grant permissions.

The React application receives only an opaque random session identifier, kept
in browser session storage. FastAPI binds to `127.0.0.1` by default, rejects
unknown request fields, bounds input and session count, and allows CORS only for
the local Vite development origins. The compiled application uses no external
font or analytics resource. These controls do not make it suitable for remote
or multi-user exposure.

## Protected actions

Atlas asks for an explicit spoken `yes` before:

- sending an email;
- adding an event to the calendar.

Email recipients are selected from the private, ignored `bin/contacts.json`;
`bin/contacts.example.json` contains only placeholders. Arbitrary dictated email
addresses are not accepted. Atlas does not expose shell-command execution.

The local model can only propose allowlisted tools. Unknown tools and malformed
JSON fail closed. Every Google write requires explicit confirmation; no Google
delete, sharing, permission-change, or email-send tool exists.

The local shutdown endpoint accepts only an explicit JSON confirmation. It runs
one fixed container-stop command and cannot accept a container name or arbitrary
command from the browser.

The general, Coder, and profile GGUF files come from Qwen or ggml-org model
repositories. Container tags and model revisions are not yet digest-pinned, so a
production deployment should pin and verify both image and model artifacts.

## Network behavior

All application endpoints use HTTPS. Network calls have timeouts. Web-search
results are still untrusted: opening a result hands it to the user's normal web
browser and its browser security policy.

## Reporting a problem

Do not paste secrets, contacts, or conversation logs into an issue. Provide a
redacted trace from `log/app.log` and note the operating system, Python version,
audio device, and command that failed.
