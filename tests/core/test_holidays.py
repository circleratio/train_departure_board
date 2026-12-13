import unittest
from datetime import date

from timetable_core.holidays import (
    HolidayCalendar,
    autumnal_equinox_day,
    is_national_holiday,
    national_holidays,
    vernal_equinox_day,
)


class NationalHolidays2026Test(unittest.TestCase):
    # Cabinet Office list for 2026
    EXPECTED = {
        date(2026, 1, 1): "元日",
        date(2026, 1, 12): "成人の日",
        date(2026, 2, 11): "建国記念の日",
        date(2026, 2, 23): "天皇誕生日",
        date(2026, 3, 20): "春分の日",
        date(2026, 4, 29): "昭和の日",
        date(2026, 5, 3): "憲法記念日",
        date(2026, 5, 4): "みどりの日",
        date(2026, 5, 5): "こどもの日",
        date(2026, 5, 6): "振替休日",
        date(2026, 7, 20): "海の日",
        date(2026, 8, 11): "山の日",
        date(2026, 9, 21): "敬老の日",
        date(2026, 9, 22): "国民の休日",
        date(2026, 9, 23): "秋分の日",
        date(2026, 10, 12): "スポーツの日",
        date(2026, 11, 3): "文化の日",
        date(2026, 11, 23): "勤労感謝の日",
    }

    def test_full_list(self):
        self.assertEqual(national_holidays(2026), self.EXPECTED)

    def test_is_national_holiday(self):
        self.assertTrue(is_national_holiday(date(2026, 9, 22)))
        self.assertTrue(is_national_holiday(date(2026, 5, 6)))
        self.assertFalse(is_national_holiday(date(2026, 5, 7)))
        self.assertFalse(is_national_holiday(date(2026, 12, 14)))


class OtherYearsTest(unittest.TestCase):
    def test_2027_substitute_and_happy_monday(self):
        h = national_holidays(2027)
        self.assertEqual(h[date(2027, 1, 11)], "成人の日")
        self.assertEqual(h[date(2027, 3, 21)], "春分の日")  # Sunday
        self.assertEqual(h[date(2027, 3, 22)], "振替休日")
        self.assertEqual(h[date(2027, 7, 19)], "海の日")
        self.assertEqual(h[date(2027, 9, 20)], "敬老の日")
        self.assertEqual(h[date(2027, 10, 11)], "スポーツの日")
        self.assertEqual(len(h), 17)

    def test_2025(self):
        h = national_holidays(2025)
        self.assertEqual(h[date(2025, 2, 24)], "振替休日")  # 2/23 is Sunday
        self.assertEqual(h[date(2025, 5, 6)], "振替休日")   # 5/4 is Sunday
        self.assertEqual(h[date(2025, 11, 24)], "振替休日")  # 11/23 is Sunday
        self.assertEqual(len(h), 19)

    def test_substitute_skips_consecutive_holidays(self):
        # 2025-05-04 (Sun): 5/5 is already a holiday, so the substitute holiday moves to 5/6
        h = national_holidays(2025)
        self.assertEqual(h[date(2025, 5, 5)], "こどもの日")
        self.assertEqual(h[date(2025, 5, 6)], "振替休日")

    def test_equinoxes(self):
        self.assertEqual((vernal_equinox_day(2025), autumnal_equinox_day(2025)), (20, 23))
        self.assertEqual((vernal_equinox_day(2026), autumnal_equinox_day(2026)), (20, 23))
        self.assertEqual((vernal_equinox_day(2028), autumnal_equinox_day(2028)), (20, 22))


class HolidayCalendarTest(unittest.TestCase):
    def test_period_wrapping_the_year_end(self):
        cal = HolidayCalendar(national_holidays=False, periods=(((12, 30), (1, 3)),))
        self.assertFalse(cal.is_holiday(date(2026, 12, 29)))
        for d in [date(2026, 12, 30), date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 3)]:
            self.assertTrue(cal.is_holiday(d), d)
        self.assertFalse(cal.is_holiday(date(2027, 1, 4)))

    def test_period_within_a_year(self):
        cal = HolidayCalendar(national_holidays=False, periods=(((8, 13), (8, 16)),))
        self.assertEqual([cal.is_holiday(date(2027, 8, d)) for d in (12, 13, 16, 17)], [False, True, True, False])

    def test_dates_and_national_holidays(self):
        cal = HolidayCalendar(dates=frozenset({date(2027, 5, 6)}))
        self.assertTrue(cal.is_holiday(date(2027, 5, 6)))      # one-off date
        self.assertFalse(cal.is_holiday(date(2028, 5, 8)))     # Monday, not listed
        self.assertTrue(cal.is_holiday(date(2027, 1, 11)))     # national holiday
        self.assertFalse(HolidayCalendar(national_holidays=False).is_holiday(date(2027, 1, 11)))

    def test_default_has_no_periods(self):
        self.assertFalse(HolidayCalendar().is_holiday(date(2026, 12, 30)))


if __name__ == "__main__":
    unittest.main()
