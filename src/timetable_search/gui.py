"""tkinter GUI for searching the timetable."""
from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import font as tkfont
from tkinter import ttk

from timetable_core.data import Timetable
from timetable_core.query import ALL_DESTINATIONS, Criteria, CriteriaError, format_remarks, search
from timetable_tk.appearance import apply_font_size
from timetable_tk.indicators import CHECK_STYLE, RADIO_STYLE, install_styles

from .defaults import default_criteria, direction_choices

FONT_SIZE = 16  # points

INDICATOR_RATIO = 0.62  # checkbox / radio indicator size relative to the font's line height

TYPES_PER_LINE = 5

DAY_LABELS = (("weekday", "平日"), ("holiday", "土曜・休日"))
# Column widths are given as sample text so they scale with the font / DPI.
# A sample of None means "the widest value in the timetable data".
COLUMNS = (
    ("time", "時刻", "00:00"),
    ("type", "種別", None),
    ("destination", "行先", None),
    ("remarks", "備考", "途中の駅から各駅停車 / 当駅始発"),
)


class App:
    def __init__(self, root: tk.Tk, timetable: Timetable, now: datetime):
        self.root = root
        self.timetable = timetable
        self.direction_ids = [d.id for d in timetable.directions]
        initial = default_criteria(timetable, now)

        root.title(f"{timetable.station}駅 時刻表検索")
        self._apply_font_size(FONT_SIZE)

        self.direction_index = self.direction_ids.index(initial.direction_id)
        self.direction_choices = direction_choices(timetable)
        self.direction_var = tk.StringVar(value=self.direction_choices[self.direction_index])
        self.destination_var = tk.StringVar(value=initial.destination)
        self.day_var = tk.StringVar(value=initial.day_type)
        self.start_var = tk.StringVar(value=initial.start)
        self.end_var = tk.StringVar(value=initial.end)
        self.type_vars = {t: tk.BooleanVar(value=t in initial.train_types) for t in timetable.train_type_names()}
        self.starts_here_var = tk.BooleanVar(value=initial.starts_here_only)
        self.status_var = tk.StringVar()

        self._build()
        self._update_destinations()
        self._bind_refresh()
        self.refresh()

    def _apply_font_size(self, size: int) -> None:
        apply_font_size(self.root, size)
        # Theme indicators do not scale with the font, so draw our own at a matching size
        line = tkfont.nametofont("TkDefaultFont", root=self.root).metrics("linespace")
        self._indicator_images = install_styles(self.root, round(line * INDICATOR_RATIO))

    def _build(self) -> None:
        form = ttk.Frame(self.root, padding=8)
        form.pack(fill="x")

        ttk.Label(form, text="方面").grid(row=0, column=0, sticky="w")
        direction_box = ttk.Combobox(form, textvariable=self.direction_var, state="readonly",
                                     values=self.direction_choices,
                                     width=max(len(c) for c in self.direction_choices) * 2)
        direction_box.grid(row=0, column=1, columnspan=3, sticky="w", padx=4, pady=2)
        direction_box.bind("<<ComboboxSelected>>", self._on_direction_changed)

        ttk.Label(form, text="行先").grid(row=0, column=4, sticky="w", padx=(12, 0))
        self.destination_box = ttk.Combobox(form, textvariable=self.destination_var, state="readonly", width=16)
        self.destination_box.grid(row=0, column=5, sticky="w", padx=4, pady=2)

        day_frame = ttk.Frame(form)
        day_frame.grid(row=1, column=1, columnspan=5, sticky="w", pady=2)
        ttk.Label(form, text="ダイヤ").grid(row=1, column=0, sticky="w")
        for value, label in DAY_LABELS:
            ttk.Radiobutton(day_frame, text=label, value=value, variable=self.day_var,
                            style=RADIO_STYLE).pack(side="left", padx=(4, 12))

        ttk.Label(form, text="時刻").grid(row=2, column=0, sticky="w")
        time_frame = ttk.Frame(form)
        time_frame.grid(row=2, column=1, columnspan=5, sticky="w", pady=2)
        ttk.Entry(time_frame, textvariable=self.start_var, width=7).pack(side="left", padx=4)
        ttk.Label(time_frame, text="〜").pack(side="left")
        ttk.Entry(time_frame, textvariable=self.end_var, width=7).pack(side="left", padx=4)

        ttk.Label(form, text="種別").grid(row=3, column=0, sticky="w")
        type_frame = ttk.Frame(form)
        type_frame.grid(row=3, column=1, columnspan=5, sticky="w", pady=2)
        # The data defines the types; wrap onto further lines when there are many
        for i, (name, var) in enumerate(self.type_vars.items()):
            ttk.Checkbutton(type_frame, text=name, variable=var, style=CHECK_STYLE).grid(
                row=i // TYPES_PER_LINE, column=i % TYPES_PER_LINE, sticky="w", padx=(4, 12))

        ttk.Checkbutton(form, text="当駅始発のみ", variable=self.starts_here_var, style=CHECK_STYLE).grid(
            row=4, column=1, columnspan=5, sticky="w", padx=4, pady=2)

        table_frame = ttk.Frame(self.root, padding=(8, 0))
        table_frame.pack(fill="both", expand=True)
        body_font = tkfont.nametofont("TkDefaultFont")
        ttk.Style(self.root).configure("Treeview", rowheight=int(body_font.metrics("linespace") * 1.3))
        self.tree = ttk.Treeview(table_frame, columns=[c[0] for c in COLUMNS], show="headings")
        data_texts = {
            "type": self.timetable.train_type_names(),
            "destination": [dest for d in self.timetable.directions for dest in d.destinations()],
        }
        for key, label, sample in COLUMNS:
            texts = [label, *(data_texts[key] if sample is None else [sample])]
            width = max(map(body_font.measure, texts)) + body_font.measure("00")  # padding
            self.tree.heading(key, text=label, anchor="w")
            self.tree.column(key, width=width, minwidth=width, stretch=(key == "remarks"), anchor="w")
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        ttk.Label(self.root, textvariable=self.status_var, padding=8).pack(fill="x")

    def _bind_refresh(self) -> None:
        variables = [self.destination_var, self.day_var, self.start_var, self.end_var,
                     self.starts_here_var, *self.type_vars.values()]
        for var in variables:
            var.trace_add("write", lambda *_: self.refresh())

    def _current_direction_id(self) -> str:
        return self.direction_ids[self.direction_index]

    def _update_destinations(self) -> None:
        direction = self.timetable.direction(self._current_direction_id())
        self.destination_box["values"] = [ALL_DESTINATIONS, *direction.destinations()]

    def _on_direction_changed(self, event=None) -> None:
        if event is not None:
            self.direction_index = max(0, event.widget.current())
        self._update_destinations()
        if self.destination_var.get() == ALL_DESTINATIONS:
            self.refresh()  # the trace does not fire when the value is unchanged
        else:
            self.destination_var.set(ALL_DESTINATIONS)

    def criteria(self) -> Criteria:
        return Criteria(
            direction_id=self._current_direction_id(),
            destination=self.destination_var.get(),
            day_type=self.day_var.get(),
            start=self.start_var.get(),
            end=self.end_var.get(),
            train_types=frozenset(t for t, var in self.type_vars.items() if var.get()),
            starts_here_only=self.starts_here_var.get(),
        )

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        try:
            trains = search(self.timetable, self.criteria())
        except CriteriaError as e:
            self.status_var.set(str(e))
            return
        for t in trains:
            self.tree.insert("", "end", values=(t.time, t.type, t.destination, format_remarks(t)))
        self.status_var.set(f"{len(trains)}件" if trains else "該当する電車はありません")
