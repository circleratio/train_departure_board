"""Board-specific parts of what to show (colors, row count, layout samples), independent of tkinter.

The texts themselves come from timetable_core.departures, shared with the CLI.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import datetime

from timetable_core.data import Timetable, TrainType
from timetable_core.departures import build_departures, departure_remarks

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


def type_style(train_type: TrainType, palette: Palette) -> TypeStyle:
    """Text in a box filled with the type's color, or an outlined box when the type has none."""
    if train_type.color is None:
        return TypeStyle(fill=None, outline=palette.plain_type, text=palette.plain_type)
    return TypeStyle(fill=train_type.color, outline=train_type.color, text=palette.type_text)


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
        remarks=list(dict.fromkeys(departure_remarks(timetable, t) for t in trains)),
        directions=[d.label for d in timetable.directions],
    )


def build_screen(timetable: Timetable, direction_id: str, now: datetime,
                 palette: Palette = Palette(), offset_minutes: int = 0) -> Screen:
    """The shared departure texts for ROWS trains, plus the color of each type box."""
    view = build_departures(timetable, direction_id, now, ROWS, offset_minutes)
    rows = [
        Row(
            type_label=r.type_label,
            type_style=type_style(timetable.train_type(r.type_name), palette),
            time=r.time,
            destination=r.destination,
            remarks=r.remarks,
        )
        for r in view.rows
    ]
    return Screen(direction=view.direction, day_type=view.day_type, clock=view.clock,
                  rows=rows, message=view.message, offset=view.offset)
