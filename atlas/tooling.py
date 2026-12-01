"""Validated tool catalog and dispatcher exposed to the local model."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    properties: dict[str, dict[str, Any]]
    required: tuple[str, ...]
    mutating: bool
    handler: Callable[..., Any]

    def catalog_entry(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "mutating": self.mutating,
            "parameters": {
                "type": "object",
                "properties": self.properties,
                "required": list(self.required),
                "additionalProperties": False,
            },
        }

    def validate(self, arguments: dict[str, Any]) -> dict[str, Any]:
        unknown = set(arguments) - set(self.properties)
        missing = set(self.required) - set(arguments)
        if unknown:
            raise ValueError(f"Unsupported arguments for {self.name}: {', '.join(sorted(unknown))}")
        if missing:
            raise ValueError(f"Missing arguments for {self.name}: {', '.join(sorted(missing))}")
        for key, value in arguments.items():
            schema = self.properties[key]
            expected = schema.get("type")
            valid = {
                "string": isinstance(value, str) and bool(value.strip()),
                "integer": isinstance(value, int) and not isinstance(value, bool),
                "array": isinstance(value, list),
            }.get(expected, True)
            if not valid:
                raise ValueError(f"Invalid {key} argument for {self.name}")
            if isinstance(value, str) and len(value) > 2_000:
                raise ValueError(f"The {key} argument is too long for {self.name}")
            if expected == "integer" and (
                value < schema.get("minimum", value) or value > schema.get("maximum", value)
            ):
                raise ValueError(f"The {key} argument is outside the allowed range")
            if expected == "array":
                if len(value) > 100 or any(not isinstance(row, list) or len(row) > 50 for row in value):
                    raise ValueError(f"The {key} array is too large or not rectangular data")
                if sum(len(row) for row in value) > 1_000:
                    raise ValueError(f"The {key} array exceeds the 1000-cell limit")
                if value and len({len(row) for row in value}) != 1:
                    raise ValueError(f"The {key} array must be rectangular")
                allowed_cells = (str, int, float, bool, type(None))
                if any(not isinstance(cell, allowed_cells) for row in value for cell in row):
                    raise ValueError(f"The {key} array contains an unsupported cell value")
        return arguments


class ToolRegistry:
    def __init__(self, google_workspace=None, *, wikipedia_enabled: bool = True):
        self._tools: dict[str, ToolSpec] = {}
        if wikipedia_enabled:
            self._register_wikipedia()
        if google_workspace is not None:
            self._register_google(google_workspace)

    def _add(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def _register_wikipedia(self) -> None:
        from .services import wikipedia_summary

        self._add(
            ToolSpec(
                "wikipedia_lookup",
                "Verify factual information about a named person, work, place, event, "
                "or concept using Wikipedia. Read only and external.",
                {"query": {"type": "string"}, "language": {"type": "string"}},
                ("query",),
                False,
                wikipedia_summary,
            )
        )

    def _register_google(self, google) -> None:
        string = {"type": "string"}
        limit = {"type": "integer", "minimum": 1, "maximum": 50}
        self._add(
            ToolSpec(
                "google_drive_search",
                "Search Google Drive file names and indexed text. Read only.",
                {"query": string, "limit": limit},
                ("query",),
                False,
                google.drive_search,
            )
        )
        self._add(
            ToolSpec(
                "google_sheets_read",
                "Read values from one explicit A1 range in a Google Sheet.",
                {"spreadsheet_id": string, "cell_range": string},
                ("spreadsheet_id", "cell_range"),
                False,
                google.sheets_read,
            )
        )
        self._add(
            ToolSpec(
                "google_sheets_update",
                "Write a rectangular values array to one explicit A1 range. Requires confirmation.",
                {"spreadsheet_id": string, "cell_range": string, "values": {"type": "array"}},
                ("spreadsheet_id", "cell_range", "values"),
                True,
                google.sheets_update,
            )
        )
        self._add(
            ToolSpec(
                "google_calendar_list",
                "List primary-calendar events within an explicit ISO 8601 time interval. Read only.",
                {"time_min": string, "time_max": string, "limit": limit},
                ("time_min", "time_max"),
                False,
                google.calendar_list,
            )
        )
        self._add(
            ToolSpec(
                "google_calendar_create",
                "Create one primary-calendar event. Requires confirmation.",
                {
                    "summary": string,
                    "start": string,
                    "end": string,
                    "time_zone": string,
                    "description": string,
                },
                ("summary", "start", "end", "time_zone"),
                True,
                google.calendar_create,
            )
        )
        self._add(
            ToolSpec(
                "google_contacts_search",
                "Search names and email addresses in Google Contacts. Read only.",
                {"query": string, "limit": limit},
                ("query",),
                False,
                google.contacts_search,
            )
        )

    def catalog(self) -> list[dict[str, Any]]:
        return [self._tools[name].catalog_entry() for name in sorted(self._tools)]

    def get(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError:
            raise ValueError(f"Unknown tool: {name}") from None

    def execute(self, name: str, arguments: dict[str, Any]) -> Any:
        tool = self.get(name)
        validated = tool.validate(arguments)
        return tool.handler(**validated)
