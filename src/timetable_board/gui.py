"""tkinter departure board drawn on a Canvas."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont

from timetable_core.data import Timetable
from timetable_core.departures import COLUMN_HEADINGS, format_offset
from timetable_tk.appearance import apply_font_size

from . import display
from .display import Screen, build_screen
from .settings import load_direction, save_direction
from .timesource import Clock

FONT_CANDIDATES = ("BIZ UDGothic", "Meiryo", "Yu Gothic UI")
MENU_FONT_SIZE = 16
INITIAL_GEOMETRY = "1200x450"

HEADING_BAND = 0.5                # column-heading row height relative to a band
BANDS = 1 + HEADING_BAND + display.ROWS   # header + column headings + train rows
TEXT_RATIO = 0.62                 # main text height relative to a band
SMALL_RATIO = 0.4                 # day-type label height relative to a band
HEADING_RATIO = 0.34              # column-heading text height relative to a band
WIDTH_USAGE = 0.96                # widest line may use this share of the window width
REFERENCE_PX = 100                # font size used to measure the sample lines

SAMPLE_TIME = "00:00"             # widest departure time
SAMPLE_CLOCK_AND_DAY = " 土休日ダイヤ 00:00:00"   # right part of the header
BOX_PADDING = 1.0                 # horizontal padding inside the type box, in spaces
BOX_HEIGHT = 0.78                 # type box height relative to a band


def _pick_family(root: tk.Misc) -> str:
    available = set(tkfont.families(root))
    for name in FONT_CANDIDATES:
        if name in available:
            return name
    return tkfont.nametofont("TkDefaultFont", root=root).actual("family")


class BoardApp:
    def __init__(self, root: tk.Tk, timetable: Timetable, clock: Clock, settings_file: Path,
                 offset_minutes: int = 0):
        self.root = root
        self.timetable = timetable
        self.clock = clock
        self.settings_file = settings_file
        # Travel time to the platform (--offset); trains are shown from now + this many minutes
        self.offset_minutes = offset_minutes
        self.direction_ids = [d.id for d in timetable.directions]
        self.direction_var = tk.StringVar(value=load_direction(settings_file, self.direction_ids))
        self.fullscreen_var = tk.BooleanVar(value=False)
        self.screen: Screen | None = None
        self.palette = display.palette_from(timetable)

        root.title(f"{timetable.station}駅 発車標")
        root.geometry(INITIAL_GEOMETRY)
        root.configure(background=self.palette.background)
        apply_font_size(root, MENU_FONT_SIZE)

        family = _pick_family(root)
        self.font = tkfont.Font(root=root, family=family, size=-40, weight="bold")
        self.small_font = tkfont.Font(root=root, family=family, size=-24, weight="bold")
        self.heading_font = tkfont.Font(root=root, family=family, size=-20)
        self.reference_font = tkfont.Font(root=root, family=family, size=-REFERENCE_PX, weight="bold")
        self._choose_samples(display.text_candidates(timetable))

        self.canvas = tk.Canvas(root, background=self.palette.background, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.redraw())

        self.menu = self._build_menu()
        self._bind_keys()
        self.tick()

    def _widest(self, texts: list[str]) -> str:
        return max(texts, key=self.reference_font.measure, default="")

    def _choose_samples(self, candidates: display.TextCandidates) -> None:
        """Pick the widest texts in the data; they define the column widths and the font size."""
        self.sample_type = self._widest(candidates.type_labels)
        self.sample_dest = self._widest(candidates.destinations)
        # Sample line including the type box (padding approximated with spaces)
        self.sample_row = (f"{SAMPLE_TIME} 　{self.sample_type}　 {self.sample_dest} "
                           f"{self._widest(candidates.remarks)}")
        offset_label = format_offset(self.offset_minutes)
        self.sample_header = (self._widest(candidates.directions) + (f" {offset_label}" if offset_label else "")
                              + SAMPLE_CLOCK_AND_DAY)

    # ---- user actions -------------------------------------------------

    def _build_menu(self) -> tk.Menu:
        menu = tk.Menu(self.root, tearoff=False)
        for d in self.timetable.directions:
            menu.add_radiobutton(
                label=d.label,
                value=d.id,
                variable=self.direction_var,
                command=lambda i=d.id: self.set_direction(i),
            )
        menu.add_separator()
        menu.add_checkbutton(label="全画面表示 (F11)", variable=self.fullscreen_var,
                             command=lambda: self._set_fullscreen(self.fullscreen_var.get()))
        menu.add_separator()
        menu.add_command(label="終了", command=self.root.destroy)
        return menu

    def _bind_keys(self) -> None:
        for i, direction_id in enumerate(self.direction_ids[:9], start=1):
            self.root.bind(f"<Key-{i}>", lambda _e, d=direction_id: self.set_direction(d))
        self.root.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.root.bind("<Escape>", lambda _e: self.exit_fullscreen())
        self.root.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))

    def set_direction(self, direction_id: str) -> None:
        self.direction_var.set(direction_id)
        save_direction(self.settings_file, direction_id)  # display keeps working even if saving fails
        self.refresh()

    def _set_fullscreen(self, on: bool) -> None:
        self.fullscreen_var.set(on)
        self.root.attributes("-fullscreen", on)

    def toggle_fullscreen(self) -> None:
        self._set_fullscreen(not self.fullscreen_var.get())

    def exit_fullscreen(self) -> None:
        self._set_fullscreen(False)

    # ---- updating -----------------------------------------------------

    def refresh(self) -> None:
        self.screen = build_screen(self.timetable, self.direction_var.get(), self.clock.now(), self.palette,
                                   self.offset_minutes)
        self.redraw()

    def tick(self) -> None:
        self.refresh()
        # Schedule the next update just after the next second boundary
        delay = 1000 - self.clock.now().microsecond // 1000 + 5
        self.root.after(delay, self.tick)

    # ---- drawing ------------------------------------------------------

    def _fit_fonts(self, width: int, band: float) -> None:
        widest = max(self.reference_font.measure(self.sample_row), self.reference_font.measure(self.sample_header))
        by_width = REFERENCE_PX * width * WIDTH_USAGE / widest
        px = max(8, int(min(band * TEXT_RATIO, by_width)))
        self.font.configure(size=-px)
        self.small_font.configure(size=-max(6, int(min(band * SMALL_RATIO, px * 0.65))))
        self.heading_font.configure(size=-max(6, int(min(band * HEADING_RATIO, px * 0.55))))

    def redraw(self) -> None:
        screen = self.screen
        if screen is None:
            return
        c = self.canvas
        p = self.palette
        width, height = c.winfo_width(), c.winfo_height()
        if width < 2 or height < 2:
            return
        band = height / BANDS
        self._fit_fonts(width, band)
        f = self.font
        margin = f.measure(" ")
        gap = f.measure("　")
        line_width = max(1, int(band * 0.03))

        c.delete("all")
        # Header bar: direction on the left, day type and clock on the right
        c.create_rectangle(0, 0, width, band, fill=p.header_bar, width=0)
        y = band / 2
        c.create_text(margin, y, text=screen.direction, anchor="w", font=f, fill=p.header_text)
        right = width - margin
        c.create_text(right, y, text=screen.clock, anchor="e", font=f, fill=p.clock)
        x_day_type = right - f.measure(SAMPLE_TIME + ":00") - gap
        c.create_text(x_day_type, y, text=screen.day_type, anchor="e", font=self.small_font, fill=p.header_text)
        if screen.offset:
            x_offset = x_day_type - self.small_font.measure(screen.day_type) - gap
            c.create_text(x_offset, y, text=screen.offset, anchor="e", font=self.small_font, fill=p.header_text)

        rows_top = band * (1 + HEADING_BAND)
        if screen.message:
            c.create_text(width / 2, rows_top + band, text=screen.message, anchor="center", font=f,
                          fill=p.message)
            return

        box_pad = f.measure(" ") * BOX_PADDING
        box_width = f.measure(self.sample_type) + box_pad * 2
        box_half_height = band * BOX_HEIGHT / 2
        # Column order: time, type, destination, remarks (as in COLUMN_HEADINGS)
        x_time_right = margin + f.measure(SAMPLE_TIME)
        x_type = x_time_right + gap
        x_dest = x_type + box_width + gap
        x_remarks = x_dest + f.measure(self.sample_dest) + gap

        # Column headings: time and type centred over their columns, the others left-aligned
        h = self.heading_font
        y = band * (1 + HEADING_BAND / 2)
        time_heading, type_heading, dest_heading, remarks_heading = COLUMN_HEADINGS
        x_time_center = max((margin + x_time_right) / 2, margin + h.measure(time_heading) / 2)
        for x, text, anchor in ((x_time_center, time_heading, "center"),
                                (x_type + box_width / 2, type_heading, "center"),
                                (x_dest, dest_heading, "w"),
                                (x_remarks, remarks_heading, "w")):
            c.create_text(x, y, text=text, anchor=anchor, font=h, fill=p.column_heading)
        c.create_line(0, rows_top, width, rows_top, fill=p.separator, width=line_width)

        for i, row in enumerate(screen.rows):
            y = rows_top + band * (i + 0.5)
            style = row.type_style
            c.create_rectangle(x_type, y - box_half_height, x_type + box_width, y + box_half_height,
                               fill=style.fill or "", outline=style.outline, width=line_width)
            c.create_text(x_type + box_width / 2, y, text=row.type_label, anchor="center", font=f, fill=style.text)
            c.create_text(x_time_right, y, text=row.time, anchor="e", font=f, fill=p.time)
            c.create_text(x_dest, y, text=row.destination, anchor="w", font=f, fill=p.destination)
            c.create_text(x_remarks, y, text=row.remarks, anchor="w", font=f, fill=p.remarks)
            if i < display.ROWS - 1:
                y_line = rows_top + band * (i + 1)
                c.create_line(0, y_line, width, y_line, fill=p.separator, width=line_width)
