import unittest
from datetime import date, datetime

from timetable_core.holidays import HolidayCalendar
from timetable_core.clock import (
    MSG_TIME_FORMAT,
    TimeFormatError,
    parse_now,
    parse_offset,
    parse_time,
    service_date,
    service_minutes,
    timetable_day_type,
)


class ParseTimeTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_time("07:30"), 450)
        self.assertEqual(parse_time("7:30"), 450)
        self.assertEqual(parse_time("00:00"), 0)
        self.assertEqual(parse_time("23:59"), 1439)
        self.assertEqual(parse_time(" 08:05 "), 485)

    def test_invalid(self):
        for text in ["24:00", "07:60", "7:3a", "", "0730", "7:3", "123:00"]:
            with self.subTest(text=text), self.assertRaisesRegex(TimeFormatError, MSG_TIME_FORMAT):
                parse_time(text)


class ServiceMinutesTest(unittest.TestCase):
    def test_order(self):
        self.assertGreater(service_minutes(parse_time("03:59")), service_minutes(parse_time("04:00")))
        self.assertGreater(service_minutes(parse_time("00:05")), service_minutes(parse_time("23:59")))
        self.assertEqual(service_minutes(parse_time("00:05")), 1445)


class ServiceDateTest(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(service_date(datetime(2026, 12, 14, 3, 59, 59)), date(2026, 12, 13))
        self.assertEqual(service_date(datetime(2026, 12, 14, 4, 0, 0)), date(2026, 12, 14))
        self.assertEqual(service_date(datetime(2026, 12, 14, 0, 1)), date(2026, 12, 13))
        self.assertEqual(service_date(datetime(2027, 1, 1, 1, 0)), date(2026, 12, 31))


class TimetableDayTypeTest(unittest.TestCase):
    def test_types(self):
        cases = {
            date(2026, 12, 14): "weekday",   # Monday
            date(2026, 12, 12): "holiday",   # Saturday
            date(2026, 12, 13): "holiday",   # Sunday
            date(2027, 1, 11): "holiday",    # Coming of Age Day
            date(2027, 3, 22): "holiday",    # substitute holiday
            date(2026, 9, 22): "holiday",    # citizens' holiday
            date(2026, 12, 30): "weekday",   # Wednesday; no year-end rule without a calendar
        }
        for d, expected in cases.items():
            with self.subTest(d=d):
                self.assertEqual(timetable_day_type(d), expected)

    def test_timetable_day_type_with_calendar(self):
        year_end = HolidayCalendar(periods=(((12, 30), (1, 3)),))
        self.assertEqual(timetable_day_type(date(2026, 12, 29), year_end), "weekday")  # Tuesday
        self.assertEqual(timetable_day_type(date(2026, 12, 30), year_end), "holiday")  # Wednesday
        self.assertEqual(timetable_day_type(date(2027, 1, 4), year_end), "weekday")    # Monday
        no_national = HolidayCalendar(national_holidays=False)
        self.assertEqual(timetable_day_type(date(2027, 1, 11), no_national), "weekday")  # Coming of Age Day
        self.assertEqual(timetable_day_type(date(2027, 1, 9), no_national), "holiday")   # Saturday stays


class ParseNowTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_now("2026-12-14 07:40"), datetime(2026, 12, 14, 7, 40))
        self.assertEqual(parse_now("2026-12-14 07:40:15"), datetime(2026, 12, 14, 7, 40, 15))
        self.assertEqual(parse_now(" 2026-12-14 7:40 "), datetime(2026, 12, 14, 7, 40))

    def test_invalid(self):
        for text in ["abc", "", "2026-12-14", "2026/12/14 07:40", "2026-13-01 07:40", "2026-12-14 25:00"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_now(text)


class ParseOffsetTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual([parse_offset(t) for t in ("0", "10", "120", " 15 ")], [0, 10, 120, 15])

    def test_invalid(self):
        for text in ["-5", "121", "1.5", "abc", "", "１０", "+10"]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "0〜120"):
                parse_offset(text)


if __name__ == "__main__":
    unittest.main()
