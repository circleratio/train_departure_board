"""Entry point: python -m timetable_board [--offset MINUTES] [--now "YYYY-MM-DD HH:MM[:SS]"]"""
from __future__ import annotations

import argparse
import sys
import tkinter as tk
from tkinter import messagebox

from timetable_core.clock import MAX_OFFSET_MINUTES, parse_now, parse_offset
from timetable_core.data import TimetableLoadError, default_json_path, load_timetable
from timetable_tk.appearance import enable_high_dpi

from .display import PaletteError, palette_from
from .settings import settings_path
from .timesource import Clock, OffsetClock, SystemClock


def _argument_type(parse):
    """Wrap a parser so that argparse reports its ValueError message and exits with code 2."""
    def convert(text: str):
        try:
            return parse(text)
        except ValueError as e:
            raise argparse.ArgumentTypeError(str(e)) from e
    return convert


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="timetable_board", description="駅の発車標を表示します。")
    parser.add_argument("--offset", type=_argument_type(parse_offset), default=0, metavar="分",
                        help=f"ホームまでの移動時間。現在時刻＋この分より後の電車を表示する（0〜{MAX_OFFSET_MINUTES}、省略時は 0）")
    parser.add_argument("--now", type=_argument_type(parse_now), metavar='"YYYY-MM-DD HH:MM[:SS]"',
                        help="指定した日時から時計を進めて表示する（確認用）。省略時はPCの時計")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)  # exits with code 2 on invalid arguments
    enable_high_dpi()
    root = tk.Tk()
    try:
        timetable = load_timetable(default_json_path())
        palette_from(timetable)  # report unknown color roles before opening the board
    except (TimetableLoadError, PaletteError) as e:
        root.withdraw()
        messagebox.showerror("発車標", str(e))
        root.destroy()
        return 1

    from .gui import BoardApp

    clock: Clock = OffsetClock(args.now) if args.now else SystemClock()
    BoardApp(root, timetable, clock, settings_path(), offset_minutes=args.offset)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
