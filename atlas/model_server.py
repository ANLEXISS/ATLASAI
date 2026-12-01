"""Launch the local Qwen server with a CPU or NVIDIA container profile."""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

CPU_IMAGE = "ghcr.io/ggml-org/llama.cpp:server"
NVIDIA_IMAGE = "ghcr.io/ggml-org/llama.cpp:server-cuda"
DEFAULT_MODEL = "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"
PRESET_DIR = Path(__file__).resolve().parent / "model_presets"
MODEL_SOURCES = {
    "atlas-general": "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M",
    "atlas-code": "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF:Q4_K_M",
    "atlas-profile": "Qwen/Qwen3-0.6B-GGUF:Q8_0",
}


@dataclass(frozen=True, slots=True)
class RuntimeProfile:
    name: str
    image: str
    gpu_layers: int


def nvidia_available() -> bool:
    executable = shutil.which("nvidia-smi")
    if not executable:
        return False
    result = subprocess.run(
        [executable, "-L"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def select_profile(requested: str) -> RuntimeProfile:
    profile = "nvidia" if requested == "auto" and nvidia_available() else requested
    if profile == "auto":
        profile = "cpu"
    if profile == "nvidia":
        if not nvidia_available():
            raise RuntimeError("The NVIDIA profile was requested but nvidia-smi found no usable GPU")
        return RuntimeProfile("nvidia", NVIDIA_IMAGE, 99)
    if profile == "cpu":
        return RuntimeProfile("cpu", CPU_IMAGE, 0)
    raise ValueError(f"Unknown inference profile: {requested}")


def select_engine(requested: str) -> str:
    if requested != "auto":
        if not shutil.which(requested):
            raise RuntimeError(f"Container engine not found: {requested}")
        return requested
    for candidate in ("podman", "docker"):
        if shutil.which(candidate):
            return candidate
    raise RuntimeError("Install Podman or Docker before starting the model server")


def build_command(
    profile: RuntimeProfile,
    engine: str,
    port: int = 8080,
    model: str = DEFAULT_MODEL,
    context_size: int = 8192,
    max_tokens: int = 768,
    threads: int | None = None,
    suite: str = "adaptive",
    preset_path: Path | None = None,
) -> list[str]:
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    if context_size < 1024:
        raise ValueError("Context size must be at least 1024")
    if max_tokens < 32:
        raise ValueError("Maximum output tokens must be at least 32")
    if engine not in {"podman", "docker"}:
        raise ValueError("Container engine must be podman or docker")
    if suite not in {"adaptive", "single"}:
        raise ValueError("Model suite must be adaptive or single")

    command = [
        engine,
        "run",
        "--rm",
        "--name",
        "atlas-qwen-server",
        "--publish",
        f"127.0.0.1:{port}:8080",
        "--mount",
        # llama.cpp now stores Hub downloads below
        # /root/.cache/huggingface; mounting the whole cache keeps models across
        # disposable container restarts and remains compatible with older
        # /root/.cache/llama.cpp layouts.
        "type=volume,src=atlas-qwen-cache,dst=/root/.cache",
    ]
    if engine == "podman":
        # The cache is shared by the CPU and CDI-backed NVIDIA profiles. On
        # SELinux systems the two otherwise receive incompatible labels, and
        # CDI driver devices/libraries can also be denied. The service remains
        # loopback-only and the container is disposable.
        command.extend(["--security-opt", "label=disable"])
    if profile.name == "nvidia":
        if engine == "docker":
            command.extend(["--gpus=all"])
        else:
            command.extend(["--device=nvidia.com/gpu=all"])
    if suite == "adaptive":
        preset = (preset_path or PRESET_DIR / f"adaptive-{profile.name}.ini").resolve()
        if not preset.is_file():
            raise RuntimeError(f"Model preset not found: {preset}")
        command.extend(
            [
                "--mount",
                f"type=bind,src={preset},dst=/config/models.ini,ro=true",
            ]
        )
    command.append(profile.image)
    if suite == "single":
        command.extend(
            [
                "-hf",
                model,
                "--n-gpu-layers",
                str(profile.gpu_layers),
            ]
        )
    else:
        command.extend(
            [
                "--models-preset",
                "/config/models.ini",
                "--models-max",
                "1",
                "--models-memory-margin",
                "1024" if profile.name == "nvidia" else "0",
                "--models-autoload",
            ]
        )
    command.extend(
        [
            "--host",
            "0.0.0.0",
            "--port",
            "8080",
            "--jinja",
            "--ctx-size",
            str(context_size),
            "--predict",
            str(max_tokens),
            "--no-context-shift",
        ]
    )
    if profile.name == "cpu":
        cpu_threads = threads or max(1, (os.cpu_count() or 2) - 2)
        command.extend(["--device", "none", "--threads", str(cpu_threads)])
    return command


def server_is_healthy(base_url: str) -> bool:
    import requests

    try:
        response = requests.get(f"{base_url.rstrip('/')}/health", timeout=3)
        return response.status_code == 200
    except requests.RequestException:
        return False


def fetch_model_status(base_url: str) -> list[dict]:
    import requests

    response = requests.get(f"{base_url.rstrip('/')}/models", timeout=10)
    response.raise_for_status()
    data = response.json().get("data", [])
    if not isinstance(data, list):
        raise RuntimeError("The model server returned an invalid model list")
    return [item for item in data if isinstance(item, dict)]


def _progress_text(item: dict) -> str:
    status = item.get("status", {})
    value = status.get("value", "unknown") if isinstance(status, dict) else "unknown"
    progress = status.get("progress", {}) if isinstance(status, dict) else {}
    if isinstance(progress, dict):
        files = progress.values() if all(isinstance(value, dict) for value in progress.values()) else ()
        done = sum(int(file.get("done", 0)) for file in files)
        total = sum(int(file.get("total", 0)) for file in progress.values() if isinstance(file, dict))
        if total:
            return f"{value} {done / total:.0%}"
    return str(value)


def prepare_models(
    base_url: str,
    *,
    timeout: float = 3600,
    poll_interval: float = 2,
    output=print,
) -> None:
    """Download the configured model suite through a running router."""
    import requests

    root = base_url.rstrip("/")
    for alias, source in MODEL_SOURCES.items():
        output(f"Preparing {alias}: {source}")
        response = requests.post(
            f"{root}/models",
            json={"model": source, "sidecars": []},
            timeout=30,
        )
        if response.status_code not in {200, 409}:
            response.raise_for_status()

    deadline = time.monotonic() + timeout
    remaining = set(MODEL_SOURCES.values())
    last_states: dict[str, str] = {}
    while remaining:
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out preparing models: {', '.join(sorted(remaining))}")
        items = fetch_model_status(root)
        by_id = {str(item.get("id")): item for item in items}
        for source in tuple(remaining):
            item = by_id.get(source)
            if item is None:
                continue
            state = _progress_text(item)
            if last_states.get(source) != state:
                output(f"{source}: {state}")
                last_states[source] = state
            status = item.get("status", {})
            value = status.get("value") if isinstance(status, dict) else None
            if isinstance(status, dict) and status.get("failed"):
                raise RuntimeError(f"Model preparation failed for {source}")
            # Recent llama.cpp routers intentionally omit ``path`` for cached
            # Hugging Face entries. A terminal non-failed status is the
            # authoritative indication that the asynchronous download ended.
            if value in {"loaded", "unloaded", "sleeping"}:
                remaining.remove(source)
        if remaining:
            time.sleep(poll_interval)
    output("All model files are ready.")


def warmup_models(base_url: str, *, timeout: float = 600, output=print) -> None:
    """Load every role once, validating aliases and chat templates."""
    import requests

    endpoint = f"{base_url.rstrip('/')}/v1/chat/completions"
    for alias in MODEL_SOURCES:
        started = time.monotonic()
        output(f"Warming {alias}...")
        response = requests.post(
            endpoint,
            json={
                "model": alias,
                "messages": [{"role": "user", "content": "Reply with OK."}],
                "max_tokens": 4,
                "temperature": 0,
            },
            timeout=timeout,
        )
        response.raise_for_status()
        output(f"{alias}: ready in {time.monotonic() - started:.1f}s")


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="Run Atlas's local Qwen server")
    default_profile = os.getenv("ATLAS_INFERENCE_PROFILE", "auto")
    default_engine = os.getenv("ATLAS_CONTAINER_ENGINE", "auto")
    cli.add_argument("--profile", choices=("auto", "nvidia", "cpu"), default=default_profile)
    cli.add_argument("--engine", choices=("auto", "podman", "docker"), default=default_engine)
    cli.add_argument("--port", type=int, default=8080)
    cli.add_argument("--model", default=DEFAULT_MODEL)
    cli.add_argument(
        "--suite",
        choices=("adaptive", "single"),
        default="adaptive",
        help="Adaptive routes general, code, math, and profile models; single runs one model",
    )
    cli.add_argument("--context-size", type=int, default=8192)
    cli.add_argument("--max-tokens", type=int, default=768)
    cli.add_argument("--threads", type=int)
    cli.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the command without downloading or running",
    )
    actions = cli.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="Check the local server health")
    actions.add_argument("--status", action="store_true", help="Show router model and memory status")
    actions.add_argument("--prepare", action="store_true", help="Download and warm the adaptive suite")
    actions.add_argument("--warmup", action="store_true", help="Load every configured role once")
    return cli


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    root_url = f"http://127.0.0.1:{args.port}"
    if args.check:
        healthy = server_is_healthy(root_url)
        print(f"Qwen server at {root_url}: {'ready' if healthy else 'unavailable'}")
        return 0 if healthy else 1
    if args.status:
        try:
            models = fetch_model_status(root_url)
            for item in models:
                memory = item.get("memory", {})
                effective = memory.get("effective") if isinstance(memory, dict) else None
                memory_label = ""
                if isinstance(effective, dict):
                    devices = effective.get("devices", [])
                    total = sum(
                        int(device.get("model", 0)) + int(device.get("context", 0))
                        for device in devices
                        if isinstance(device, dict)
                    )
                    memory_label = f", active memory {total / 1024**2:.0f} MiB"
                print(f"{item.get('id')}: {_progress_text(item)}{memory_label}")
            return 0
        except Exception as error:
            print(f"Cannot read model status: {error}", file=sys.stderr)
            return 1
    if args.prepare or args.warmup:
        try:
            if args.prepare:
                prepare_models(root_url)
            warmup_models(root_url)
            return 0
        except Exception as error:
            print(f"Cannot prepare the model suite: {error}", file=sys.stderr)
            return 1
    try:
        profile = select_profile(args.profile)
        engine = select_engine(args.engine)
        command = build_command(
            profile,
            engine,
            args.port,
            args.model,
            args.context_size,
            args.max_tokens,
            args.threads,
            args.suite,
        )
    except (RuntimeError, ValueError) as error:
        print(f"Cannot configure the model server: {error}", file=sys.stderr)
        return 2
    print(
        f"Starting the {args.suite} Qwen suite with the {profile.name} profile using {engine}.",
        flush=True,
    )
    if args.dry_run:
        print(shlex.join(command))
        return 0
    try:
        return subprocess.run(command, check=False).returncode
    except KeyboardInterrupt:
        print("Model server stopped.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
