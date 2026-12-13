"""Initial search criteria and choices shown when the GUI starts."""
from __future__ import annotations

from datetime import datetime, timedelta

from timetable_core.clock import parse_time, service_date, service_minutes, timetable_day_type
from timetable_core.data import Timetable
from timetable_core.query import ALL_DESTINATIONS, Criteria


def default_criteria(timetable: Timetable, now: datetime) -> Criteria:
    start = now.strftime("%H:%M")
    end = (now + timedelta(hours=1)).strftime("%H:%M")
    # Keep the default range inside one service day (e.g. 03:30 -> 03:59, not 04:30)
    if service_minutes(parse_time(end)) < service_minutes(parse_time(start)):
        end = "03:59"
    return Criteria(
        direction_id=timetable.directions[0].id,
        destination=ALL_DESTINATIONS,
        # Same rule as the departure board: operating day (before 04:00 is the previous day),
        # weekends and the holidays defined by the data
        day_type=timetable_day_type(service_date(now), timetable.holiday_calendar),
        start=start,
        end=end,
        train_types=frozenset(timetable.train_type_names()),
        starts_here_only=False,
    )


def direction_choices(timetable: Timetable) -> list[str]:
    """Direction names for the combobox, in data order.

    The combobox identifies the selection by its text, so a name shared by several
    directions gets the direction id appended to keep every choice distinct.
    """
    names = [d.name for d in timetable.directions]
    return [f"{d.name}（{d.id}）" if names.count(d.name) > 1 else d.name for d in timetable.directions]
