"""Entry point: python -m timetable_search"""
from __future__ import annotations

import sys
import tkinter as tk
from datetime import datetime
from tkinter import messagebox

from timetable_core.data import TimetableLoadError, default_json_path, load_timetable
from timetable_tk.appearance import enable_high_dpi


def main() -> int:
    enable_high_dpi()
    root = tk.Tk()
    try:
        timetable = load_timetable(default_json_path())
    except TimetableLoadError as e:
        root.withdraw()
        messagebox.showerror("時刻表検索", str(e))
        root.destroy()
        return 1

    from .gui import App

    App(root, timetable, datetime.now())
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
