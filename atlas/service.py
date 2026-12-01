"""Supervise Atlas inference and web processes for a user systemd service."""

from __future__ import annotations

import argparse
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_HEALTH_URL = "http://127.0.0.1:8080/health"
WEB_STATUS_URL = "http://127.0.0.1:8765/api/status"
CONTAINER_NAME = "atlas-qwen-server"


def process_commands(profile: str) -> tuple[list[str], list[str]]:
    python = sys.executable
    return (
        [python, "-m", "atlas.model_server", "--profile", profile],
        [python, "-m", "atlas.web_api"],
    )


def _wait_for_url(process: subprocess.Popen, url: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Atlas process exited early with status {process.returncode}")
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            pass
        time.sleep(0.5)
    raise TimeoutError(f"Atlas did not become ready at {url}")


def _terminate(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _stop_model_container() -> None:
    for engine in ("podman", "docker"):
        executable = shutil.which(engine)
        if not executable:
            continue
        try:
            result = subprocess.run(
                [executable, "stop", "--time", "5", CONTAINER_NAME],
                check=False,
                capture_output=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0:
            return


def run(profile: str = "auto") -> int:
    model_command, web_command = process_commands(profile)
    stopping = threading.Event()

    def request_stop(_signum=None, _frame=None) -> None:
        stopping.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    model: subprocess.Popen | None = None
    web: subprocess.Popen | None = None
    try:
        model = subprocess.Popen(model_command, cwd=PROJECT_ROOT)
        _wait_for_url(model, MODEL_HEALTH_URL, 120)
        web = subprocess.Popen(web_command, cwd=PROJECT_ROOT)
        _wait_for_url(web, WEB_STATUS_URL, 30)
        print("Atlas is ready at http://127.0.0.1:8765/", flush=True)

        while not stopping.wait(0.5):
            if model.poll() is not None:
                print("Atlas model process stopped unexpectedly.", file=sys.stderr, flush=True)
                return model.returncode or 1
            if web.poll() is not None:
                return 0
        return 0
    except (OSError, RuntimeError, TimeoutError) as error:
        print(f"Atlas service failed: {error}", file=sys.stderr, flush=True)
        return 1
    finally:
        _terminate(web)
        _stop_model_container()
        _terminate(model)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Supervise Atlas's local model and web application")
    parser.add_argument("--profile", choices=("auto", "nvidia", "cpu"), default="auto")
    args = parser.parse_args(argv)
    return run(args.profile)


if __name__ == "__main__":
    raise SystemExit(main())
