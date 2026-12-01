"""Pure command classification, independent from audio and services."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto


class Intent(Enum):
    CALENDAR = auto()
    EMAIL = auto()
    WEB_SEARCH = auto()
    WIKIPEDIA_SEARCH = auto()
    WEATHER = auto()
    TIME = auto()
    DATE = auto()
    GREETING = auto()
    THANKS = auto()
    STATUS = auto()
    IDENTITY = auto()
    CAPABILITIES = auto()
    CLEAR_MEMORY = auto()
    STOP_SPEAKING = auto()
    SHUTDOWN = auto()
    NOTHING = auto()
    UNKNOWN = auto()


@dataclass(frozen=True, slots=True)
class ParsedCommand:
    intent: Intent
    query: str = ""


def normalize(text: str | None) -> str:
    if not text:
        return ""
    without_punctuation = re.sub(r"[^\w\s']", " ", text.casefold())
    return re.sub(r"\s+", " ", without_punctuation).strip()


def is_explicit_confirmation(text: str | None) -> bool:
    return normalize(text) in {
        "yes",
        "yes please",
        "confirm",
        "confirmed",
        "go ahead",
        "do it",
        "oui",
        "oui confirme",
        "confirme",
    }


def _query_after(text: str, markers: tuple[str, ...]) -> str:
    for marker in markers:
        if marker in text:
            query = text.split(marker, 1)[1].strip(" :,-")
            return query.removeprefix("for ")
    return ""


def parse_command(text: str | None) -> ParsedCommand:
    command = normalize(text)
    if not command:
        return ParsedCommand(Intent.UNKNOWN)
    if any(phrase in command for phrase in ("shut down", "shutdown", "goodbye", "quit")):
        return ParsedCommand(Intent.SHUTDOWN)
    if any(
        phrase in command
        for phrase in (
            "forget this conversation",
            "clear memory",
            "oublie cette conversation",
            "efface la mémoire",
        )
    ):
        return ParsedCommand(Intent.CLEAR_MEMORY)
    if any(phrase in command for phrase in ("stop speaking", "stop talking", "tais toi", "arrête de parler")):
        return ParsedCommand(Intent.STOP_SPEAKING)
    if "calendar" in command or "agenda" in command:
        return ParsedCommand(Intent.CALENDAR)
    if "email" in command or "e mail" in command or "send mail" in command:
        return ParsedCommand(Intent.EMAIL)
    if "wikipedia" in command:
        return ParsedCommand(Intent.WIKIPEDIA_SEARCH, _query_after(command, ("wikipedia",)))
    if "search" in command and any(word in command for word in (" web", " internet", " online")):
        markers = ("search the web", "search web", "search the internet", "search internet", "search online")
        return ParsedCommand(Intent.WEB_SEARCH, _query_after(command, markers))
    if command.startswith("search"):
        return ParsedCommand(Intent.WIKIPEDIA_SEARCH, _query_after(command, ("search for", "search")))
    if "weather" in command or "forecast" in command:
        return ParsedCommand(Intent.WEATHER)
    if re.search(r"\btime\b", command):
        return ParsedCommand(Intent.TIME)
    if re.search(r"\bdate\b", command):
        return ParsedCommand(Intent.DATE)
    if any(phrase in command for phrase in ("hello", "hi atlas", "hey atlas")):
        return ParsedCommand(Intent.GREETING)
    if "thank" in command:
        return ParsedCommand(Intent.THANKS)
    if "what's up" in command or "how are you" in command:
        return ParsedCommand(Intent.STATUS)
    if "who are you" in command:
        return ParsedCommand(Intent.IDENTITY)
    if "what can you do" in command or "capabilities" in command:
        return ParsedCommand(Intent.CAPABILITIES)
    if "nothing" in command or "never mind" in command:
        return ParsedCommand(Intent.NOTHING)
    return ParsedCommand(Intent.UNKNOWN)
