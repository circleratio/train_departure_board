"""What to show on the board (texts and colors), independent of tkinter."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from timetable_core.data import Timetable, Train, TrainType
from timetable_core.query import format_remarks, next_trains

ROWS = 5

@dataclass(frozen=True)
class TypeStyle:
    """How a train type label is drawn: a filled box (fill) or an outlined box (fill=None)."""
    fill: str | None
    outline: str
    text: str


TYPE_TEXT_COLOR = "#ffffff"
# Types without a color in the data are drawn as an outlined box
DEFAULT_TYPE_STYLE = TypeStyle(fill=None, outline=TYPE_TEXT_COLOR, text=TYPE_TEXT_COLOR)
TIME_COLOR = "#ffd800"
DEST_COLOR = "#ffd800"
REMARKS_COLOR = "#ffffff"
HEADER_COLOR = "#ffffff"
HEADER_BAR = "#3a3a3a"
CLOCK_COLOR = "#ffd800"
MESSAGE_COLOR = "#ffd800"
SEPARATOR_COLOR = "#333333"
COLUMN_HEADING_COLOR = "#ffffff"
BACKGROUND = "#000000"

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


def board_time(train: Train) -> str:
    return f"{train.hour}:{train.minute:02d}"


def type_style(train_type: TrainType) -> TypeStyle:
    """White text in a box filled with the type's color, or an outlined box when it has none."""
    if train_type.color is None:
        return DEFAULT_TYPE_STYLE
    return TypeStyle(fill=train_type.color, outline=train_type.color, text=TYPE_TEXT_COLOR)


def board_remarks(timetable: Timetable, train: Train) -> str:
    """Remarks with type names shortened as defined in the data (e.g. 各駅停車 -> 各停)."""
    text = format_remarks(train)
    # Longest names first so that a name containing another one is replaced as a whole
    for t in sorted(timetable.train_types, key=lambda t: len(t.name), reverse=True):
        if t.short_name:
            text = text.replace(t.name, t.short_name)
    return text


def format_clock(now: datetime) -> str:
    return f"{now.hour}:{now.minute:02d}:{now.second:02d}"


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


def build_screen(timetable: Timetable, direction_id: str, now: datetime) -> Screen:
    departures = next_trains(timetable, direction_id, now, ROWS)
    rows = [
        Row(
            type_label=timetable.train_type(t.type).label,
            type_style=type_style(timetable.train_type(t.type)),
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
    )
