"""Launch the local Qwen server with a CPU or NVIDIA container profile."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from typing import Sequence


CPU_IMAGE = "ghcr.io/ggml-org/llama.cpp:server"
NVIDIA_IMAGE = "ghcr.io/ggml-org/llama.cpp:server-cuda"
DEFAULT_MODEL = "ggml-org/Qwen3-1.7B-GGUF:Q4_K_M"
PRESET_DIR = Path(__file__).resolve().parent / "model_presets"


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
    max_tokens: int = 512,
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
        "type=volume,src=atlas-qwen-cache,dst=/root/.cache/llama.cpp",
    ]
    if profile.name == "nvidia":
        command.extend(["--gpus=all"] if engine == "docker" else ["--device=nvidia.com/gpu=all"])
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
    cli.add_argument("--max-tokens", type=int, default=512)
    cli.add_argument("--threads", type=int)
    cli.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the command without downloading or running",
    )
    cli.add_argument("--check", action="store_true", help="Check the configured local server health")
    return cli


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.check:
        url = f"http://127.0.0.1:{args.port}"
        healthy = server_is_healthy(url)
        print(f"Qwen server at {url}: {'ready' if healthy else 'unavailable'}")
        return 0 if healthy else 1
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
    print(f"Starting the {args.suite} Qwen suite with the {profile.name} profile using {engine}.")
    if args.dry_run:
        print(shlex.join(command))
        return 0
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
