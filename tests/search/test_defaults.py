import unittest
from datetime import datetime

from timetable_core.data import default_json_path, load_timetable
from timetable_core.query import ALL_DESTINATIONS, TRAIN_TYPES, search
from timetable_search.defaults import default_criteria

TT = load_timetable(default_json_path())


class DefaultCriteriaTest(unittest.TestCase):
    def test_weekday(self):
        c = default_criteria(TT, datetime(2026, 12, 14, 7, 30))  # Monday
        self.assertEqual((c.direction_id, c.destination, c.day_type), ("up", ALL_DESTINATIONS, "weekday"))
        self.assertEqual((c.start, c.end), ("07:30", "08:30"))
        self.assertEqual(c.train_types, frozenset(TRAIN_TYPES))
        self.assertFalse(c.starts_here_only)

    def test_weekend(self):
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 12, 10, 0)).day_type, "holiday")  # Saturday
        self.assertEqual(default_criteria(TT, datetime(2026, 12, 13, 10, 0)).day_type, "holiday")  # Sunday

    def test_late_night(self):
        c = default_criteria(TT, datetime(2026, 12, 14, 23, 30))
        self.assertEqual((c.start, c.end), ("23:30", "00:30"))
        c = default_criteria(TT, datetime(2026, 12, 14, 3, 30))
        self.assertEqual((c.start, c.end), ("03:30", "03:59"))
        search(TT, c)  # must not raise


if __name__ == "__main__":
    unittest.main()
