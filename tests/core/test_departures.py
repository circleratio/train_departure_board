import unittest
from dataclasses import replace
from datetime import datetime

from timetable_core.data import Timetable, Train, TrainType
from timetable_core.departures import (
    COLUMN_HEADINGS,
    END_OF_SERVICE,
    build_departures,
    departure_remarks,
    departure_time,
    format_clock,
    format_offset,
)
from tests.sample import load_sample

TT = load_sample()
BASE = Train("07:43", 7, 43, "急行", "港町", notes=("中央から各駅停車", "女性専用車"))


def view(direction, *args, count=5, offset=0):
    return build_departures(TT, direction, datetime(*args), count, offset)


class FormatTest(unittest.TestCase):
    def test_departure_time(self):
        self.assertEqual(departure_time(BASE), "7:43")
        self.assertEqual(departure_time(replace(BASE, time="00:05", hour=0, minute=5)), "0:05")
        self.assertEqual(departure_time(replace(BASE, time="12:00", hour=12, minute=0)), "12:00")

    def test_departure_remarks(self):
        self.assertEqual(departure_remarks(TT, BASE), "中央から各停 / 女性専用車")
        self.assertEqual(departure_remarks(TT, replace(BASE, notes=())), "")
        # Short names come from the data; longer names are replaced first
        tt = Timetable("X", [], [TrainType("普通"), TrainType("区間普通", "区普"), TrainType("各駅", "各")])
        self.assertEqual(departure_remarks(tt, replace(BASE, notes=("A駅から区間普通",))), "A駅から区普")
        self.assertEqual(departure_remarks(tt, replace(BASE, notes=("B駅から各駅",))), "B駅から各")
        # Only the notes are shortened, not the "当駅始発" label added after them
        tt = Timetable("X", [], [TrainType("当駅", "当")])
        self.assertEqual(departure_remarks(tt, replace(BASE, notes=("当駅止まり",), starts_here=True)),
                         "当止まり / 当駅始発")

    def test_format_clock(self):
        self.assertEqual(format_clock(datetime(2026, 12, 14, 7, 40, 5)), "7:40:05")
        self.assertEqual(format_clock(datetime(2026, 12, 14, 0, 0, 0)), "0:00:00")

    def test_column_headings(self):
        self.assertEqual(COLUMN_HEADINGS, ("発車時刻", "種別", "行先", "備考"))


class BuildDeparturesTest(unittest.TestCase):
    def test_morning(self):
        v = view("up", 2026, 12, 14, 7, 40, 15)
        self.assertEqual((v.direction, v.day_type, v.clock, v.offset, v.message),
                         ("中央・港町方面", "平日ダイヤ", "7:40:15", None, None))
        self.assertEqual([(r.time, r.type_name, r.type_label, r.destination) for r in v.rows], [
            ("7:43", "急行", "急行", "港町"),
            ("7:45", "区間急行", "区急", "中央"),
            ("7:47", "各駅停車", "各停", "中央"),
            ("7:50", "急行", "急行", "中央"),
            ("7:52", "区間急行", "区急", "港町"),
        ])
        self.assertEqual(v.rows[0].remarks, "中央から各停 / 女性専用車")

    def test_count(self):
        self.assertEqual([r.time for r in view("up", 2026, 12, 14, 7, 40, 15, count=2).rows], ["7:43", "7:45"])
        self.assertEqual(len(view("up", 2026, 12, 14, 7, 40, 15, count=100).rows), 10)  # the rest of the day

    def test_few_rows(self):
        v = view("up", 2026, 12, 15, 0, 0)
        self.assertEqual([r.time for r in v.rows], ["0:05", "0:20"])
        self.assertIsNone(v.message)

    def test_end_of_service(self):
        v = view("up", 2026, 12, 15, 0, 25)
        self.assertEqual((v.rows, v.message), ([], END_OF_SERVICE))

    def test_holiday_and_other_directions(self):
        v = view("down", 2027, 1, 11, 8, 0)
        self.assertEqual((v.direction, v.day_type), ("高原方面", "土休日ダイヤ"))
        v = view("down", 2026, 12, 14, 17, 0)
        self.assertIn("平野から各停", [r.remarks for r in v.rows])
        # Without short_name the full name is shown; a direction without trains is over all day
        v = view("branch", 2026, 12, 14, 10, 0)
        self.assertEqual((v.direction, v.rows, v.message), ("支線（運休中）", [], END_OF_SERVICE))


class OffsetTest(unittest.TestCase):
    """--offset: trains from now + N minutes, while the clock keeps the actual time."""

    def test_format_offset(self):
        self.assertEqual((format_offset(10), format_offset(120), format_offset(0)), ("+10分", "+120分", None))

    def test_trains_after_offset_but_actual_clock(self):
        v = view("up", 2026, 12, 14, 7, 40, 15, offset=10)
        self.assertEqual((v.clock, v.offset, v.day_type), ("7:40:15", "+10分", "平日ダイヤ"))
        self.assertEqual([r.time for r in v.rows], ["7:52", "7:54", "9:07", "23:50", "0:05"])
        # 7:52 disappears 10 minutes before its departure
        self.assertEqual(view("up", 2026, 12, 14, 7, 42, 0, offset=10).rows[0].time, "7:54")
        self.assertEqual(view("up", 2026, 12, 14, 7, 41, 59, offset=10).rows[0].time, "7:52")

    def test_end_of_service_comes_earlier(self):
        # Last train 0:20: over at 0:10 with a 10-minute offset
        self.assertEqual([r.time for r in view("up", 2026, 12, 15, 0, 9, 59, offset=10).rows], ["0:20"])
        v = view("up", 2026, 12, 15, 0, 10, 0, offset=10)
        self.assertEqual((v.rows, v.message), ([], END_OF_SERVICE))

    def test_service_day_follows_offset(self):
        # Tuesday 3:50 + 15 minutes = 4:05: Tuesday's timetable from the first train
        v = view("up", 2026, 12, 15, 3, 50, offset=15)
        self.assertEqual((v.message, v.rows[0].time, v.clock), (None, "5:00", "3:50:00"))
        # Sunday 3:50 + 15 minutes = Monday 4:05: the weekday timetable, while without the offset it is Sunday's
        self.assertEqual(view("up", 2026, 12, 14, 3, 50).day_type, "土休日ダイヤ")
        self.assertEqual(view("up", 2026, 12, 14, 3, 50, offset=15).day_type, "平日ダイヤ")

    def test_no_offset(self):
        self.assertEqual(view("up", 2026, 12, 14, 7, 40, 15, offset=0), view("up", 2026, 12, 14, 7, 40, 15))
        self.assertIsNone(view("up", 2026, 12, 14, 7, 40, 15).offset)


if __name__ == "__main__":
    unittest.main()
