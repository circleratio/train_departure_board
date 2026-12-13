"""Entry point: python -m timetable_cli [--direction ID] [--offset MINUTES] [--count N] [--now ...]"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import timetable_core
from timetable_core.clock import MAX_OFFSET_MINUTES, parse_now, parse_offset
from timetable_core.data import TimetableLoadError, default_json_path, load_timetable
from timetable_core.departures import build_departures

from .output import format_departures, format_directions

MAX_COUNT = 100
DEFAULT_COUNT = 5

# ASCII digits only (int() also accepts full-width digits)
_COUNT = re.compile(r"[0-9]+")


def parse_count(text: str) -> int:
    """Parse the --count value: a whole number from 1 to MAX_COUNT; raises ValueError otherwise."""
    value = text.strip()
    if _COUNT.fullmatch(value) and 1 <= int(value) <= MAX_COUNT:
        return int(value)
    raise ValueError(f"本数は 1〜{MAX_COUNT} の整数で指定してください: {text}")


def _argument_type(parse):
    """Wrap a parser so that argparse reports its ValueError message and exits with code 2."""
    def convert(text: str):
        try:
            return parse(text)
        except ValueError as e:
            raise argparse.ArgumentTypeError(str(e)) from e
    return convert


def _use_utf8_output() -> None:
    """Always write UTF-8 with "\\n", whatever the console or redirect target would default to."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)  # absent on replaced streams (e.g. in tests)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", newline="\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="timetable_cli", description="次に発車する電車を、発車標と同じ内容で出力します。")
    parser.add_argument("--direction", metavar="ID", help="方面の id（省略時はデータの先頭の方面）。--list-directions で調べられる")
    parser.add_argument("--offset", type=_argument_type(parse_offset), default=0, metavar="分",
                        help=f"ホームまでの移動時間。実行時刻＋この分より後の電車を出す（0〜{MAX_OFFSET_MINUTES}、省略時は 0）")
    parser.add_argument("--count", type=_argument_type(parse_count), default=DEFAULT_COUNT, metavar="本数",
                        help=f"出力する電車の本数（1〜{MAX_COUNT}、省略時は {DEFAULT_COUNT}）")
    parser.add_argument("--now", type=_argument_type(parse_now), metavar='"YYYY-MM-DD HH:MM[:SS]"',
                        help="実行時刻の代わりに使う日時（確認用）。省略時はPCの時計")
    parser.add_argument("--list-directions", action="store_true", help="方面の id と方面名の一覧を出力して終わる")
    parser.add_argument("--version", action="version", version=f"timetable_cli {timetable_core.__version__}")
    return parser


def main(argv: list[str] | None = None, data_path: Path | None = None) -> int:
    # Before argparse, so that its errors and --help are also written in UTF-8
    _use_utf8_output()
    parser = _build_parser()
    # Mistakes found without the data (values, unknown options) exit with code 2 here
    args = parser.parse_args(argv)

    try:
        timetable = load_timetable(data_path or default_json_path())
    except TimetableLoadError as e:
        print(e, file=sys.stderr)
        return 1

    if args.list_directions:
        # Listing ids is how one finds a valid --direction, so it is not checked here
        for line in format_directions(timetable):
            print(line)
        return 0

    direction_ids = [d.id for d in timetable.directions]
    direction_id = args.direction if args.direction is not None else direction_ids[0]
    if direction_id not in direction_ids:
        choices = ", ".join(f"{d.id}＝{d.name}" for d in timetable.directions)
        parser.error(f"argument --direction: 方面の id が見つかりません: {direction_id}（使える id: {choices}）")

    now = args.now or datetime.now()
    view = build_departures(timetable, direction_id, now, args.count, args.offset)
    for line in format_departures(view):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
