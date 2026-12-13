import unittest
from datetime import datetime

from timetable_board.timesource import OffsetClock, SystemClock, parse_now


class ParseNowTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_now("2026-12-14 07:40"), datetime(2026, 12, 14, 7, 40))
        self.assertEqual(parse_now("2026-12-14 07:40:15"), datetime(2026, 12, 14, 7, 40, 15))
        self.assertEqual(parse_now(" 2026-12-14 7:40 "), datetime(2026, 12, 14, 7, 40))

    def test_invalid(self):
        for text in ["abc", "", "2026-12-14", "2026/12/14 07:40", "2026-13-01 07:40", "2026-12-14 25:00"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_now(text)


class ClockTest(unittest.TestCase):
    def test_offset_clock_advances_with_monotonic(self):
        ticks = [100.0]
        clock = OffsetClock(datetime(2026, 12, 14, 7, 42, 55), monotonic=lambda: ticks[0])
        self.assertEqual(clock.now(), datetime(2026, 12, 14, 7, 42, 55))
        ticks[0] = 105.5
        self.assertEqual(clock.now(), datetime(2026, 12, 14, 7, 43, 0, 500000))

    def test_system_clock(self):
        before = datetime.now()
        now = SystemClock().now()
        self.assertLessEqual(before, now)


if __name__ == "__main__":
    unittest.main()
