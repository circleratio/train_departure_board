"""Common look-and-feel setup for the tkinter apps: high-DPI and font size."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont

# Named fonts used by ttk widgets (labels, entries, comboboxes, Treeview headings and rows)
NAMED_FONTS = ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont", "TkCaptionFont", "TkFixedFont")


def enable_high_dpi() -> None:
    """Render crisp text on high-DPI Windows displays (no-op elsewhere). Call before creating Tk()."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def apply_font_size(root: tk.Misc, size: int) -> None:
    """Set all named fonts to `size` points. Call before building widgets."""
    for name in NAMED_FONTS:
        tkfont.nametofont(name, root=root).configure(size=size)
    # The dropdown list of a Combobox is a plain Listbox and does not follow the ttk style
    root.option_add("*TCombobox*Listbox.font", tkfont.nametofont("TkTextFont", root=root))
