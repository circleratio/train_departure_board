"""Sources of the current time (the PC clock, or a clock that starts at a given moment) and time options."""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from typing import Callable, Protocol

_NOW_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now()


class OffsetClock:
    """Starts at `start` and advances at real-time speed (unaffected by PC clock changes)."""

    def __init__(self, start: datetime, monotonic: Callable[[], float] = time.monotonic):
        self._start = start
        self._monotonic = monotonic
        self._origin = monotonic()

    def now(self) -> datetime:
        return self._start + timedelta(seconds=self._monotonic() - self._origin)


def parse_now(text: str) -> datetime:
    """Parse "YYYY-MM-DD HH:MM[:SS]"; raises ValueError on bad input."""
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
