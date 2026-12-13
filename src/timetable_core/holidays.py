"""Japanese national holidays computed from the rules (no data file), and the holiday
calendar (which days run on the Saturday/holiday timetable) defined by the timetable data.

Follows the current National Holiday Act. Correct for 2022 onward; one-off historical
exceptions (e.g. the 2020/2021 Olympic moves) are not handled.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

_FIXED = (
    (1, 1, "元日"),
    (2, 11, "建国記念の日"),
    (2, 23, "天皇誕生日"),
    (4, 29, "昭和の日"),
    (5, 3, "憲法記念日"),
    (5, 4, "みどりの日"),
    (5, 5, "こどもの日"),
    (8, 11, "山の日"),
    (11, 3, "文化の日"),
    (11, 23, "勤労感謝の日"),
)
# (month, nth Monday, name)
_HAPPY_MONDAYS = (
    (1, 2, "成人の日"),
    (7, 3, "海の日"),
    (9, 3, "敬老の日"),
    (10, 2, "スポーツの日"),
)


def vernal_equinox_day(year: int) -> int:
    """Day of March of the Vernal Equinox Day (valid 1980-2099)."""
    return int(20.8431 + 0.242194 * (year - 1980) - (year - 1980) // 4)


def autumnal_equinox_day(year: int) -> int:
    """Day of September of the Autumnal Equinox Day (valid 1980-2099)."""
    return int(23.2488 + 0.242194 * (year - 1980) - (year - 1980) // 4)


def _nth_monday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (0 - first.weekday()) % 7  # Monday is 0
    return first + timedelta(days=offset + 7 * (n - 1))


@lru_cache(maxsize=None)
def _holidays_cached(year: int) -> tuple[tuple[date, str], ...]:
    base: dict[date, str] = {date(year, m, d): name for m, d, name in _FIXED}
    for month, n, name in _HAPPY_MONDAYS:
        base[_nth_monday(year, month, n)] = name
    base[date(year, 3, vernal_equinox_day(year))] = "春分の日"
    base[date(year, 9, autumnal_equinox_day(year))] = "秋分の日"

    result = dict(base)
    # Citizens' holiday: a non-holiday sandwiched between two national holidays
    for d in base:
        mid = d + timedelta(days=1)
        if mid not in base and (mid + timedelta(days=1)) in base:
            result[mid] = "国民の休日"
    # Substitute holiday: the first non-holiday on or after a holiday that falls on Sunday
    for d in sorted(base):
        if d.weekday() == 6:
            sub = d + timedelta(days=1)
            while sub in result:
                sub += timedelta(days=1)
            result[sub] = "振替休日"
    return tuple(sorted(result.items()))


def national_holidays(year: int) -> dict[date, str]:
    """National holidays of `year` (including substitute and citizens' holidays) with names."""
    return dict(_holidays_cached(year))


def is_national_holiday(d: date) -> bool:
    return any(day == d for day, _ in _holidays_cached(d.year))


MonthDay = tuple[int, int]   # (month, day)


@dataclass(frozen=True)
class HolidayCalendar:
    """Days (besides weekends) that run on the Saturday/holiday timetable, as defined by the data."""
    national_holidays: bool = True
    # Periods repeating every year, inclusive; a period may wrap the year end (12-30 .. 01-03)
    periods: tuple[tuple[MonthDay, MonthDay], ...] = ()
    dates: frozenset[date] = field(default_factory=frozenset)

    def in_periods(self, d: date) -> bool:
        md = (d.month, d.day)
        for start, end in self.periods:
            if start <= end:
                if start <= md <= end:
                    return True
            elif md >= start or md <= end:
                return True
        return False

    def is_holiday(self, d: date) -> bool:
        """True for days other than weekends that use the Saturday/holiday timetable."""
        return (self.in_periods(d) or d in self.dates
                or (self.national_holidays and is_national_holiday(d)))
