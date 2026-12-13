import unittest
from datetime import datetime

from timetable_core.query import ALL_DESTINATIONS, search
from timetable_core.data import Direction, Timetable
from timetable_search.defaults import default_criteria, direction_choices
from tests.sample import load_sample

TT = load_sample()


class DefaultCriteriaTest(unittest.TestCase):
    def test_weekday(self):
        c = default_criteria(TT, datetime(2026, 12, 14, 7, 30))  # Monday
        self.assertEqual((c.direction_id, c.destination, c.day_type), ("up", ALL_DESTINATIONS, "weekday"))
        self.assertEqual((c.start, c.end), ("07:30", "08:30"))
        self.assertEqual(c.train_types, frozenset(TT.train_type_names()))
        self.assertFalse(c.starts_here_only)

    def test_weekend(self):
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 12, 10, 0)).day_type, "holiday")  # Saturday
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 13, 10, 0)).day_type, "holiday")  # Sunday

    def test_holidays_from_the_data(self):
        # Same rule as the departure board: national holidays and the data's year-end period
        self.assertEqual(default_criteria(TT, datetime(2027, 1, 11, 9, 0)).day_type, "holiday")   # Coming of Age Day
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 30, 9, 0)).day_type, "holiday")  # year-end (Wed)
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 29, 9, 0)).day_type, "weekday")  # Tuesday

    def test_operating_day(self):
        # Monday 0:30 belongs to Sunday's operating day; Saturday 3:59 to Friday's
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 14, 0, 30)).day_type, "holiday")
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 12, 3, 59)).day_type, "weekday")

    def test_late_night(self):
        c = default_criteria(TT, datetime(2026, 12, 14, 23, 30))
        self.assertEqual((c.start, c.end), ("23:30", "00:30"))
        c = default_criteria(TT, datetime(2026, 12, 14, 3, 30))
        self.assertEqual((c.start, c.end), ("03:30", "03:59"))
        search(TT, c)  # must not raise


class DirectionChoicesTest(unittest.TestCase):
    def test_names_as_they_are(self):
        self.assertEqual(direction_choices(TT), [d.name for d in TT.directions])

    def test_duplicated_names_get_ids(self):
        empty = {"weekday": [], "holiday": []}
        tt = Timetable("X", [Direction("a", "下り", empty), Direction("b", "上り", empty), Direction("c", "下り", empty)])
        choices = direction_choices(tt)
        self.assertEqual(choices, ["下り（a）", "上り", "下り（c）"])
        self.assertEqual(len(set(choices)), len(choices))


if __name__ == "__main__":
    unittest.main()
