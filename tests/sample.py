"""Small fictional timetable used by the tests instead of the real (undistributed) data."""
from __future__ import annotations

from pathlib import Path

from timetable_core.data import Timetable, load_timetable

SAMPLE_PATH = Path(__file__).resolve().parent / "data" / "sample_timetable.json"


def load_sample() -> Timetable:
    return load_timetable(SAMPLE_PATH)
