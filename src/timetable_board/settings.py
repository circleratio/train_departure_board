"""Remembering the selected direction between runs."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Sequence

_APP_DIR = "timetable-tools"
_FILE_NAME = "board.json"


def settings_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if os.name == "nt" and appdata:
        return Path(appdata) / _APP_DIR / _FILE_NAME
    return Path.home() / ".config" / _APP_DIR / _FILE_NAME


def load_direction(path: Path, valid_ids: Sequence[str]) -> str:
    """Saved direction id, or the first valid id when the file is missing or invalid."""
    try:
        with open(path, encoding="utf-8") as f:
            value = json.load(f).get("direction")
    except (OSError, ValueError, AttributeError):
        return valid_ids[0]
    return value if value in valid_ids else valid_ids[0]


def save_direction(path: Path, direction_id: str) -> bool:
    """Save the direction id; returns False instead of raising when it cannot be written."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"direction": direction_id}, f, ensure_ascii=False)
        return True
    except OSError:
        return False
