# Security model

## Immediate credential action

The earlier prototype stored service credentials directly in `main.py`. Those
values have been removed, but removal does not make previously exposed secrets
safe. Revoke and replace the former Gmail application password, Porcupine access
key, WeatherAPI key, and IPinfo token before running this version.

## Secret handling

Atlas reads secrets from environment variables. `.env` is ignored by Git and
`.env.example` contains names only. On a personal workstation, keep a populated
`.env` readable only by the owner. For a longer-lived deployment, use the desktop
keyring or a systemd credentials facility instead of a plaintext environment file.

Google OAuth client secrets and refresh tokens live under `config/`, are ignored
by Git, and the token is written with owner-only permissions. They belong to
HAL's local OAuth client; Codex/ChatGPT plugin credentials are never copied into
HAL.

## Sensitive data

The contacts file and conversation log may contain personal data. The current
application does not encrypt them and does not automatically expire old entries.
Backups and filesystem permissions therefore form part of the security boundary.

## Protected actions

Atlas asks for an explicit spoken `yes` before:

- sending an email;
- adding an event to the calendar.

Email recipients are selected from `bin/contacts.json`; arbitrary dictated email
addresses are not accepted. Atlas does not expose shell-command execution.

The local model can only propose allowlisted tools. Unknown tools and malformed
JSON fail closed. Every Google write requires explicit confirmation; no Google
delete, sharing, permission-change, or email-send tool exists.

## Network behavior

All application endpoints use HTTPS. Network calls have timeouts. Web-search
results are still untrusted: opening a result hands it to the user's normal web
browser and its browser security policy.

## Reporting a problem

Do not paste secrets, contacts, or conversation logs into an issue. Provide a
redacted trace from `log/app.log` and note the operating system, Python version,
audio device, and command that failed.
