"""Atomic, local persistence for Atlas conversations and explicit feedback."""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _message(role: str, content: str, *, domain: str | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {
        "id": secrets.token_urlsafe(12),
        "role": role,
        "content": content.strip(),
        "created_at": _now(),
    }
    if domain:
        value["domain"] = domain
    return value


class ConversationStore:
    """Store each conversation separately so writes remain small and recoverable."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._lock = threading.RLock()

    @staticmethod
    def _valid_identifier(identifier: str) -> bool:
        return bool(re.fullmatch(r"[A-Za-z0-9_-]{16,128}", identifier))

    def _path(self, identifier: str) -> Path:
        if not self._valid_identifier(identifier):
            raise ValueError("Invalid conversation identifier")
        return self.directory / f"{identifier}.json"

    def _write(self, conversation: dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self._path(conversation["id"])
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(
            json.dumps(conversation, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.chmod(temporary, 0o600)
        temporary.replace(path)

    def create(self) -> dict[str, Any]:
        with self._lock:
            identifier = secrets.token_urlsafe(24)
            timestamp = _now()
            conversation = {
                "version": 1,
                "id": identifier,
                "title": "Nouvelle conversation",
                "created_at": timestamp,
                "updated_at": timestamp,
                "messages": [],
            }
            self._write(conversation)
            return conversation

    def get(self, identifier: str) -> dict[str, Any] | None:
        try:
            path = self._path(identifier)
        except ValueError:
            return None
        with self._lock:
            if not path.is_file():
                return None
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return None
        if not isinstance(value, dict) or value.get("id") != identifier:
            return None
        return value

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self.directory.is_dir():
                return []
            conversations = []
            for path in self.directory.glob("*.json"):
                try:
                    value = json.loads(path.read_text(encoding="utf-8"))
                    conversations.append(
                        {
                            "id": value["id"],
                            "title": value.get("title", "Conversation"),
                            "created_at": value.get("created_at"),
                            "updated_at": value.get("updated_at"),
                            "message_count": len(value.get("messages", [])),
                        }
                    )
                except (OSError, json.JSONDecodeError, KeyError, TypeError):
                    continue
        return sorted(conversations, key=lambda item: item.get("updated_at") or "", reverse=True)

    def append_exchange(
        self,
        identifier: str,
        user_text: str,
        assistant_text: str,
        domain: str,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        with self._lock:
            conversation = self.get(identifier)
            if conversation is None:
                raise KeyError(identifier)
            user = _message("user", user_text)
            assistant = _message("assistant", assistant_text, domain=domain)
            messages = conversation.setdefault("messages", [])
            messages.extend((user, assistant))
            if len(messages) == 2:
                title = " ".join(user_text.split())
                conversation["title"] = title[:72] + ("…" if len(title) > 72 else "")
            conversation["updated_at"] = _now()
            self._write(conversation)
            return user, assistant

    def append_assistant(self, identifier: str, text: str, domain: str) -> dict[str, Any]:
        with self._lock:
            conversation = self.get(identifier)
            if conversation is None:
                raise KeyError(identifier)
            message = _message("assistant", text, domain=domain)
            conversation.setdefault("messages", []).append(message)
            conversation["updated_at"] = _now()
            self._write(conversation)
            return message

    def feedback(
        self,
        identifier: str,
        message_id: str,
        rating: str,
        preferred_response: str = "",
    ) -> dict[str, Any]:
        if rating not in {"positive", "negative"}:
            raise ValueError("Feedback must be positive or negative")
        preferred_response = preferred_response.strip()
        if len(preferred_response) > 12_000:
            raise ValueError("Preferred response is too long")
        with self._lock:
            conversation = self.get(identifier)
            if conversation is None:
                raise KeyError(identifier)
            for message in conversation.get("messages", []):
                if message.get("id") == message_id and message.get("role") == "assistant":
                    message["feedback"] = {
                        "rating": rating,
                        "preferred_response": preferred_response,
                        "created_at": _now(),
                    }
                    conversation["updated_at"] = _now()
                    self._write(conversation)
                    return message
        raise LookupError(message_id)

    def delete(self, identifier: str) -> bool:
        try:
            path = self._path(identifier)
        except ValueError:
            return False
        with self._lock:
            try:
                path.unlink()
            except FileNotFoundError:
                return False
        return True
