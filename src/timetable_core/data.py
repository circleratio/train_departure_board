"""Loading the timetable JSON into typed data structures."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

DAY_TYPES = ("weekday", "holiday")


@dataclass(frozen=True)
class Train:
    time: str
    hour: int
    minute: int
    type: str
    destination: str
    women_only_car: bool
    starts_here: bool
    note: str | None = None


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


def _parse_train(raw: dict) -> Train:
    return Train(
        time=str(raw["time"]),
        hour=int(raw["hour"]),
        minute=int(raw["minute"]),
        type=str(raw["type"]),
        destination=str(raw["destination"]),
        women_only_car=bool(raw["women_only_car"]),
        starts_here=bool(raw["starts_here"]),
        note=raw.get("note"),
    )


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


def _parse_train_types(raw_types: list, directions: list[Direction]) -> list[TrainType]:
    """Defined train types in data order, followed by types that trains use without a definition."""
    defined = []
    for t in raw_types:
        color = t.get("color")
        if color is not None and not (isinstance(color, str) and _COLOR.fullmatch(color)):
            raise ValueError(f"種別 {t.get('name')} の color は #rrggbb 形式で書いてください: {color}")
        defined.append(TrainType(name=str(t["name"]), short_name=str(t.get("short_name") or ""), color=color))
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


def load_timetable(path: Path) -> Timetable:
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except OSError as e:
        raise TimetableLoadError(f"時刻表ファイルを開けません: {path}\n{e.strerror or e}") from e
    except json.JSONDecodeError as e:
        raise TimetableLoadError(f"時刻表ファイルの JSON が正しくありません: {path}\n{e}") from e

    try:
        directions = [
            Direction(
                id=str(d["id"]),
                name=str(d["name"]),
                timetables={day: [_parse_train(t) for t in d["timetables"][day]] for day in DAY_TYPES},
                short_name=str(d.get("short_name") or ""),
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
        return Timetable(station=str(raw["station"]), directions=directions, train_types=train_types,
                         board_colors=board_colors)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        detail = f"項目 {e} がありません" if isinstance(e, KeyError) else str(e)
        raise TimetableLoadError(f"時刻表ファイルの形式が正しくありません: {path}\n{detail}") from e
