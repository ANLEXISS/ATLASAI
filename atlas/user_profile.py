"""Validated, local preferences used to adapt Atlas responses."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any


LEVELS = {"beginner", "intermediate", "advanced"}
RESPONSE_STYLES = {"concise", "balanced", "detailed"}
ALLOWED_FIELDS = {
    "display_name",
    "preferred_language",
    "response_style",
    "technical_level",
    "math_level",
    "programming_level",
    "programming_languages",
    "interests",
    "custom_instructions",
}


def _short_text(value: Any, field: str, maximum: int, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if not value and not allow_empty:
        raise ValueError(f"{field} cannot be empty")
    if len(value) > maximum:
        raise ValueError(f"{field} must contain at most {maximum} characters")
    return value


def _short_list(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > 12:
        raise ValueError(f"{field} must be a list containing at most 12 items")
    result = tuple(_short_text(item, field, 40) for item in value)
    if len(set(item.casefold() for item in result)) != len(result):
        raise ValueError(f"{field} cannot contain duplicates")
    return result


@dataclass(frozen=True, slots=True)
class UserProfile:
    display_name: str = ""
    preferred_language: str = "auto"
    response_style: str = "balanced"
    technical_level: str = "intermediate"
    math_level: str = "intermediate"
    programming_level: str = "intermediate"
    programming_languages: tuple[str, ...] = ()
    interests: tuple[str, ...] = ()
    custom_instructions: str = ""

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "UserProfile":
        if not isinstance(value, dict):
            raise ValueError("The user profile must be a JSON object")
        unknown = set(value) - ALLOWED_FIELDS
        if unknown:
            raise ValueError(f"Unknown user profile fields: {', '.join(sorted(unknown))}")

        profile = cls(
            display_name=_short_text(value.get("display_name", ""), "display_name", 60, allow_empty=True),
            preferred_language=_short_text(
                value.get("preferred_language", "auto"), "preferred_language", 20
            ).casefold(),
            response_style=_short_text(
                value.get("response_style", "balanced"), "response_style", 20
            ).casefold(),
            technical_level=_short_text(
                value.get("technical_level", "intermediate"), "technical_level", 20
            ).casefold(),
            math_level=_short_text(value.get("math_level", "intermediate"), "math_level", 20).casefold(),
            programming_level=_short_text(
                value.get("programming_level", "intermediate"), "programming_level", 20
            ).casefold(),
            programming_languages=_short_list(
                value.get("programming_languages", []), "programming_languages"
            ),
            interests=_short_list(value.get("interests", []), "interests"),
            custom_instructions=_short_text(
                value.get("custom_instructions", ""), "custom_instructions", 500, allow_empty=True
            ),
        )
        if profile.response_style not in RESPONSE_STYLES:
            raise ValueError(f"response_style must be one of: {', '.join(sorted(RESPONSE_STYLES))}")
        for field in ("technical_level", "math_level", "programming_level"):
            if getattr(profile, field) not in LEVELS:
                raise ValueError(f"{field} must be one of: {', '.join(sorted(LEVELS))}")
        return profile

    @classmethod
    def load(cls, path: Path) -> "UserProfile":
        if not path.exists():
            return cls()
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"Cannot read the user profile at {path}") from error
        return cls.from_mapping(value)

    def prompt_context(self) -> str:
        """Return bounded JSON for the model; preferences never grant permissions."""
        value = asdict(self)
        value["programming_languages"] = list(self.programming_languages)
        value["interests"] = list(self.interests)
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
