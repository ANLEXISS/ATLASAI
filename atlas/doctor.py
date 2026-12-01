"""Read-only installation and runtime diagnostics."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import asdict, dataclass

from .config import Settings
from .model_server import nvidia_available, server_is_healthy
from .user_profile import UserProfile


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    status: str
    detail: str


def run_checks(settings: Settings) -> list[Check]:
    checks = [
        Check("python", "ok", sys.version.split()[0]),
        Check("ffmpeg", "ok" if shutil.which("ffmpeg") else "error", "required by Whisper"),
        Check(
            "container",
            "ok" if shutil.which("podman") or shutil.which("docker") else "error",
            "Podman or Docker",
        ),
        Check("nvidia", "ok" if nvidia_available() else "warning", "CPU remains available"),
        Check(
            "wake word",
            "ok" if settings.porcupine_access_key else "warning",
            "key configured" if settings.porcupine_access_key else "text mode will be used in auto mode",
        ),
        Check(
            "model server",
            "ok" if server_is_healthy(settings.llm_base_url.removesuffix("/v1")) else "warning",
            settings.llm_base_url,
        ),
    ]
    try:
        UserProfile.load(settings.user_profile_path)
        checks.append(Check("user profile", "ok", str(settings.user_profile_path)))
    except ValueError as error:
        checks.append(Check("user profile", "error", str(error)))
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect an Atlas installation without changing it")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        checks = run_checks(Settings.from_env())
    except Exception as error:
        print(f"Cannot inspect Atlas: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([asdict(check) for check in checks], ensure_ascii=False, indent=2))
    else:
        for check in checks:
            print(f"[{check.status.upper():7}] {check.name}: {check.detail}")
    return 1 if any(check.status == "error" for check in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
