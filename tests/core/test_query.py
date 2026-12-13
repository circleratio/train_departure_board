import unittest
from dataclasses import replace
from datetime import date, datetime

from timetable_core.clock import MSG_TIME_FORMAT
from timetable_core.data import Train, default_json_path, load_timetable
from timetable_core.query import (
    ALL_DESTINATIONS,
    MSG_TIME_ORDER,
    TRAIN_TYPES,
    Criteria,
    CriteriaError,
    format_remarks,
    next_trains,
    search,
)

TT = load_timetable(default_json_path())


def criteria(**kw):
    base = Criteria(
        direction_id="up",
        destination=ALL_DESTINATIONS,
        day_type="weekday",
        start="07:30",
        end="08:30",
        train_types=frozenset(TRAIN_TYPES),
        starts_here_only=False,
    )
    return replace(base, **kw)


def times(trains):
    return [t.time for t in trains]


class SearchRequirementExamplesTest(unittest.TestCase):
    def test_example1_up_honyawata(self):
        result = search(TT, criteria(destination="本八幡"))
        self.assertEqual(times(result), ["07:31", "07:43", "07:52", "07:54"])
        self.assertEqual(format_remarks(result[1]), "新線新宿から各駅停車 / 女性専用車")
        self.assertEqual([t.type for t in result], ["区間急行", "急行", "区間急行", "各駅停車"])

    def test_example2_sagamihara_last_starting_trains(self):
        result = search(TT, criteria(direction_id="down_sagamihara", day_type="holiday",
                                     start="23:30", end="00:30", starts_here_only=True))
        self.assertEqual(result, [])

    def test_example3_keio_limited_express(self):
        result = search(TT, criteria(direction_id="down_keio", start="18:00", end="19:00",
                                     train_types=frozenset({"特急"})))
        self.assertEqual(times(result), ["18:00", "18:10", "18:21", "18:30", "18:41", "18:50", "19:00"])
        self.assertTrue(all(t.destination == "京王八王子" for t in result))


class SearchTest(unittest.TestCase):
    def test_bounds_inclusive(self):
        result = search(TT, criteria(start="07:31", end="07:33"))
        self.assertEqual(times(result), ["07:31", "07:33"])

    def test_across_midnight(self):
        result = search(TT, criteria(start="23:30", end="00:30"))
        self.assertEqual(times(result), ["23:31", "23:32", "23:37", "23:41", "23:42", "23:50",
                                         "23:56", "23:58", "00:05", "00:11", "00:20"])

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
        result = search(TT, criteria(train_types=frozenset({"快速"}), start="09:00", end="09:59"))
        self.assertEqual(times(result), ["09:07", "09:18", "09:37", "09:57"])
        self.assertEqual(search(TT, criteria(train_types=frozenset())), [])

    def test_starts_here_only(self):
        result = search(TT, criteria(start="04:00", end="03:59", starts_here_only=True))
        self.assertEqual(times(result), ["06:40", "07:14"])

    def test_destination_filter(self):
        result = search(TT, criteria(destination="つつじヶ丘", start="04:00", end="03:59"))
        self.assertTrue(result)
        self.assertTrue(all(t.destination == "つつじヶ丘" for t in result))

    def test_whole_day(self):
        result = search(TT, criteria(start="04:00", end="03:59"))
        self.assertEqual(len(result), 382)
        self.assertEqual((result[0].time, result[-1].time), ("05:00", "00:20"))


class FormatRemarksTest(unittest.TestCase):
    def make(self, **kw):
        base = Train("07:00", 7, 0, "急行", "新宿", False, False, None)
        return replace(base, **kw)

    def test_none(self):
        self.assertEqual(format_remarks(self.make()), "")

    def test_note_only(self):
        self.assertEqual(format_remarks(self.make(note="高幡不動から各駅停車")), "高幡不動から各駅停車")

    def test_all(self):
        t = self.make(note="新線新宿から各駅停車", starts_here=True, women_only_car=True)
        self.assertEqual(format_remarks(t), "新線新宿から各駅停車 / 当駅始発 / 女性専用車")


class NextTrainsTest(unittest.TestCase):
    """Usage examples from doc/board/requirement.md."""

    def run_at(self, direction, *args):
        return next_trains(TT, direction, datetime(*args), 5)

    def test_example1_morning(self):
        d = self.run_at("up", 2026, 12, 14, 7, 40, 15)
        self.assertEqual((d.service_date, d.day_type, d.finished), (date(2026, 12, 14), "weekday", False))
        self.assertEqual(times(d.trains), ["07:43", "07:45", "07:47", "07:50", "07:52"])
        self.assertEqual([t.type for t in d.trains], ["急行", "区間急行", "各駅停車", "急行", "区間急行"])

    def test_example2_departure_moment(self):
        self.assertEqual(times(self.run_at("up", 2026, 12, 14, 7, 42, 59).trains)[0], "07:43")
        d = self.run_at("up", 2026, 12, 14, 7, 43, 0)
        self.assertEqual(times(d.trains), ["07:45", "07:47", "07:50", "07:52", "07:54"])

    def test_example3_fewer_than_count(self):
        d = self.run_at("up", 2026, 12, 15, 0, 10)  # operating day 12/14 (Monday)
        self.assertEqual((d.service_date, d.day_type), (date(2026, 12, 14), "weekday"))
        self.assertEqual(times(d.trains), ["00:11", "00:20"])
        self.assertEqual([t.destination for t in d.trains], ["つつじヶ丘", "桜上水"])

    def test_example4_end_of_service_and_4am(self):
        d = self.run_at("up", 2026, 12, 15, 0, 25)
        self.assertTrue(d.finished)
        self.assertEqual(d.trains, [])
        self.assertTrue(self.run_at("up", 2026, 12, 15, 3, 59, 59).finished)
        d = self.run_at("up", 2026, 12, 15, 4, 0, 0)
        self.assertEqual((d.service_date, d.finished), (date(2026, 12, 15), False))
        self.assertEqual(times(d.trains), ["05:00", "05:05", "05:08", "05:19", "05:25"])

    def test_example5_holiday(self):
        d = self.run_at("down_sagamihara", 2027, 1, 11, 9, 0)
        self.assertEqual(d.day_type, "holiday")
        holiday = [t.time for t in TT.direction("down_sagamihara").timetables["holiday"] if t.hour == 9]
        self.assertEqual(times(d.trains), holiday[:5])

    def test_example6_after_midnight_uses_previous_day(self):
        d = self.run_at("up", 2026, 12, 14, 0, 1)  # Monday 0:01 -> Sunday operating day
        self.assertEqual((d.service_date, d.day_type), (date(2026, 12, 13), "holiday"))
        self.assertEqual(times(d.trains), ["00:06", "00:11", "00:20"])


if __name__ == "__main__":
    unittest.main()
