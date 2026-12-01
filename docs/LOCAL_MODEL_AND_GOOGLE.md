# Local model and Google Workspace integration

## Decision

Atlas uses a Qwen2.5-Instruct 3B general and mathematics model, a Qwen2.5 Coder
1.5B programming specialist, and a Qwen3-0.6B profile adapter through a local
OpenAI-compatible `llama-server`. It does
not load Transformers directly into the voice-assistant process. Keeping model
inference in a separate process provides crash isolation, makes GPU allocation
observable, and permits a quantized GGUF model without adding another large
Python ML stack beside Whisper.

The `atlas-model-server` launcher provides NVIDIA and CPU-only container
profiles. See `INSTALLATION_PROFILES.md` for the exact runtime boundary.

The runtime loads one role at a time. This is a more conservative fit than a
larger resident model when Whisper and the desktop share a 6 GB RTX 3060. Model
quality, switching latency, VRAM use, and tool-selection accuracy remain
unqualified until the live evaluation is run.

Official references:

- [Qwen3 repository and local deployment guidance](https://github.com/QwenLM/Qwen3)
- [Qwen2.5-3B-Instruct GGUF model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF)
- [llama.cpp guidance from Qwen](https://github.com/QwenLM/Qwen3/blob/main/docs/source/run_locally/llama.cpp.md)

## Model boundary

The model is a planner and language generator, not an authority. The application:

1. constructs the system prompt and explicit tool catalog;
2. requires a single JSON object as the response;
3. rejects unknown keys, unknown tools, missing arguments, and invalid types;
4. asks for confirmation before every mutating tool;
5. executes only a hard-coded Python handler;
6. gives the bounded tool result back to the model for a spoken summary.

The model cannot execute Python, shell commands, arbitrary URLs, MCP calls, or
Google API methods. A malformed response fails closed.

The prompt contract is maintained in `atlas/prompts/system.md`. Qwen's
`/no_think` soft switch is used because this interaction needs short structured
decisions rather than long reasoning traces.

## Tool catalog

When Google is disabled, the adaptive model receives an empty catalog and can
only answer or ask a clarification question. When enabled, it receives:

| Tool | Access | Confirmation |
| --- | --- | --- |
| `google_drive_search` | Drive metadata search | No |
| `google_sheets_read` | Explicit spreadsheet/range read | No |
| `google_sheets_update` | Explicit range write, max 1,000 cells | Yes |
| `google_calendar_list` | Primary-calendar interval read | No |
| `google_calendar_create` | Create one primary-calendar event | Yes |
| `google_contacts_search` | Name and email search | No |

There are intentionally no delete, share, move, permission-change, email-send,
or bulk-update tools.

## Google authorization

Codex/ChatGPT plugins do not expose their credentials to local Python programs.
Atlas therefore uses a separate Google Desktop OAuth client. Follow Google's
[OAuth consent guide](https://developers.google.com/workspace/guides/configure-oauth-consent)
and [desktop credential guide](https://developers.google.com/workspace/guides/create-credentials#desktop-app).

Enable the Drive, Sheets, Calendar, and People APIs for that Google Cloud
project. Install the optional dependencies with `pip install -e '.[google]'`,
save the downloaded client file as `config/google-client-secret.json`, and set:

```bash
ATLAS_GOOGLE_ENABLED=true
```

The first Google operation starts browser consent. The resulting refresh token
is stored in `config/google-token.json` with owner-only permissions. Both files
are ignored by Git.

## OAuth scopes

The local bridge requests:

- Drive metadata read-only;
- spreadsheet read/write;
- calendar read/write;
- contacts read-only.

Sheets and Calendar write scopes are broad because the Google APIs do not offer
a per-document confirmation scope. Atlas narrows them at the application layer,
but that is not a substitute for OAuth isolation. Use a dedicated Google account
or a dedicated test calendar and spreadsheet during qualification.

## Live evaluation gate

Before enabling write tools on important data, collect at least:

- 30 representative direct-answer prompts;
- 20 tool-selection prompts and 10 adversarial or ambiguous prompts;
- argument accuracy for dates, timezones, spreadsheet IDs, and ranges;
- false-positive write proposals;
- confirmation cancellation behavior;
- latency and peak VRAM while Whisper and Qwen are both active;
- recovery behavior when the model server or Google API is unavailable.

Do not describe adaptive Google manipulation as qualified until all proposed
writes are correct in a disposable account and cancellation is reliable.
