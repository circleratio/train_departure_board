"""Scalable checkbox / radio button indicators drawn with the standard library only.

ttk on Windows draws the indicators with fixed-size theme images, so they stay small
when the font is enlarged. This module renders anti-aliased indicator images at any
pixel size and registers them as custom ttk styles.
"""
from __future__ import annotations

import math
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

RGB = tuple[int, int, int]

CHECK_STYLE = "Big.TCheckbutton"
RADIO_STYLE = "Big.TRadiobutton"

_SUPERSAMPLE = 4  # samples per pixel along each axis for anti-aliasing


@dataclass(frozen=True)
class Palette:
    background: RGB
    border: RGB = (0x61, 0x61, 0x61)
    border_hover: RGB = (0x30, 0x30, 0x30)
    fill: RGB = (0xFF, 0xFF, 0xFF)
    fill_hover: RGB = (0xF0, 0xF0, 0xF0)
    accent: RGB = (0x00, 0x5F, 0xB8)
    accent_hover: RGB = (0x19, 0x75, 0xC5)
    mark: RGB = (0xFF, 0xFF, 0xFF)


def _rounded_rect_sdf(x: float, y: float, cx: float, cy: float, half: float, radius: float) -> float:
    """Signed distance to a rounded square (negative inside)."""
    qx = abs(x - cx) - (half - radius)
    qy = abs(y - cy) - (half - radius)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - radius


def _segment_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _render(size: int, width: int, color_at) -> list[list[RGB]]:
    """Render a width x size image; color_at(x, y) gives the color at a sub-pixel point."""
    n = _SUPERSAMPLE
    rows = []
    for py in range(size):
        row = []
        for px in range(width):
            r = g = b = 0
            for sy in range(n):
                for sx in range(n):
                    c = color_at(px + (sx + 0.5) / n, py + (sy + 0.5) / n)
                    r += c[0]
                    g += c[1]
                    b += c[2]
            k = n * n
            row.append((round(r / k), round(g / k), round(b / k)))
        rows.append(row)
    return rows


def render_checkbox(size: int, gap: int, checked: bool, hover: bool, pal: Palette) -> list[list[RGB]]:
    """Checkbox of size x size pixels followed by `gap` pixels of background."""
    half = size / 2 - 0.5
    c = size / 2
    radius = size * 0.18
    stroke = max(1.0, size / 14)
    check_width = max(1.5, size / 9)
    # Check mark polyline in unit coordinates
    pts = [(0.26, 0.52), (0.43, 0.69), (0.75, 0.33)]
    p = [(x * size, y * size) for x, y in pts]
    border = pal.border_hover if hover else pal.border
    fill = pal.fill_hover if hover else pal.fill
    accent = pal.accent_hover if hover else pal.accent

    def color_at(x: float, y: float) -> RGB:
        d = _rounded_rect_sdf(x, y, c, c, half, radius)
        if d > 0:
            return pal.background
        if checked:
            near = min(_segment_distance(x, y, *p[0], *p[1]), _segment_distance(x, y, *p[1], *p[2]))
            return pal.mark if near < check_width / 2 else accent
        return border if d > -stroke else fill

    return _render(size, size + gap, color_at)


def render_radio(size: int, gap: int, selected: bool, hover: bool, pal: Palette) -> list[list[RGB]]:
    """Radio button of size x size pixels followed by `gap` pixels of background."""
    c = size / 2
    outer = size / 2 - 0.5
    stroke = max(1.0, size / 14)
    dot = outer * 0.42
    border = pal.border_hover if hover else pal.border
    fill = pal.fill_hover if hover else pal.fill
    accent = pal.accent_hover if hover else pal.accent

    def color_at(x: float, y: float) -> RGB:
        d = math.hypot(x - c, y - c)
        if d > outer:
            return pal.background
        if selected:
            return pal.mark if d < dot else accent
        return border if d > outer - stroke else fill

    return _render(size, size + gap, color_at)


def _to_photo(master: tk.Misc, rows: list[list[RGB]]) -> tk.PhotoImage:
    img = tk.PhotoImage(master=master, width=len(rows[0]), height=len(rows))
    data = " ".join("{" + " ".join("#%02x%02x%02x" % px for px in row) + "}" for row in rows)
    img.put(data)
    return img


def _background_rgb(root: tk.Misc, style: ttk.Style) -> RGB:
    name = style.lookup("TCheckbutton", "background") or style.lookup("TFrame", "background") or root.cget("bg")
    r, g, b = root.winfo_rgb(name)
    return (r >> 8, g >> 8, b >> 8)


def install_styles(root: tk.Misc, size: int) -> list[tk.PhotoImage]:
    """Create the Big.TCheckbutton / Big.TRadiobutton styles with `size`-pixel indicators.

    Returns the images; the caller must keep a reference so they are not garbage collected.
    """
    style = ttk.Style(root)
    pal = Palette(background=_background_rgb(root, style))
    gap = max(4, size // 3)
    images = []

    for kind, render, element in (
        ("Checkbutton", render_checkbox, "Big.Checkbutton.indicator"),
        ("Radiobutton", render_radio, "Big.Radiobutton.indicator"),
    ):
        off = _to_photo(root, render(size, gap, False, False, pal))
        off_hover = _to_photo(root, render(size, gap, False, True, pal))
        on = _to_photo(root, render(size, gap, True, False, pal))
        on_hover = _to_photo(root, render(size, gap, True, True, pal))
        images += [off, off_hover, on, on_hover]
        style.element_create(
            element, "image", off,
            ("active", "selected", on_hover),
            ("selected", on),
            ("active", off_hover),
            sticky="",
        )
        style.layout(f"Big.T{kind}", [
            (f"{kind}.padding", {"sticky": "nswe", "children": [
                (element, {"side": "left", "sticky": ""}),
                (f"{kind}.focus", {"side": "left", "sticky": "w", "children": [
                    (f"{kind}.label", {"sticky": "nswe"}),
                ]}),
            ]}),
        ])
    return images
