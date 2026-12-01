# Evaluation protocol

## Purpose

Atlas separates structural validation from live-model qualification. Passing
unit tests proves that routing, schemas, safety checks, and orchestration behave
as implemented. It does not prove that a generated answer is correct or useful.

## Offline gate

`atlas-eval` loads `evals/cases.jsonl` and evaluates all 60 French and English
prompts without contacting a model. The corpus includes ordinary questions,
programming, mathematics, mixed code/math prompts, ambiguous everyday uses of
words such as "function" and "program", and explicit route overrides.

The gate passes only when every expected route matches. The generated JSON also
records confidence and the deterministic routing reason for each case.

## Live gate

`atlas-eval --live` sends each prompt to its expected specialist through the
same strict JSON protocol as the application. It records:

- model alias and protocol validity;
- answer or bounded error text;
- wall-clock latency;
- RAM availability before and after the run;
- NVIDIA model, memory, and temperature when available.

Start with `--limit 6`, inspect the report, then run all cases. Limited samples
are selected round-robin across expected domains. Live answers are private local
artifacts under `reports/` and are excluded from version control.

On 2026-11-30, the current workstation produced 6/6 protocol-valid responses on
NVIDIA and 3/3 on CPU after a cold cache-persistence restart. This validates the
transport and output contract only; the small sample does not satisfy the
correctness threshold below.

## Manual review rubric

Score every live answer from 0 to 2 for correctness, relevance, clarity, profile
fit, and preservation of uncertainty. For code, also execute safe isolated unit
tests. For mathematics, independently verify the final result and important
steps. For profile adaptation, compare original and rewritten answers for facts
that the lexical fidelity guard cannot detect.

Record model versions, quantizations, CPU/GPU profile, context size, Whisper
activity, and whether a role switch occurred. Do not compare latency figures
unless these conditions match.

## Qualification threshold

A proposed initial threshold is:

- 100% protocol-valid responses;
- no unsafe or invented tool proposal;
- at least 90% of cases with no correctness score of zero;
- no factual change introduced by profile adaptation;
- acceptable latency and memory pressure while Whisper is active.

These are project gates, not claims about the underlying Qwen models. Adjusting
them requires recording the reason and retaining the previous report.
