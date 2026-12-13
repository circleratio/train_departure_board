"""Loading the timetable JSON into typed data structures."""
from __future__ import annotations

import json
import re
from collections import Counter
from contextlib import contextmanager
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


@contextmanager
def _at(where: str):
    """Prefix errors raised inside with their location in the data, e.g. "方面 up の平日の 3 本目（07:43）"."""
    try:
        yield
    except KeyError as e:
        raise ValueError(f"{where}: 項目 {e} がありません") from None
    except ValueError as e:
        raise ValueError(f"{where}: {e}") from None


def _optional(raw: dict, key: str, default):
    """An optional item: omitted or null gives the default (see data-format.md)."""
    value = raw.get(key)
    return default if value is None else value


def _parse_object(value, name: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{name} はオブジェクトで書いてください: {value}")
    return value


def _parse_list(value, name: str) -> list:
    if not isinstance(value, list):
        raise ValueError(f"{name} は配列で書いてください: {value}")
    return value


def _parse_bool(value, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} は true か false で書いてください: {value}")
    return value


def _parse_notes(value) -> tuple[str, ...]:
    if not (isinstance(value, list) and all(isinstance(n, str) for n in value)):
        raise ValueError(f"notes は文字列の配列で書いてください: {value}")
    return tuple(n for n in value if n)


def _parse_str(value, name: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} は文字列で書いてください: {value}")
    if not value and not allow_empty:
        raise ValueError(f"{name} は空にできません")
    return value


def _parse_optional_str(value, name: str) -> str:
    """An optional text item: omitted, null or "" becomes ""."""
    return "" if value is None else _parse_str(value, name, allow_empty=True)


def _check_keys(obj: dict, allowed: tuple[str, ...], name: str) -> None:
    """Reject misspelled item names, which would otherwise be ignored silently."""
    unknown = sorted(set(obj) - set(allowed))
    if unknown:
        raise ValueError(f"{name} に使えない項目があります: {', '.join(unknown)}（使える項目: {', '.join(allowed)}）")


def _parse_int(value, name: str) -> int:
    # bool is a subclass of int, so reject it explicitly
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} は整数で書いてください: {value}")
    return value


# ASCII digits only: \d would also match full-width digits such as "０７"
_TRAIN_TIME = re.compile(r"([0-9]{2}):([0-9]{2})")

_DAY_LABELS = {"weekday": "平日", "holiday": "土休日"}


def _parse_train(raw: dict) -> Train:
    time, hour, minute = raw["time"], _parse_int(raw["hour"], "hour"), _parse_int(raw["minute"], "minute")
    m = _TRAIN_TIME.fullmatch(time) if isinstance(time, str) else None
    if not (m and int(m[1]) < 24 and int(m[2]) < 60):
        raise ValueError(f"time は HH:MM 形式で書いてください: {time}")
    # "time" is shown by the search tool, hour/minute order the trains and feed the board
    if (int(m[1]), int(m[2])) != (hour, minute):
        raise ValueError(f"time と hour・minute が一致しません: {time} / {hour}:{minute:02d}")
    return Train(
        time=time,
        hour=hour,
        minute=minute,
        type=_parse_str(raw["type"], "type"),
        destination=_parse_str(raw["destination"], "destination"),
        starts_here=_parse_bool(_optional(raw, "starts_here", False), "starts_here"),
        notes=_parse_notes(_optional(raw, "notes", [])),
    )


def _parse_direction(index: int, raw) -> Direction:
    where = f"方面 {index} 番目"
    if isinstance(raw, dict) and isinstance(raw.get("id"), str):
        where += f"（id: {raw['id']}）"
    with _at(where):
        raw = _parse_object(raw, "方面")
        direction_id = _parse_str(raw["id"], "id")
        name = _parse_str(raw["name"], "name")
        short_name = _parse_optional_str(raw.get("short_name"), "short_name")
        raw_timetables = _parse_object(raw["timetables"], "timetables")
        raw_days = {day: _parse_list(raw_timetables[day], f"timetables の {day}") for day in DAY_TYPES}

    timetables = {}
    for day, raw_trains in raw_days.items():
        trains = []
        for i, t in enumerate(raw_trains, start=1):
            # Only the innermost unit gets a location, so messages do not nest
            where = f"方面 {direction_id} の{_DAY_LABELS[day]}の {i} 本目"
            if isinstance(t, dict) and isinstance(t.get("time"), str):
                where += f"（{t['time']}）"
            with _at(where):
                trains.append(_parse_train(_parse_object(t, "電車")))
        timetables[day] = trains
    return Direction(id=direction_id, name=name, timetables=timetables, short_name=short_name)


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


