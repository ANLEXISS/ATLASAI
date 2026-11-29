# Inference installation profiles

Atlas has one application installation and two interchangeable hardware
profiles. Both expose the same OpenAI-compatible endpoint at
`http://127.0.0.1:8080/v1`, so the application, prompt, tests, and Google tool
boundary do not depend on the selected hardware.

## NVIDIA profile

Use:

```bash
atlas-model-server --profile nvidia
```

This profile uses the official `ghcr.io/ggml-org/llama.cpp:server-cuda` image,
passes all NVIDIA GPUs to the container, and requests full model-layer offload.
It is the recommended profile for the current RTX 3060 Laptop GPU.

Requirements:

- a working NVIDIA driver and `nvidia-smi`;
- Podman with NVIDIA CDI or Docker with the NVIDIA Container Toolkit;
- enough free VRAM for Qwen, its context, and concurrent Whisper work.

If CUDA allocation fails while Whisper is active, stop both processes, reduce
the model context, or use the CPU profile. Atlas does not enable unified GPU
memory automatically because unexpected host-memory spill can cause severe
latency.

## CPU profile

Use:

```bash
atlas-model-server --profile cpu
```

This profile uses `ghcr.io/ggml-org/llama.cpp:server`, explicitly disables GPU
devices and GPU layers, and defaults to the available CPU count minus two
threads. Override the thread count when necessary:

```bash
atlas-model-server --profile cpu --threads 8
```

The CPU profile is slower but is useful for installation fallback, debugging,
headless machines, and avoiding GPU contention with Whisper.

## Automatic choice

`--profile auto` selects NVIDIA only when `nvidia-smi` reports a usable device;
otherwise it selects CPU. It does not silently fall back after a broken NVIDIA
container launch, because that could hide a deployment problem.

Persist the choice in the exported environment:

```bash
ATLAS_INFERENCE_PROFILE=nvidia
ATLAS_CONTAINER_ENGINE=podman
```

## Container behavior

The launcher prefers Podman and falls back to Docker. It publishes only
`127.0.0.1:8080`, uses the persistent `atlas-qwen-cache` volume, and removes the
runtime container after exit. The adaptive suite downloads each GGUF on first
use and subsequently reuses the cache. It loads at most one role at a time. Use
`--suite single` for the previous one-model runtime.

Inspect the exact command without downloading or starting anything:

```bash
atlas-model-server --profile nvidia --dry-run
atlas-model-server --profile cpu --dry-run
```

Check a running server:

```bash
atlas-model-server --check
```

## Qualification boundary

The command builder and hardware selection are unit-tested. Container image
pulling, NVIDIA CDI, model download, tokens per second, peak VRAM/RAM, thermal
behavior, and simultaneous Whisper inference still require live validation.
