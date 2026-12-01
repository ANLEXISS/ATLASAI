"""ICS calendar adapter with safe empty-file handling and atomic writes."""

from __future__ import annotations

import tempfile
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path


class CalendarStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self):
        from ics import Calendar

        if not self.path.exists():
            return Calendar()
        content = self.path.read_text(encoding="utf-8").strip()
        if not content:
            return Calendar()
        calendars = list(Calendar.parse_multiple(content))
        return calendars[0] if calendars else Calendar()

    def events_between(self, start: date, end: date) -> list:
        calendar = self.load()
        return sorted(
            (event for event in calendar.events if start <= event.begin.date() < end),
            key=lambda event: event.begin,
        )

    def events_on(self, target: date) -> list:
        return self.events_between(target, target + timedelta(days=1))

    def add(
        self,
        name: str,
        start: datetime,
        end: datetime,
        description: str = "",
        location: str = "",
    ) -> None:
        from ics import Event

        if end <= start:
            raise ValueError("Event end must be after its start")
        calendar = self.load()
        calendar.events.add(
            Event(name=name, begin=start, end=end, description=description, location=location)
        )
        self._write(calendar.serialize_iter())

    def _write(self, chunks: Iterable[str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=self.path.parent, prefix=f".{self.path.name}.", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.writelines(chunks)
        temporary.replace(self.path)
