"""Backward-compatible calendar helpers.

New code should use :class:`atlas.calendar_store.CalendarStore` directly.
"""


def load_calendar(file_path):
    from atlas.calendar_store import CalendarStore

    return CalendarStore(file_path).load()


def get_events_for_date(calendar, target_date):
    target = target_date.date()
    return [event for event in calendar.events if event.begin.date() == target]


def print_events(events):
    if not events:
        print("No events found.")
    for event in events:
        print(f"{event.begin} - {event.end}: {event.name}")


def add_event(calendar, name, start, end, description="", location=""):
    from ics import Event

    if end <= start:
        raise ValueError("Event end must be after its start")
    calendar.events.add(Event(name=name, begin=start, end=end, description=description, location=location))
