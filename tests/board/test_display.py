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
    format_offset,
    palette_from,
    text_candidates,
    type_style,
)
from timetable_core.data import Timetable, Train, TrainType
from tests.sample import load_sample

TT = load_sample()
BASE = Train("07:43", 7, 43, "急行", "港町", notes=("中央から各駅停車", "女性専用車"))


class FormatTest(unittest.TestCase):
    def test_board_time(self):
        self.assertEqual(board_time(BASE), "7:43")
        self.assertEqual(board_time(replace(BASE, time="00:05", hour=0, minute=5)), "0:05")
        self.assertEqual(board_time(replace(BASE, time="12:00", hour=12, minute=0)), "12:00")

    def test_board_remarks(self):
        self.assertEqual(board_remarks(TT, BASE), "中央から各停 / 女性専用車")
        self.assertEqual(board_remarks(TT, replace(BASE, notes=())), "")
        # Short names come from the data; longer names are replaced first
        tt = Timetable("X", [], [TrainType("普通"), TrainType("区間普通", "区普"), TrainType("各駅", "各")])
        self.assertEqual(board_remarks(tt, replace(BASE, notes=("A駅から区間普通",))),
                         "A駅から区普")
        self.assertEqual(board_remarks(tt, replace(BASE, notes=("B駅から各駅",))), "B駅から各")
        # Only the notes are shortened, not the "当駅始発" label added after them
        tt = Timetable("X", [], [TrainType("当駅", "当")])
        self.assertEqual(board_remarks(tt, replace(BASE, notes=("当駅止まり",), starts_here=True)),
                         "当止まり / 当駅始発")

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
    def test_morning(self):
        s = build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15))
        self.assertEqual((s.direction, s.day_type, s.clock, s.message),
                         ("中央・港町方面", "平日ダイヤ", "7:40:15", None))
        self.assertEqual([(r.type_label, r.time, r.destination) for r in s.rows], [
            ("急行", "7:43", "港町"),
            ("区急", "7:45", "中央"),
            ("各停", "7:47", "中央"),
            ("急行", "7:50", "中央"),
            ("区急", "7:52", "港町"),
        ])
        self.assertEqual(s.rows[0].remarks, "中央から各停 / 女性専用車")
        self.assertEqual(s.rows[0].type_style, type_style(TT.train_type("急行"), Palette()))
        self.assertEqual(s.rows[1].type_style.fill, TT.train_type("区間急行").color)
        self.assertIsNone(s.rows[2].type_style.fill)  # local train: outlined box

    def test_few_rows(self):
        s = build_screen(TT, "up", datetime(2026, 12, 15, 0, 0))
        self.assertEqual([r.time for r in s.rows], ["0:05", "0:20"])
        self.assertIsNone(s.message)

    def test_end_of_service(self):
        s = build_screen(TT, "up", datetime(2026, 12, 15, 0, 25))
        self.assertEqual((s.rows, s.message), ([], END_OF_SERVICE))

    def test_holiday_and_other_directions(self):
        s = build_screen(TT, "down", datetime(2027, 1, 11, 8, 0))
        self.assertEqual((s.direction, s.day_type), ("高原方面", "土休日ダイヤ"))
        s = build_screen(TT, "down", datetime(2026, 12, 14, 17, 0))
        self.assertIn("平野から各停", [r.remarks for r in s.rows])
        # Without short_name the full name is shown; a direction without trains is over all day
        s = build_screen(TT, "branch", datetime(2026, 12, 14, 10, 0))
        self.assertEqual((s.direction, s.rows, s.message), ("支線（運休中）", [], END_OF_SERVICE))


class OffsetTest(unittest.TestCase):
    """--offset: trains from now + N minutes, while the clock keeps the actual time."""

    def test_format_offset(self):
        self.assertEqual((format_offset(10), format_offset(120), format_offset(0)), ("+10分", "+120分", None))

    def test_trains_after_offset_but_actual_clock(self):
        s = build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15), offset_minutes=10)
        self.assertEqual((s.clock, s.offset, s.day_type), ("7:40:15", "+10分", "平日ダイヤ"))
        self.assertEqual([r.time for r in s.rows], ["7:52", "7:54", "9:07", "23:50", "0:05"])
        # 7:52 disappears 10 minutes before its departure
        s = build_screen(TT, "up", datetime(2026, 12, 14, 7, 42, 0), offset_minutes=10)
        self.assertEqual(s.rows[0].time, "7:54")
        s = build_screen(TT, "up", datetime(2026, 12, 14, 7, 41, 59), offset_minutes=10)
        self.assertEqual(s.rows[0].time, "7:52")

    def test_end_of_service_comes_earlier(self):
        # Last train 0:20: over at 0:10 with a 10-minute offset
        s = build_screen(TT, "up", datetime(2026, 12, 15, 0, 9, 59), offset_minutes=10)
        self.assertEqual([r.time for r in s.rows], ["0:20"])
        s = build_screen(TT, "up", datetime(2026, 12, 15, 0, 10, 0), offset_minutes=10)
        self.assertEqual((s.rows, s.message), ([], END_OF_SERVICE))

    def test_service_day_follows_offset(self):
        # Tuesday 3:50 + 15 minutes = 4:05: Tuesday's timetable from the first train
        s = build_screen(TT, "up", datetime(2026, 12, 15, 3, 50), offset_minutes=15)
        self.assertEqual((s.message, s.rows[0].time, s.clock), (None, "5:00", "3:50:00"))
        # Sunday 3:50 + 15 minutes = Monday 4:05: the weekday timetable, while without the offset it is Sunday's
        self.assertEqual(build_screen(TT, "up", datetime(2026, 12, 14, 3, 50)).day_type, "土休日ダイヤ")
        self.assertEqual(build_screen(TT, "up", datetime(2026, 12, 14, 3, 50), offset_minutes=15).day_type,
                         "平日ダイヤ")

    def test_no_offset(self):
        self.assertEqual(build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15), offset_minutes=0),
                         build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15)))
        self.assertIsNone(build_screen(TT, "up", datetime(2026, 12, 14, 7, 40, 15)).offset)


if __name__ == "__main__":
    unittest.main()
