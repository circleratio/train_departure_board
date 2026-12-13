import unittest
from datetime import datetime

from timetable_board.display import (
    ROWS,
    Palette,
    PaletteError,
    TypeStyle,
    build_screen,
    palette_from,
    text_candidates,
    type_style,
)
from timetable_core.data import Timetable, TrainType
from timetable_core.departures import build_departures
from tests.sample import load_sample

TT = load_sample()


class TypeStyleTest(unittest.TestCase):
    def test_style_from_data(self):
        p = Palette(type_text="#eeeeee", plain_type="#123456")
        self.assertEqual(type_style(TrainType("急行", color="#00a040"), p), TypeStyle("#00a040", "#00a040", "#eeeeee"))
        # A type without a color is an outlined box in the plain_type color
        self.assertEqual(type_style(TrainType("各駅停車", "各停"), p), TypeStyle(None, "#123456", "#123456"))


class PaletteTest(unittest.TestCase):
    def test_defaults_and_overrides(self):
        self.assertEqual(palette_from(Timetable("X", [])), Palette())
        p = palette_from(Timetable("X", [], board_colors={"background": "#001122", "time": "#ff8800"}))
        self.assertEqual((p.background, p.time, p.remarks), ("#001122", "#ff8800", Palette().remarks))

    def test_colors_from_data(self):
        p = palette_from(TT)
        self.assertEqual((p.time, p.remarks), ("#ff8800", Palette().remarks))

    def test_unknown_role(self):
        with self.assertRaisesRegex(PaletteError, "backgroud"):
            palette_from(Timetable("X", [], board_colors={"backgroud": "#000000"}))

    def test_text_candidates(self):
        c = text_candidates(TT)
        self.assertEqual(c.type_labels, ["特急", "急行", "区急", "各停", "臨時"])
        self.assertIn("高原", c.destinations)
        self.assertIn("中央から各停 / 女性専用車", c.remarks)
        self.assertEqual(c.directions, [d.label for d in TT.directions])


class BuildScreenTest(unittest.TestCase):
    """build_screen = the shared departure texts (timetable_core.departures) + the type box colors."""

    def test_texts_from_departures_plus_colors(self):
        now = datetime(2026, 12, 14, 7, 40, 15)
        s = build_screen(TT, "up", now)
        v = build_departures(TT, "up", now, ROWS)
        self.assertEqual((s.direction, s.day_type, s.clock, s.offset, s.message),
                         (v.direction, v.day_type, v.clock, v.offset, v.message))
        self.assertEqual([(r.time, r.type_label, r.destination, r.remarks) for r in s.rows],
                         [(r.time, r.type_label, r.destination, r.remarks) for r in v.rows])
        self.assertEqual(s.rows[0].type_style, type_style(TT.train_type("急行"), Palette()))
        self.assertEqual(s.rows[1].type_style.fill, TT.train_type("区間急行").color)
        self.assertIsNone(s.rows[2].type_style.fill)  # local train: outlined box

    def test_rows_limit_and_palette(self):
        s = build_screen(TT, "up", datetime(2026, 12, 14, 5, 0), Palette(plain_type="#123456"))
        self.assertEqual(len(s.rows), ROWS)
        self.assertEqual(s.rows[0].type_style, TypeStyle(None, "#123456", "#123456"))  # 5:30 local train

    def test_offset_is_passed_on(self):
        s = build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15), offset_minutes=10)
        self.assertEqual((s.clock, s.offset, s.rows[0].time), ("7:40:15", "+10分", "7:52"))


if __name__ == "__main__":
    unittest.main()
