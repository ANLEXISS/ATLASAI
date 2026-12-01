"""Curate explicit Atlas feedback into a reproducible fine-tuning dataset."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import Settings
from .conversation_store import ConversationStore


class FineTuningDataset:
    def __init__(self, conversations: ConversationStore, output_dir: Path) -> None:
        self.conversations = conversations
        self.output_dir = output_dir

    def examples(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for summary in self.conversations.list():
            conversation = self.conversations.get(summary["id"])
            if conversation is None:
                continue
            messages = conversation.get("messages", [])
            for index, message in enumerate(messages):
                if message.get("role") != "assistant" or index == 0:
                    continue
                feedback = message.get("feedback") or {}
                rating = feedback.get("rating")
                preferred = str(feedback.get("preferred_response") or "").strip()
                if rating != "positive" and not preferred:
                    continue
                user = next(
                    (item for item in reversed(messages[:index]) if item.get("role") == "user"),
                    None,
                )
                if user is None:
                    continue
                target = preferred or message.get("content", "")
                result.append(
                    {
                        "messages": [
                            {"role": "user", "content": user.get("content", "")},
                            {"role": "assistant", "content": target},
                        ],
                        "metadata": {
                            "conversation_id": conversation["id"],
                            "source_message_id": message.get("id"),
                            "rating": rating,
                            "corrected": bool(preferred),
                        },
                    }
                )
        return result

    def prepare(self) -> dict[str, Any]:
        examples = self.examples()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        dataset = self.output_dir / "atlas-feedback.jsonl"
        temporary = dataset.with_suffix(".tmp")
        temporary.write_text(
            "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in examples),
            encoding="utf-8",
        )
        os.chmod(temporary, 0o600)
        temporary.replace(dataset)
        manifest = {
            "version": 1,
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "examples": len(examples),
            "dataset": str(dataset),
            "policy": "Only explicitly approved answers or user-supplied corrections are included.",
        }
        manifest_path = self.output_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.chmod(manifest_path, 0o600)
        return manifest

    def run(self, command: list[str]) -> int:
        manifest = self.prepare()
        if manifest["examples"] < 3:
            raise RuntimeError("At least 3 curated examples are required before launching training")
        environment = os.environ.copy()
        environment["ATLAS_TRAIN_DATASET"] = manifest["dataset"]
        environment["ATLAS_TRAIN_OUTPUT"] = str(self.output_dir / "adapter")
        return subprocess.run(command, env=environment, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare or launch a curated Atlas LoRA dataset")
    subparsers = parser.add_subparsers(dest="action", required=True)
    subparsers.add_parser("prepare", help="Export explicitly curated examples to JSONL")
    run_parser = subparsers.add_parser("run", help="Run an explicit external LoRA training command")
    run_parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    dataset = FineTuningDataset(
        ConversationStore(settings.conversations_dir),
        settings.fine_tuning_dir,
    )
    if args.action == "prepare":
        print(json.dumps(dataset.prepare(), ensure_ascii=False, indent=2))
        return 0
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("run requires an explicit training command after --")
    return dataset.run(command)


if __name__ == "__main__":
    raise SystemExit(main())
