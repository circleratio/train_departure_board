"""Sources of the current time: the PC clock, or a clock that starts at a given moment."""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Callable, Protocol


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
