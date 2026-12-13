"""Loading the timetable JSON into typed data structures."""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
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
class Timetable:
    station: str
    directions: list[Direction]

    def direction(self, direction_id: str) -> Direction:
        for d in self.directions:
            if d.id == direction_id:
                return d
        raise KeyError(direction_id)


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
        return Timetable(station=str(raw["station"]), directions=directions)
    except (KeyError, TypeError, ValueError) as e:
        detail = f"項目 {e} がありません" if isinstance(e, KeyError) else str(e)
        raise TimetableLoadError(f"時刻表ファイルの形式が正しくありません: {path}\n{detail}") from e
