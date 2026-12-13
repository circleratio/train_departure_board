"""What to show for the next departures, shared by the departure board and the CLI.

Which trains to show and the text of every item (time, type, remarks, day type, clock,
travel time, end-of-service message). Colors and layout are up to each app.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from .data import Timetable, Train
from .query import format_remarks, next_trains

# Column headings in column order
COLUMN_HEADINGS = ("発車時刻", "種別", "行先", "備考")

DAY_TYPE_LABELS = {"weekday": "平日ダイヤ", "holiday": "土休日ダイヤ"}
END_OF_SERVICE = "本日の運転は終了しました"


@dataclass(frozen=True)
class DepartureRow:
    time: str          # "7:43"
    type_name: str     # the train type's name in the data (the board looks up its color)
    type_label: str    # short name, or the name when there is none
    destination: str
    remarks: str


@dataclass(frozen=True)
class DepartureView:
    direction: str             # short direction name, or the full name
    day_type: str              # a DAY_TYPE_LABELS value
    clock: str                 # the actual time "H:MM:SS" (without the travel time)
    offset: str | None         # "+10分" while a travel time is applied
    rows: list[DepartureRow]
    message: str | None        # END_OF_SERVICE when no train is left


def departure_time(train: Train) -> str:
    """Departure time without a leading zero: "07:43" -> "7:43"."""
    return f"{train.hour}:{train.minute:02d}"


def departure_remarks(timetable: Timetable, train: Train) -> str:
    """Remarks whose notes have type names shortened as defined in the data (e.g. 各駅停車 -> 各停)."""
    # Longest names first so that a name containing another one is replaced as a whole
    shortenings = [(t.name, t.short_name)
                   for t in sorted(timetable.train_types, key=lambda t: len(t.name), reverse=True)
                   if t.short_name]

    def shorten(note: str) -> str:
        for name, short_name in shortenings:
            note = note.replace(name, short_name)
        return note

    # Only the notes are shortened; "当駅始発" is added afterwards as is
    return format_remarks(replace(train, notes=tuple(shorten(n) for n in train.notes)))


def format_clock(now: datetime) -> str:
    return f"{now.hour}:{now.minute:02d}:{now.second:02d}"


def format_offset(offset_minutes: int) -> str | None:
    """Label for the travel time added by --offset; None when there is none."""
    return f"+{offset_minutes}分" if offset_minutes else None


def build_departures(timetable: Timetable, direction_id: str, now: datetime, count: int,
                     offset_minutes: int = 0) -> DepartureView:
    """Up to `count` trains departing after now + offset_minutes, with the header texts."""
    # Trains, the service day and the day type all follow the time of reaching the platform;
    # the clock keeps showing the actual time
    departures = next_trains(timetable, direction_id, now + timedelta(minutes=offset_minutes), count)
    rows = [
        DepartureRow(
            time=departure_time(t),
            type_name=t.type,
            type_label=timetable.train_type(t.type).label,
            destination=t.destination,
            remarks=departure_remarks(timetable, t),
        )
        for t in departures.trains
    ]
    return DepartureView(
        direction=timetable.direction(direction_id).label,
        day_type=DAY_TYPE_LABELS[departures.day_type],
        clock=format_clock(now),
        offset=format_offset(offset_minutes),
        rows=rows,
        message=END_OF_SERVICE if departures.finished else None,
    )
