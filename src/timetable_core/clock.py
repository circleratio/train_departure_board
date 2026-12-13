"""Time handling shared by all apps: "HH:MM" parsing, service-day ordering, day type, time options."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from .holidays import HolidayCalendar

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


def service_date(now: datetime) -> date:
    """Operating day: times before 04:00 belong to the previous day."""
    return (now - timedelta(minutes=SERVICE_DAY_START)).date()


def timetable_day_type(d: date, calendar: HolidayCalendar = HolidayCalendar()) -> str:
    """Timetable day type: weekends and the calendar's holidays use the holiday timetable."""
    if d.weekday() >= 5 or calendar.is_holiday(d):
        return "holiday"
    return "weekday"


# ---- command-line options shared by the board and the CLI ----

_NOW_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")


def parse_now(text: str) -> datetime:
    """Parse the --now value "YYYY-MM-DD HH:MM[:SS]"; raises ValueError on bad input."""
    for fmt in _NOW_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(f"日時は \"YYYY-MM-DD HH:MM\" または \"YYYY-MM-DD HH:MM:SS\" の形式で指定してください: {text}")


MAX_OFFSET_MINUTES = 120

# ASCII digits only (str.isdigit and int() also accept full-width digits)
_OFFSET = re.compile(r"[0-9]+")


def parse_offset(text: str) -> int:
    """Parse the --offset value: whole minutes from 0 to MAX_OFFSET_MINUTES; raises ValueError otherwise."""
    value = text.strip()
    if _OFFSET.fullmatch(value) and int(value) <= MAX_OFFSET_MINUTES:
        return int(value)
    raise ValueError(f"移動時間は 0〜{MAX_OFFSET_MINUTES} の整数（分）で指定してください: {text}")
