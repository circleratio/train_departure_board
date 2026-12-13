"""Text lines printed by the CLI, with columns aligned by display width."""
from __future__ import annotations

import unicodedata
from typing import Sequence

from timetable_core.data import Timetable
from timetable_core.departures import COLUMN_HEADINGS, DepartureView

# Between header items, between columns, and between an id and its name
SEPARATOR = "  "


def display_width(text: str) -> int:
    """Columns the text takes in a terminal: Fullwidth and Wide characters count 2, others 1.

    East Asian Ambiguous characters count 1, as Windows Terminal (the Windows 11 default) shows them.
    """
    return sum(2 if unicodedata.east_asian_width(c) in ("F", "W") else 1 for c in text)


def _pad(text: str, width: int, right_aligned: bool) -> str:
    padding = " " * (width - display_width(text))
    return padding + text if right_aligned else text + padding


def format_table(header: Sequence[str], rows: Sequence[Sequence[str]], right_aligned: Sequence[bool]) -> list[str]:
    """Header and rows with every column padded to its widest text; no trailing spaces."""
    table = [list(header), *(list(r) for r in rows)]
    widths = [max(display_width(line[i]) for line in table) for i in range(len(header))]
    return [SEPARATOR.join(_pad(cell, w, right) for cell, w, right in zip(line, widths, right_aligned)).rstrip()
            for line in table]


def format_departures(view: DepartureView) -> list[str]:
    """The lines for one run: header, then column headings and trains, or the end-of-service message."""
    header = SEPARATOR.join(item for item in (view.direction, view.offset, view.day_type, view.clock) if item)
    if view.message:
        return [header, view.message]
    rows = [(r.time, r.type_label, r.destination, r.remarks) for r in view.rows]
    # The departure time is right-aligned, like on the board
    return [header, *format_table(COLUMN_HEADINGS, rows, right_aligned=(True, False, False, False))]


def format_directions(timetable: Timetable) -> list[str]:
    """Lines for --list-directions: each direction's id and name, in data order."""
    return [f"{d.id}{SEPARATOR}{d.name}" for d in timetable.directions]
