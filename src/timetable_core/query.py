"""Filtering trains and formatting their remarks."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from .clock import TimeFormatError, parse_time, service_date, service_minutes, timetable_day_type
from .data import Timetable, Train

ALL_DESTINATIONS = "すべて"

MSG_TIME_ORDER = "終了時刻は開始時刻より後にしてください"


class CriteriaError(ValueError):
    """Invalid search criteria; the message is meant for end users."""


@dataclass(frozen=True)
class Criteria:
    direction_id: str
    destination: str
    day_type: str
    start: str
    end: str
    train_types: frozenset[str]
    starts_here_only: bool


def train_key(train: Train) -> int:
    """Departure time in service-day order (00:05 sorts after 23:59)."""
    return service_minutes(train.hour * 60 + train.minute)


def search(timetable: Timetable, criteria: Criteria) -> list[Train]:
    try:
        start = service_minutes(parse_time(criteria.start))
        end = service_minutes(parse_time(criteria.end))
    except TimeFormatError as e:
        raise CriteriaError(str(e)) from e
    if end < start:
        raise CriteriaError(MSG_TIME_ORDER)

    trains = timetable.direction(criteria.direction_id).timetables[criteria.day_type]
    result = [
        t
        for t in trains
        if start <= train_key(t) <= end
        and (criteria.destination == ALL_DESTINATIONS or t.destination == criteria.destination)
        and t.type in criteria.train_types
        and (t.starts_here or not criteria.starts_here_only)
    ]
    return sorted(result, key=train_key)


STARTS_HERE_LABEL = "当駅始発"


def format_remarks(train: Train) -> str:
    """The train's notes in data order, then "当駅始発" for trains starting here, joined by " / "."""
    parts = list(train.notes)
    if train.starts_here:
        parts.append(STARTS_HERE_LABEL)
    return " / ".join(parts)


@dataclass(frozen=True)
class Departures:
    service_date: date
    day_type: str
    trains: list[Train]
    finished: bool


def next_trains(timetable: Timetable, direction_id: str, now: datetime, count: int) -> Departures:
    """Trains departing strictly after `now` on the current operating day, at most `count`."""
    day = service_date(now)
    day_type = timetable_day_type(day, timetable.holiday_calendar)
    now_seconds = service_minutes(now.hour * 60 + now.minute) * 60 + now.second
    trains = sorted(timetable.direction(direction_id).timetables[day_type], key=train_key)
    upcoming = [t for t in trains if train_key(t) * 60 > now_seconds]
    return Departures(service_date=day, day_type=day_type, trains=upcoming[:count], finished=not upcoming)
