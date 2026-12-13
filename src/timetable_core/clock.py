"""Time handling shared by all apps: "HH:MM" parsing, service-day ordering, day type."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from .holidays import is_national_holiday, is_year_end_period

SERVICE_DAY_START = 4 * 60  # service day boundary (04:00) in minutes

MSG_TIME_FORMAT = "時刻は HH:MM 形式で入力してください"

_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


class TimeFormatError(ValueError):
    """The text is not a valid "HH:MM" time; the message is meant for end users."""


def parse_time(text: str) -> int:
    """Convert "HH:MM" to minutes since 0:00."""
    m = _TIME_RE.fullmatch(text.strip())
    if not m:
        raise TimeFormatError(MSG_TIME_FORMAT)
    hour, minute = int(m.group(1)), int(m.group(2))
    if hour > 23 or minute > 59:
        raise TimeFormatError(MSG_TIME_FORMAT)
    return hour * 60 + minute


def service_minutes(minutes: int) -> int:
    """Sort key in service-day order: times before 04:00 belong to the previous day."""
    return minutes + 24 * 60 if minutes < SERVICE_DAY_START else minutes


def day_type_of(d: date) -> str:
    """Timetable day type by weekday only (Saturday/Sunday). Public holidays are not detected."""
    return "holiday" if d.weekday() >= 5 else "weekday"


def service_date(now: datetime) -> date:
    """Operating day: times before 04:00 belong to the previous day."""
    return (now - timedelta(minutes=SERVICE_DAY_START)).date()


def timetable_day_type(d: date) -> str:
    """Timetable day type including the year-end period and national holidays."""
    if d.weekday() >= 5 or is_year_end_period(d) or is_national_holiday(d):
        return "holiday"
    return "weekday"
