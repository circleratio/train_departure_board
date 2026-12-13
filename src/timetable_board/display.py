"""What to show on the board (texts and colors), independent of tkinter."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from timetable_core.data import Timetable, Train
from timetable_core.query import format_remarks, next_trains

ROWS = 5

TYPE_LABELS = {"特急": "特急", "急行": "急行", "区間急行": "区急", "快速": "快速", "各駅停車": "各停"}


@dataclass(frozen=True)
class TypeStyle:
    """How a train type label is drawn: a filled box (fill) or an outlined box (fill=None)."""
    fill: str | None
    outline: str
    text: str


# Modeled on Keio's departure boards: white text in a colored box; local trains in an outlined box
TYPE_STYLES = {
    "特急": TypeStyle(fill="#e4007f", outline="#e4007f", text="#ffffff"),
    "急行": TypeStyle(fill="#00a040", outline="#00a040", text="#ffffff"),
    "区間急行": TypeStyle(fill="#6fba2c", outline="#6fba2c", text="#ffffff"),
    "快速": TypeStyle(fill="#1c69b8", outline="#1c69b8", text="#ffffff"),
    "各駅停車": TypeStyle(fill=None, outline="#ffffff", text="#ffffff"),
}
DEFAULT_TYPE_STYLE = TypeStyle(fill=None, outline="#ffffff", text="#ffffff")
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

DIRECTION_LABELS = {
    "up": "新宿・都営新宿線方面",
    "down_keio": "京王八王子・高尾山口方面",
    "down_sagamihara": "橋本方面",
}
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


def board_remarks(train: Train) -> str:
    return format_remarks(train).replace("各駅停車", "各停")


def format_clock(now: datetime) -> str:
    return f"{now.hour}:{now.minute:02d}:{now.second:02d}"


def direction_label(timetable: Timetable, direction_id: str) -> str:
    return DIRECTION_LABELS.get(direction_id) or timetable.direction(direction_id).name


def build_screen(timetable: Timetable, direction_id: str, now: datetime) -> Screen:
    departures = next_trains(timetable, direction_id, now, ROWS)
    rows = [
        Row(
            type_label=TYPE_LABELS.get(t.type, t.type),
            type_style=TYPE_STYLES.get(t.type, DEFAULT_TYPE_STYLE),
            time=board_time(t),
            destination=t.destination,
            remarks=board_remarks(t),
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