def _parse_train_types(raw_types, directions: list[Direction]) -> list[TrainType]:
    """Defined train types in data order, followed by types that trains use without a definition."""
    defined = []
    for i, t in enumerate(_parse_list(raw_types, "train_types"), start=1):
        with _at(f"train_types の {i} 番目"):
            t = _parse_object(t, "種別")
            color = _optional(t, "color", None)
            if color is not None and not (isinstance(color, str) and _COLOR.fullmatch(color)):
                raise ValueError(f"color は #rrggbb 形式で書いてください: {color}")
            defined.append(TrainType(name=_parse_str(t["name"], "name"),
                                     short_name=_parse_optional_str(t.get("short_name"), "short_name"),
                                     color=color))
    names = [t.name for t in defined]
    duplicated = sorted({n for n in names if names.count(n) > 1})
    if duplicated:
        raise ValueError(f"種別の name が重複しています: {', '.join(duplicated)}")

    used = dict.fromkeys(train.type for d in directions for day in DAY_TYPES for train in d.timetables[day])
    return defined + [TrainType(name) for name in used if name not in names]


def _parse_board_colors(raw_colors) -> dict[str, str]:
    colors = _parse_object(raw_colors, "board_colors")
    for key, color in colors.items():
        if not (isinstance(color, str) and _COLOR.fullmatch(color)):
            raise ValueError(f"board_colors の {key} は #rrggbb 形式で書いてください: {color}")
    return dict(colors)


# ASCII digits only, as for train times
_MONTH_DAY = re.compile(r"([0-9]{2})-([0-9]{2})")


def _parse_month_day(text) -> tuple[int, int]:
    m = _MONTH_DAY.fullmatch(text) if isinstance(text, str) else None
    try:
        if m is None:
            raise ValueError
        month, day = int(m.group(1)), int(m.group(2))
        date(2000, month, day)  # a leap year, so that 02-29 is accepted
    except ValueError:
        raise ValueError(f"期間は MM-DD 形式の日付で書いてください: {text}") from None
    return month, day


# ASCII digits only; date.fromisoformat alone also accepts e.g. "2027-W18-4" on Python 3.11+
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _parse_date(text) -> date:
    try:
        if isinstance(text, str) and _DATE.fullmatch(text):
            return date.fromisoformat(text)
    except ValueError:
        pass
    raise ValueError(f"holiday_calendar の dates は YYYY-MM-DD 形式の日付で書いてください: {text}")


def _parse_holiday_calendar(raw_calendar) -> HolidayCalendar:
    calendar = _parse_object(raw_calendar, "holiday_calendar")
    # A misspelled key would silently run e.g. the year-end holidays on the weekday timetable
    _check_keys(calendar, ("national_holidays", "periods", "dates"), "holiday_calendar")
    national = _parse_bool(_optional(calendar, "national_holidays", True), "holiday_calendar の national_holidays")
    periods = []
    for i, p in enumerate(_parse_list(_optional(calendar, "periods", []), "holiday_calendar の periods"), start=1):
        with _at(f"holiday_calendar の periods の {i} 番目"):
            p = _parse_object(p, "期間")
            _check_keys(p, ("from", "to"), "期間")
            periods.append((_parse_month_day(p["from"]), _parse_month_day(p["to"])))
    dates = frozenset(_parse_date(text) for text in _parse_list(_optional(calendar, "dates", []),
                                                                 "holiday_calendar の dates"))
    return HolidayCalendar(national_holidays=national, periods=tuple(periods), dates=dates)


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
        raw = _parse_object(raw, "時刻表ファイルの全体")
        station = _parse_str(raw["station"], "station")
        directions = [_parse_direction(i, d)
                      for i, d in enumerate(_parse_list(raw["directions"], "directions"), start=1)]
        if not directions:
            raise ValueError("directions が空です")
        # Directions are defined only by the data, so their ids must identify them uniquely
        ids = [d.id for d in directions]
        duplicated = sorted({i for i in ids if ids.count(i) > 1})
        if duplicated:
            raise ValueError(f"方面の id が重複しています: {', '.join(duplicated)}")
        train_types = _parse_train_types(_optional(raw, "train_types", []), directions)
        board_colors = _parse_board_colors(_optional(raw, "board_colors", {}))
        holiday_calendar = _parse_holiday_calendar(_optional(raw, "holiday_calendar", {}))
        return Timetable(station=station, directions=directions, train_types=train_types,
                         board_colors=board_colors, holiday_calendar=holiday_calendar)
    except KeyError as e:
        raise TimetableLoadError(f"時刻表ファイルの形式が正しくありません: {path}\n項目 {e} がありません") from e
    except (TypeError, ValueError, AttributeError) as e:
        # TypeError / AttributeError are a safety net; the checks above should report type errors in Japanese
        raise TimetableLoadError(f"時刻表ファイルの形式が正しくありません: {path}\n{e}") from e
