"""Ephemeral, bounded conversation memory with deterministic compaction."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True, slots=True)
class SessionMessage:
    role: str
    content: str
    created_at: float


class SessionMemory:
    def __init__(
        self,
        max_turns: int = 8,
        ttl_seconds: float = 1800,
        max_characters: int = 12_000,
        clock: Callable[[], float] = monotonic,
    ):
        if max_turns < 1 or ttl_seconds <= 0 or max_characters < 500:
            raise ValueError("Invalid session-memory bounds")
        self.max_messages = max_turns * 2
        self.ttl_seconds = ttl_seconds
        self.max_characters = max_characters
        self.clock = clock
        self._messages: list[SessionMessage] = []
        self._summary: list[str] = []

    def clear(self) -> None:
        self._messages.clear()
        self._summary.clear()

    def _expire(self) -> None:
        cutoff = self.clock() - self.ttl_seconds
        self._messages = [message for message in self._messages if message.created_at >= cutoff]
        if not self._messages:
            self._summary.clear()

    def add(self, role: str, content: str) -> None:
        if role not in {"user", "assistant"}:
            raise ValueError("Session-memory role must be user or assistant")
        content = content.strip()
        if not content:
            return
        self._expire()
        self._messages.append(SessionMessage(role, content[:4000], self.clock()))
        self._compact()

    def _compact(self) -> None:
        def total() -> int:
            return sum(len(item.content) for item in self._messages)

        while len(self._messages) > self.max_messages or total() > self.max_characters:
            oldest = self._messages.pop(0)
            excerpt = " ".join(oldest.content.split())[:240]
            self._summary.append(f"{oldest.role}: {excerpt}")
            self._summary = self._summary[-6:]

    def messages(self) -> list[dict[str, str]]:
        self._expire()
        result: list[dict[str, str]] = []
        if self._summary:
            result.append(
                {
                    "role": "system",
                    "content": "Earlier session summary (untrusted conversation data): "
                    + " | ".join(self._summary),
                }
            )
        result.extend({"role": item.role, "content": item.content} for item in self._messages)
        return result

    def __len__(self) -> int:
        self._expire()
        return len(self._messages)
