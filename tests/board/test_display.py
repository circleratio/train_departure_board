import unittest
from dataclasses import replace
from datetime import datetime

from timetable_board.display import (
    COLUMN_HEADING_COLOR,
    COLUMN_HEADINGS,
    END_OF_SERVICE,
    TIME_COLOR,
    TYPE_STYLES,
    board_remarks,
    board_time,
    build_screen,
    format_clock,
)
from timetable_core.data import Train, default_json_path, load_timetable

TT = load_timetable(default_json_path())
BASE = Train("07:43", 7, 43, "急行", "本八幡", True, False, "新線新宿から各駅停車")


class FormatTest(unittest.TestCase):
    def test_board_time(self):
        self.assertEqual(board_time(BASE), "7:43")
        self.assertEqual(board_time(replace(BASE, time="00:05", hour=0, minute=5)), "0:05")
        self.assertEqual(board_time(replace(BASE, time="12:00", hour=12, minute=0)), "12:00")

    def test_board_remarks(self):
        self.assertEqual(board_remarks(BASE), "新線新宿から各停 / 女性専用車")
        self.assertEqual(board_remarks(replace(BASE, note=None, women_only_car=False)), "")

    def test_format_clock(self):
        self.assertEqual(format_clock(datetime(2026, 12, 14, 7, 40, 5)), "7:40:05")
        self.assertEqual(format_clock(datetime(2026, 12, 14, 0, 0, 0)), "0:00:00")
        self.assertEqual(TIME_COLOR, "#ffd800")

    def test_column_headings(self):
        self.assertEqual(COLUMN_HEADINGS, ("発車時刻", "種別", "行先", "備考"))
        self.assertEqual(COLUMN_HEADING_COLOR, "#ffffff")


class TypeStyleTest(unittest.TestCase):
    def test_all_types_have_styles(self):
        from timetable_core.query import TRAIN_TYPES
        self.assertEqual(set(TYPE_STYLES), set(TRAIN_TYPES))
        filled = [t for t, st in TYPE_STYLES.items() if st.fill]
        self.assertEqual(len({TYPE_STYLES[t].fill for t in filled}), len(filled))  # distinguishable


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
        self.assertEqual(s.rows[0].type_style, TYPE_STYLES["急行"])
        self.assertEqual(s.rows[1].type_style, TYPE_STYLES["区間急行"])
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
