import unittest
from datetime import date, datetime

from timetable_core.clock import (
    MSG_TIME_FORMAT,
    TimeFormatError,
    day_type_of,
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


class DayTypeTest(unittest.TestCase):
    def test_day_type_of(self):
        self.assertEqual(day_type_of(date(2026, 12, 11)), "weekday")  # Friday
        self.assertEqual(day_type_of(date(2026, 12, 12)), "holiday")  # Saturday
        self.assertEqual(day_type_of(date(2026, 12, 13)), "holiday")  # Sunday
        self.assertEqual(day_type_of(date(2026, 12, 14)), "weekday")  # Monday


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
            date(2026, 12, 29): "weekday",   # Tuesday before the year-end period
            date(2026, 12, 30): "holiday",   # year-end period (Wednesday)
            date(2027, 1, 4): "weekday",     # Monday after the year-end period
        }
        for d, expected in cases.items():
            with self.subTest(d=d):
                self.assertEqual(timetable_day_type(d), expected)


if __name__ == "__main__":
    unittest.main()
