"""Loading the timetable JSON into typed data structures."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .holidays import HolidayCalendar

DAY_TYPES = ("weekday", "holiday")


@dataclass(frozen=True)
class Train:
    time: str
    hour: int
    minute: int
    type: str
    destination: str
    starts_here: bool = False
    # Free-text notes in display order (e.g. "新線新宿から各駅停車", "女性専用車")
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Direction:
    id: str
    name: str
    timetables: dict[str, list[Train]]
    short_name: str = ""

    @property
    def label(self) -> str:
        """Short name for compact displays, falling back to the full name."""
        return self.short_name or self.name

    def destinations(self) -> list[str]:
        """Return destinations in this direction, most frequent first, without duplicates."""
        counts = Counter(t.destination for day in DAY_TYPES for t in self.timetables.get(day, []))
        return [dest for dest, _ in counts.most_common()]


@dataclass(frozen=True)
class TrainType:
    name: str
    short_name: str = ""
    color: str | None = None   # "#rrggbb"; None means no specific color

    @property
    def label(self) -> str:
        """Short name for compact displays, falling back to the full name."""
        return self.short_name or self.name


@dataclass(frozen=True)
class Timetable:
    station: str
    directions: list[Direction]
    # Every type used by the trains: defined types in data order, then undefined ones
    train_types: list[TrainType] = field(default_factory=list)
    # Colors for the departure board by role name ("#rrggbb"); the board defines the roles
    board_colors: dict[str, str] = field(default_factory=dict)
    holiday_calendar: HolidayCalendar = field(default_factory=HolidayCalendar)

    def direction(self, direction_id: str) -> Direction:
        for d in self.directions:
            if d.id == direction_id:
                return d
        raise KeyError(direction_id)

    def train_type(self, name: str) -> TrainType:
        """Definition of a train type; a bare TrainType when the data does not define it."""
        for t in self.train_types:
            if t.name == name:
                return t
        return TrainType(name)

    def train_type_names(self) -> list[str]:
        return [t.name for t in self.train_types]


class TimetableLoadError(Exception):
    """Raised when the timetable JSON cannot be loaded."""


def default_json_path() -> Path:
    # src/timetable_core/data.py -> <project root>/data/timetable_default.json
    return Path(__file__).resolve().parents[2] / "data" / "timetable_default.json"


def _parse_bool(value, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} は true か false で書いてください: {value}")
    return value


def _parse_notes(value) -> tuple[str, ...]:
    if not (isinstance(value, list) and all(isinstance(n, str) for n in value)):
        raise ValueError(f"notes は文字列の配列で書いてください: {value}")
    return tuple(n for n in value if n)


def _parse_str(value, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} は文字列で書いてください: {value}")
    return value


def _parse_optional_str(value, name: str) -> str:
    """An optional text item: omitted or null becomes ""."""
    return "" if value is None else _parse_str(value, name)


def _parse_int(value, name: str) -> int:
    # bool is a subclass of int, so reject it explicitly
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"電車の {name} は整数で書いてください: {value}")
    return value


# ASCII digits only: \d would also match full-width digits such as "０７"
_TRAIN_TIME = re.compile(r"([0-9]{2}):([0-9]{2})")


def _parse_train(raw: dict) -> Train:
    time, hour, minute = raw["time"], _parse_int(raw["hour"], "hour"), _parse_int(raw["minute"], "minute")
    m = _TRAIN_TIME.fullmatch(time) if isinstance(time, str) else None
    if not (m and int(m[1]) < 24 and int(m[2]) < 60):
        raise ValueError(f"電車の time は HH:MM 形式で書いてください: {time}")
    # "time" is shown by the search tool, hour/minute order the trains and feed the board
    if (int(m[1]), int(m[2])) != (hour, minute):
        raise ValueError(f"電車の time と hour・minute が一致しません: {time} / {hour}:{minute:02d}")
    return Train(
        time=time,
        hour=hour,
        minute=minute,
        type=_parse_str(raw["type"], "電車の type"),
        destination=_parse_str(raw["destination"], "電車の destination"),
        starts_here=_parse_bool(raw.get("starts_here", False), "starts_here"),
        notes=_parse_notes(raw.get("notes", [])),
    )


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


def _parse_train_types(raw_types: list, directions: list[Direction]) -> list[TrainType]:
    """Defined train types in data order, followed by types that trains use without a definition."""
    defined = []
    for t in raw_types:
        color = t.get("color")
        if color is not None and not (isinstance(color, str) and _COLOR.fullmatch(color)):
            raise ValueError(f"種別 {t.get('name')} の color は #rrggbb 形式で書いてください: {color}")
        defined.append(TrainType(name=_parse_str(t["name"], "種別の name"),
                                 short_name=_parse_optional_str(t.get("short_name"), "種別の short_name"),
                                 color=color))
    names = [t.name for t in defined]
    duplicated = sorted({n for n in names if names.count(n) > 1})
    if duplicated:
        raise ValueError(f"種別の name が重複しています: {', '.join(duplicated)}")

    used = dict.fromkeys(train.type for d in directions for day in DAY_TYPES for train in d.timetables[day])
    return defined + [TrainType(name) for name in used if name not in names]


def _parse_board_colors(raw_colors) -> dict[str, str]:
    if not isinstance(raw_colors, dict):
        raise ValueError("board_colors は {\"項目\": \"#rrggbb\"} の形で書いてください")
    for key, color in raw_colors.items():
        if not (isinstance(color, str) and _COLOR.fullmatch(color)):
            raise ValueError(f"board_colors の {key} は #rrggbb 形式で書いてください: {color}")
    return dict(raw_colors)


_MONTH_DAY = re.compile(r"([0-9]{2})-([0-9]{2})")


def _parse_month_day(text) -> tuple[int, int]:
    m = _MONTH_DAY.fullmatch(text) if isinstance(text, str) else None
    try:
        if m is None:
            raise ValueError
        month, day = int(m.group(1)), int(m.group(2))
        date(2000, month, day)  # a leap year, so that 02-29 is accepted
    except ValueError:
        raise ValueError(f"holiday_calendar の期間は MM-DD 形式の日付で書いてください: {text}") from None
    return month, day


def _parse_holiday_calendar(raw_calendar) -> HolidayCalendar:
    if not isinstance(raw_calendar, dict):
        raise ValueError("holiday_calendar はオブジェクトで書いてください")
    national = raw_calendar.get("national_holidays", True)
    if not isinstance(national, bool):
        raise ValueError("holiday_calendar の national_holidays は true か false で書いてください")
    periods = tuple((_parse_month_day(p["from"]), _parse_month_day(p["to"]))
                    for p in raw_calendar.get("periods", []))
    dates = set()
    for text in raw_calendar.get("dates", []):
        try:
            dates.add(date.fromisoformat(text) if isinstance(text, str) and len(text) == 10 else None)
        except ValueError:
            dates.add(None)
        if None in dates:
            raise ValueError(f"holiday_calendar の dates は YYYY-MM-DD 形式の日付で書いてください: {text}")
    return HolidayCalendar(national_holidays=national, periods=periods, dates=frozenset(dates))


def load_timetable(path: Path) -> Timetable:
    try:
        # utf-8-sig also accepts a BOM, which Windows tools (PowerShell 5.1, older Notepad) often write
        with open(path, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except OSError as e:
        raise TimetableLoadError(f"時刻表ファイルを開けません: {path}\n{e.strerror or e}") from e
    except json.JSONDecodeError as e:
        raise TimetableLoadError(f"時刻表ファイルの JSON が正しくありません: {path}\n{e}") from e

    try:
        directions = [
            Direction(
                id=_parse_str(d["id"], "方面の id"),
                name=_parse_str(d["name"], "方面の name"),
                timetables={day: [_parse_train(t) for t in d["timetables"][day]] for day in DAY_TYPES},
                short_name=_parse_optional_str(d.get("short_name"), "方面の short_name"),
            )
            for d in raw["directions"]
        ]
        if not directions:
            raise ValueError("directions が空です")
        # Directions are defined only by the data, so their ids must identify them uniquely
        ids = [d.id for d in directions]
        duplicated = sorted({i for i in ids if ids.count(i) > 1})
        if duplicated:
            raise ValueError(f"方面の id が重複しています: {', '.join(duplicated)}")
        if any(not i for i in ids):
            raise ValueError("方面の id が空です")
        train_types = _parse_train_types(raw.get("train_types") or [], directions)
        board_colors = _parse_board_colors(raw.get("board_colors") or {})
        holiday_calendar = _parse_holiday_calendar(raw.get("holiday_calendar") or {})
        return Timetable(station=_parse_str(raw["station"], "station"), directions=directions,
                         train_types=train_types,
                         board_colors=board_colors, holiday_calendar=holiday_calendar)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        detail = f"項目 {e} がありません" if isinstance(e, KeyError) else str(e)
        raise TimetableLoadError(f"時刻表ファイルの形式が正しくありません: {path}\n{detail}") from e
