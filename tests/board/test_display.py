import unittest
from dataclasses import replace
from datetime import datetime

from timetable_board.display import (
    COLUMN_HEADINGS,
    END_OF_SERVICE,
    Palette,
    PaletteError,
    TypeStyle,
    board_remarks,
    board_time,
    build_screen,
    format_clock,
    palette_from,
    text_candidates,
    type_style,
)
from timetable_core.data import Timetable, Train, TrainType, default_json_path, load_timetable

TT = load_timetable(default_json_path())
BASE = Train("07:43", 7, 43, "急行", "本八幡", True, False, "新線新宿から各駅停車")


class FormatTest(unittest.TestCase):
    def test_board_time(self):
        self.assertEqual(board_time(BASE), "7:43")
        self.assertEqual(board_time(replace(BASE, time="00:05", hour=0, minute=5)), "0:05")
        self.assertEqual(board_time(replace(BASE, time="12:00", hour=12, minute=0)), "12:00")

    def test_board_remarks(self):
        self.assertEqual(board_remarks(TT, BASE), "新線新宿から各停 / 女性専用車")
        self.assertEqual(board_remarks(TT, replace(BASE, note=None, women_only_car=False)), "")
        # Short names come from the data; longer names are replaced first
        tt = Timetable("X", [], [TrainType("普通"), TrainType("区間普通", "区普"), TrainType("各駅", "各")])
        self.assertEqual(board_remarks(tt, replace(BASE, note="A駅から区間普通", women_only_car=False)),
                         "A駅から区普")
        self.assertEqual(board_remarks(tt, replace(BASE, note="B駅から各駅", women_only_car=False)), "B駅から各")

    def test_format_clock(self):
        self.assertEqual(format_clock(datetime(2026, 12, 14, 7, 40, 5)), "7:40:05")
        self.assertEqual(format_clock(datetime(2026, 12, 14, 0, 0, 0)), "0:00:00")

    def test_column_headings(self):
        self.assertEqual(COLUMN_HEADINGS, ("発車時刻", "種別", "行先", "備考"))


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

    def test_real_data(self):
        self.assertEqual(palette_from(TT).time, "#ffd800")

    def test_unknown_role(self):
        with self.assertRaisesRegex(PaletteError, "backgroud"):
            palette_from(Timetable("X", [], board_colors={"backgroud": "#000000"}))

    def test_text_candidates(self):
        c = text_candidates(TT)
        self.assertEqual(c.type_labels, ["特急", "急行", "区急", "快速", "各停"])
        self.assertIn("京王多摩センター", c.destinations)
        self.assertIn("新線新宿から各停 / 女性専用車", c.remarks)
        self.assertEqual(c.directions, [d.label for d in TT.directions])


class BuildScreenTest(unittest.TestCase):
    def test_morning(self):
        s = build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15))
        self.assertEqual((s.direction, s.day_type, s.clock, s.message),
                         ("新宿・都営新宿線方面", "平日ダイヤ", "7:40:15", None))
        self.assertEqual([(r.type_label, r.time, r.destination) for r in s.rows], [
            ("急行", "7:43", "本八幡"),
            ("区急", "7:45", "新宿"),
            ("各停", "7:47", "新宿"),
            ("急行", "7:50", "新宿"),
            ("区急", "7:52", "本八幡"),
        ])
        self.assertEqual(s.rows[0].remarks, "新線新宿から各停 / 女性専用車")
        self.assertEqual(s.rows[0].type_style, type_style(TT.train_type("急行"), Palette()))
        self.assertEqual(s.rows[1].type_style.fill, TT.train_type("区間急行").color)
        self.assertIsNone(s.rows[2].type_style.fill)  # local train: outlined box

    def test_few_rows(self):
        s = build_screen(TT, "up", datetime(2026, 12, 15, 0, 10))
        self.assertEqual([r.time for r in s.rows], ["0:11", "0:20"])
        self.assertIsNone(s.message)

    def test_end_of_service(self):
        s = build_screen(TT, "up", datetime(2026, 12, 15, 0, 25))
        self.assertEqual((s.rows, s.message), ([], END_OF_SERVICE))

    def test_holiday_and_other_directions(self):
        s = build_screen(TT, "down_sagamihara", datetime(2027, 1, 11, 9, 0))
        self.assertEqual((s.direction, s.day_type), ("橋本方面", "土休日ダイヤ"))
        s = build_screen(TT, "down_keio", datetime(2026, 12, 14, 23, 0))
        self.assertEqual(s.direction, "京王八王子・高尾山口方面")
        self.assertIn("高幡不動から各停", [r.remarks for r in s.rows])


if __name__ == "__main__":
    unittest.main()
