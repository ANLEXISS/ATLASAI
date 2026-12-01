# Conversation memory and model improvement

## Two different kinds of memory

Atlas deliberately separates conversation context from the user profile:

- conversation history answers references such as “son œuvre” inside one chat;
- `config/user-profile.json` describes stable presentation preferences and skill
  levels across chats;
- curated feedback can later become a LoRA fine-tuning dataset.

Conversation text must not be copied automatically into the profile. A casual
question is not reliable evidence about a person's identity, preferences, or
abilities.

## Persistent conversation format

Each chat is stored as one owner-readable JSON file under
`data/conversations/`. Separate files keep writes small, allow one conversation
to be deleted without rewriting all history, and limit corruption to one chat.
Writes use a temporary file followed by atomic replacement.

The document contains an identifier, timestamps, a title, and ordered messages.
Messages have an identifier, role, content, timestamp, optional routed domain,
and optional explicit feedback. The active context is still bounded by the
configured turn and character limits before it is sent to the model.

The complete preceding exchange is offered to the model on every non-empty
turn. This is necessary because references are not reliably detectable from a
fixed keyword list. Starting a new conversation creates a clean context.

## Feedback and dataset preparation

The web interface provides useful/not-useful actions. A negative rating may
include the response the user would have preferred. Unrated messages are never
used for model improvement.

Prepare the curated JSONL dataset from the interface or with:

```bash
atlas-fine-tune prepare
```

The result is `data/fine-tuning/atlas-feedback.jsonl`, accompanied by a manifest.
Every example contains a user message and an explicitly approved answer or a
user-supplied correction.

## Triggering actual fine-tuning

Atlas intentionally does not bundle a training framework into the normal
runtime. GGUF quantized files are inference artifacts; practical Qwen tuning
starts from the corresponding original model weights and trains a LoRA adapter
with a tool such as PEFT, TRL, Axolotl, or Unsloth. The resulting adapter must be
evaluated before conversion or deployment.

An explicit external training command can be launched with:

```bash
atlas-fine-tune run -- your-lora-training-command
```

Atlas first regenerates the curated dataset, requires at least three examples,
then exposes its paths as `ATLAS_TRAIN_DATASET` and `ATLAS_TRAIN_OUTPUT` to the
command. It never trains automatically in the background. In practice, collect
dozens or hundreds of reviewed examples, keep a validation split, compare the
adapter against the base model, and retain an easy rollback path.

For personal adaptation, update the bounded profile first. Fine-tuning is better
suited to recurring response-quality or style failures that remain after prompt
and profile improvements.
