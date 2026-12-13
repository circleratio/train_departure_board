"""Initial search criteria shown when the GUI starts."""
from __future__ import annotations

from datetime import datetime, timedelta

from timetable_core.clock import day_type_of, parse_time, service_minutes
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
        day_type=day_type_of(now.date()),
        start=start,
        end=end,
        train_types=frozenset(timetable.train_type_names()),
        starts_here_only=False,
    )
