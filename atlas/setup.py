"""Safe first-run setup that never overwrites user configuration."""

from __future__ import annotations

import argparse
import shutil

from .config import PROJECT_ROOT
from .model_server import nvidia_available


def render_environment(template: str, profile: str, input_mode: str) -> str:
    lines = []
    for line in template.splitlines():
        if line.startswith("ATLAS_INFERENCE_PROFILE="):
            line = f"ATLAS_INFERENCE_PROFILE={profile}"
        elif line.startswith("ATLAS_INPUT_MODE="):
            line = f"ATLAS_INPUT_MODE={input_mode}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare Atlas configuration files")
    parser.add_argument("--profile", choices=("auto", "nvidia", "cpu"), default="auto")
    parser.add_argument("--input", choices=("auto", "voice", "text"), default="auto")
    parser.add_argument("--apply", action="store_true", help="Create missing files")
    args = parser.parse_args(argv)
    profile = args.profile
    if profile == "auto":
        profile = "nvidia" if nvidia_available() else "cpu"
    env_path = PROJECT_ROOT / ".env"
    profile_path = PROJECT_ROOT / "config" / "user-profile.json"
    print(f"Recommended inference profile: {profile}")
    print(f"Input mode: {args.input}")
    print(f"Environment file: {env_path} ({'exists' if env_path.exists() else 'missing'})")
    print(f"User profile: {profile_path} ({'exists' if profile_path.exists() else 'missing'})")
    if not args.apply:
        print("Preview only. Re-run with --apply to create missing files.")
        return 0
    if not env_path.exists():
        template = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        env_path.write_text(render_environment(template, profile, args.input), encoding="utf-8")
        env_path.chmod(0o600)
        print("Created .env with owner-only permissions.")
    if not profile_path.exists():
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PROJECT_ROOT / "config" / "user-profile.example.json", profile_path)
        profile_path.chmod(0o600)
        print("Created the local user profile with owner-only permissions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
