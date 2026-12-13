"""What to show on the board (texts and colors), independent of tkinter."""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from datetime import datetime, timedelta

from timetable_core.data import Timetable, Train, TrainType
from timetable_core.query import format_remarks, next_trains

ROWS = 5

@dataclass(frozen=True)
class TypeStyle:
    """How a train type label is drawn: a filled box (fill) or an outlined box (fill=None)."""
    fill: str | None
    outline: str
    text: str


@dataclass(frozen=True)
class Palette:
    """Board colors by role. The data's board_colors overrides these plain LED-style defaults."""
    background: str = "#000000"
    header_bar: str = "#3a3a3a"
    header_text: str = "#ffffff"
    clock: str = "#ffd800"
    column_heading: str = "#ffffff"
    separator: str = "#333333"
    time: str = "#ffd800"
    destination: str = "#ffd800"
    remarks: str = "#ffffff"
    type_text: str = "#ffffff"     # text inside a type box filled with the type's color
    plain_type: str = "#ffffff"    # outline and text of a type without a color
    message: str = "#ffd800"


PALETTE_ROLES = tuple(f.name for f in fields(Palette))


class PaletteError(ValueError):
    """board_colors in the data names a role the board does not know."""


def palette_from(timetable: Timetable) -> Palette:
    unknown = sorted(set(timetable.board_colors) - set(PALETTE_ROLES))
    if unknown:
        raise PaletteError(f"board_colors に使えない項目があります: {', '.join(unknown)}\n"
                           f"使える項目: {', '.join(PALETTE_ROLES)}")
    return Palette(**timetable.board_colors)

# Column headings shown above the train rows, in column order
COLUMN_HEADINGS = ("発車時刻", "種別", "行先", "備考")

DAY_TYPE_LABELS = {"weekday": "平日ダイヤ", "holiday": "土休日ダイヤ"}
END_OF_SERVICE = "本日の運転は終了しました"


@dataclass(frozen=True)
class Row:
    type_label: str
    type_style: TypeStyle
    time: str
    destination: str
    remarks: str


@dataclass(frozen=True)
class Screen:
    direction: str
    day_type: str
    clock: str
    rows: list[Row]
    message: str | None
    offset: str | None = None   # "+10分" while a travel time is applied


def board_time(train: Train) -> str:
    return f"{train.hour}:{train.minute:02d}"


def type_style(train_type: TrainType, palette: Palette) -> TypeStyle:
    """Text in a box filled with the type's color, or an outlined box when the type has none."""
    if train_type.color is None:
        return TypeStyle(fill=None, outline=palette.plain_type, text=palette.plain_type)
    return TypeStyle(fill=train_type.color, outline=train_type.color, text=palette.type_text)


def board_remarks(timetable: Timetable, train: Train) -> str:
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
    """Header label for the travel time added by --offset; None when there is none."""
    return f"+{offset_minutes}分" if offset_minutes else None


def direction_label(timetable: Timetable, direction_id: str) -> str:
    """Direction name for the board: the data's short_name, or its full name."""
    return timetable.direction(direction_id).label


@dataclass(frozen=True)
class TextCandidates:
    """Every distinct text that can appear in each column; used to size the columns."""
    type_labels: list[str]
    destinations: list[str]
    remarks: list[str]
    directions: list[str]


def text_candidates(timetable: Timetable) -> TextCandidates:
    trains = [t for d in timetable.directions for day in d.timetables.values() for t in day]
    return TextCandidates(
        type_labels=list(dict.fromkeys(t.label for t in timetable.train_types)),
        destinations=list(dict.fromkeys(t.destination for t in trains)),
        remarks=list(dict.fromkeys(board_remarks(timetable, t) for t in trains)),
        directions=[d.label for d in timetable.directions],
    )


def build_screen(timetable: Timetable, direction_id: str, now: datetime,
                 palette: Palette = Palette(), offset_minutes: int = 0) -> Screen:
    # Trains, the service day and the day type all follow the time of reaching the platform;
    # the clock keeps showing the actual time
    departures = next_trains(timetable, direction_id, now + timedelta(minutes=offset_minutes), ROWS)
    rows = [
        Row(
            type_label=timetable.train_type(t.type).label,
            type_style=type_style(timetable.train_type(t.type), palette),
            time=board_time(t),
            destination=t.destination,
            remarks=board_remarks(timetable, t),
        )
        for t in departures.trains
    ]
    return Screen(
        direction=direction_label(timetable, direction_id),
        day_type=DAY_TYPE_LABELS[departures.day_type],
        clock=format_clock(now),
        rows=rows,
        message=END_OF_SERVICE if departures.finished else None,
        offset=format_offset(offset_minutes),
    )
