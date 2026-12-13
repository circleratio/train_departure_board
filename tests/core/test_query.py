import unittest
from dataclasses import replace
from datetime import date, datetime

from timetable_core.clock import MSG_TIME_FORMAT
from timetable_core.data import Train
from timetable_core.query import (
    ALL_DESTINATIONS,
    MSG_TIME_ORDER,
    Criteria,
    CriteriaError,
    format_remarks,
    next_trains,
    search,
)
from tests.sample import load_sample

TT = load_sample()


def criteria(**kw):
    base = Criteria(
        direction_id="up",
        destination=ALL_DESTINATIONS,
        day_type="weekday",
        start="07:30",
        end="08:30",
        train_types=frozenset(TT.train_type_names()),
        starts_here_only=False,
    )
    return replace(base, **kw)


def times(trains):
    return [t.time for t in trains]


class SearchTest(unittest.TestCase):
    def test_destination(self):
        result = search(TT, criteria(destination="港町"))
        self.assertEqual(times(result), ["07:31", "07:43", "07:52", "07:54"])
        self.assertEqual(format_remarks(result[1]), "中央から各駅停車 / 女性専用車")
        self.assertEqual([t.type for t in result], ["区間急行", "急行", "区間急行", "各駅停車"])

    def test_no_match(self):
        result = search(TT, criteria(day_type="holiday", start="23:30", end="00:30", starts_here_only=True))
        self.assertEqual(result, [])

    def test_other_direction_and_type(self):
        result = search(TT, criteria(direction_id="down", start="18:00", end="19:00",
                                     train_types=frozenset({"特急"})))
        self.assertEqual(times(result), ["18:00"])

    def test_bounds_inclusive(self):
        result = search(TT, criteria(start="07:31", end="07:33"))
        self.assertEqual(times(result), ["07:31", "07:33"])

    def test_across_midnight(self):
        result = search(TT, criteria(start="23:30", end="00:30"))
        self.assertEqual(times(result), ["23:50", "00:05", "00:20"])

    def test_end_before_start(self):
        with self.assertRaisesRegex(CriteriaError, MSG_TIME_ORDER):
            search(TT, criteria(start="09:00", end="08:00"))
        with self.assertRaisesRegex(CriteriaError, MSG_TIME_ORDER):
            search(TT, criteria(start="00:30", end="23:30"))

    def test_same_start_end(self):
        self.assertEqual(times(search(TT, criteria(start="07:43", end="07:43"))), ["07:43"])

    def test_invalid_time(self):
        with self.assertRaisesRegex(CriteriaError, MSG_TIME_FORMAT):
            search(TT, criteria(start="7:3a"))

    def test_train_type_filter(self):
        result = search(TT, criteria(train_types=frozenset({"特急"}), start="04:00", end="03:59"))
        self.assertEqual(times(result), ["09:07"])
        self.assertEqual(search(TT, criteria(train_types=frozenset())), [])

    def test_undefined_type(self):
        result = search(TT, criteria(day_type="holiday", train_types=frozenset({"臨時"}), start="04:00", end="03:59"))
        self.assertEqual(times(result), ["00:11"])

    def test_starts_here_only(self):
        result = search(TT, criteria(start="04:00", end="03:59", starts_here_only=True))
        self.assertEqual(times(result), ["05:00", "06:40"])

    def test_destination_filter(self):
        result = search(TT, criteria(destination="山手", start="04:00", end="03:59"))
        self.assertEqual(times(result), ["00:05", "00:20"])

    def test_whole_day(self):
        result = search(TT, criteria(start="04:00", end="03:59"))
        self.assertEqual(len(result), 15)
        self.assertEqual((result[0].time, result[-1].time), ("05:00", "00:20"))


class FormatRemarksTest(unittest.TestCase):
    def make(self, **kw):
        base = Train("07:00", 7, 0, "急行", "中央")
        return replace(base, **kw)

    def test_none(self):
        self.assertEqual(format_remarks(self.make()), "")

    def test_note_only(self):
        self.assertEqual(format_remarks(self.make(notes=("平野から各駅停車",))), "平野から各駅停車")

    def test_all(self):
        # Notes keep the data order; "当駅始発" comes last
        t = self.make(notes=("中央から各駅停車", "女性専用車"), starts_here=True)
        self.assertEqual(format_remarks(t), "中央から各駅停車 / 女性専用車 / 当駅始発")
        self.assertEqual(format_remarks(self.make(starts_here=True)), "当駅始発")


class NextTrainsTest(unittest.TestCase):
    """The situations of the usage examples in doc/board/requirement.md, on the sample data."""

    def run_at(self, direction, *args):
        return next_trains(TT, direction, datetime(*args), 5)

    def test_morning(self):
        d = self.run_at("up", 2026, 12, 14, 7, 40, 15)
        self.assertEqual((d.service_date, d.day_type, d.finished), (date(2026, 12, 14), "weekday", False))
        self.assertEqual(times(d.trains), ["07:43", "07:45", "07:47", "07:50", "07:52"])
        self.assertEqual([t.type for t in d.trains], ["急行", "区間急行", "各駅停車", "急行", "区間急行"])

    def test_departure_moment(self):
        self.assertEqual(times(self.run_at("up", 2026, 12, 14, 7, 42, 59).trains)[0], "07:43")
        d = self.run_at("up", 2026, 12, 14, 7, 43, 0)
        self.assertEqual(times(d.trains), ["07:45", "07:47", "07:50", "07:52", "07:54"])

    def test_fewer_than_count(self):
        d = self.run_at("up", 2026, 12, 15, 0, 0)  # operating day 12/14 (Monday)
        self.assertEqual((d.service_date, d.day_type), (date(2026, 12, 14), "weekday"))
        self.assertEqual(times(d.trains), ["00:05", "00:20"])
        self.assertEqual([t.destination for t in d.trains], ["山手", "山手"])

    def test_end_of_service_and_4am(self):
        d = self.run_at("up", 2026, 12, 15, 0, 25)
        self.assertTrue(d.finished)
        self.assertEqual(d.trains, [])
        self.assertTrue(self.run_at("up", 2026, 12, 15, 3, 59, 59).finished)
        d = self.run_at("up", 2026, 12, 15, 4, 0, 0)
        self.assertEqual((d.service_date, d.finished), (date(2026, 12, 15), False))
        self.assertEqual(times(d.trains), ["05:00", "05:30", "06:40", "07:31", "07:33"])

    def test_holiday(self):
        d = self.run_at("up", 2027, 1, 11, 8, 0)  # Coming of Age Day
        self.assertEqual(d.day_type, "holiday")
        self.assertEqual(times(d.trains), ["09:00", "00:06", "00:11", "00:20"])

    def test_after_midnight_uses_previous_day(self):
        d = self.run_at("up", 2026, 12, 14, 0, 1)  # Monday 0:01 -> Sunday operating day
        self.assertEqual((d.service_date, d.day_type), (date(2026, 12, 13), "holiday"))
        self.assertEqual(times(d.trains), ["00:06", "00:11", "00:20"])

    def test_direction_without_trains(self):
        d = self.run_at("branch", 2026, 12, 14, 10, 0)
        self.assertEqual((d.trains, d.finished), ([], True))


if __name__ == "__main__":
    unittest.main()
