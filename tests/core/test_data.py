import json
from datetime import date
import tempfile
import unittest
from pathlib import Path

from timetable_core.data import TimetableLoadError, load_timetable
from tests.sample import load_sample


class LoadSampleDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tt = load_sample()

    def test_station_and_directions(self):
        self.assertEqual(self.tt.station, "サンプル")
        self.assertEqual([d.id for d in self.tt.directions], ["up", "down", "branch"])
        self.assertEqual([d.label for d in self.tt.directions], ["中央・港町方面", "高原方面", "支線（運休中）"])

    def test_train_counts(self):
        counts = {(d.id, day): len(trains) for d in self.tt.directions for day, trains in d.timetables.items()}
        self.assertEqual(counts, {("up", "weekday"): 15, ("up", "holiday"): 5, ("down", "weekday"): 3,
                                  ("down", "holiday"): 1, ("branch", "weekday"): 0, ("branch", "holiday"): 0})

    def test_train_fields(self):
        t = next(t for t in self.tt.direction("up").timetables["weekday"] if t.time == "07:43")
        self.assertEqual((t.hour, t.minute, t.type, t.destination, t.notes),
                         (7, 43, "急行", "港町", ("中央から各駅停車", "女性専用車")))
        self.assertFalse(t.starts_here)

    def test_destinations(self):
        # Most trains first (weekday and holiday together); ties keep the order of first appearance
        self.assertEqual(self.tt.direction("up").destinations(), ["中央", "港町", "山手"])
        self.assertEqual(self.tt.direction("down").destinations(), ["平野", "高原"])
        self.assertEqual(self.tt.direction("branch").destinations(), [])

    def test_train_types(self):
        # Defined types in data order, then the undefined "臨時" used by a train
        self.assertEqual(self.tt.train_type_names(), ["特急", "急行", "区間急行", "各駅停車", "臨時"])

    def test_calendar_and_colors(self):
        self.assertEqual(self.tt.holiday_calendar.periods, (((12, 30), (1, 3)),))
        self.assertEqual(self.tt.holiday_calendar.dates, frozenset({date(2027, 5, 6)}))
        self.assertEqual(self.tt.board_colors, {"time": "#ff8800"})


class LoadErrorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        path = self.dir / "t.json"
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_file(self):
        with self.assertRaises(TimetableLoadError):
            load_timetable(self.dir / "nothing.json")

    def test_broken_json(self):
        with self.assertRaises(TimetableLoadError):
            load_timetable(self.write("{ broken"))

    def test_missing_key(self):
        data = {"station": "調布", "directions": [{"id": "up", "name": "上り", "timetables": {"weekday": []}}]}
        with self.assertRaisesRegex(TimetableLoadError, "holiday"):
            load_timetable(self.write(json.dumps(data)))

    def test_wrong_type(self):
        with self.assertRaises(TimetableLoadError):
            load_timetable(self.write(json.dumps({"station": "調布", "directions": 3})))

    def test_empty_directions(self):
        with self.assertRaises(TimetableLoadError):
            load_timetable(self.write(json.dumps({"station": "調布", "directions": []})))


def _direction(direction_id, name, short_name=None):
    d = {"id": direction_id, "name": name, "timetables": {"weekday": [], "holiday": []}}
    if short_name is not None:
        d["short_name"] = short_name
    return d


class DataDefinedDirectionsTest(unittest.TestCase):
    # Reuse the temporary-file helpers without inheriting LoadErrorTest's tests
    setUp = LoadErrorTest.setUp
    tearDown = LoadErrorTest.tearDown
    write = LoadErrorTest.write

    def test_any_number_of_directions(self):
        dirs = [_direction(f"d{i}", f"方面{i}") for i in range(4)]
        dirs[1]["short_name"] = "短い名前"
        tt = load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs})))
        self.assertEqual([d.id for d in tt.directions], ["d0", "d1", "d2", "d3"])
        self.assertEqual(tt.direction("d1").label, "短い名前")
        self.assertEqual(tt.direction("d2").label, "方面2")  # falls back to the full name

    def test_train_types_from_data(self):
        dirs = [_direction("a", "A")]
        dirs[0]["timetables"]["weekday"] = [
            {"time": f"07:0{i}", "hour": 7, "minute": i, "type": name, "destination": "X",
             "starts_here": False} for i, name in enumerate(["普通", "準急", "臨時"])]
        types = [{"name": "準急", "short_name": "準", "color": "#123abc"}, {"name": "普通"}, {"name": "未使用"}]
        tt = load_timetable(self.write(json.dumps({"station": "テスト", "train_types": types, "directions": dirs})))
        # Defined types keep the data order (even unused ones); undefined types used by trains follow
        self.assertEqual(tt.train_type_names(), ["準急", "普通", "未使用", "臨時"])
        self.assertEqual((tt.train_type("準急").label, tt.train_type("準急").color), ("準", "#123abc"))
        self.assertEqual((tt.train_type("普通").label, tt.train_type("普通").color), ("普通", None))
        self.assertEqual(tt.train_type("どこにも無い").label, "どこにも無い")

    def test_train_types_optional(self):
        dirs = [_direction("a", "A")]
        dirs[0]["timetables"]["holiday"] = [{"time": "07:00", "hour": 7, "minute": 0, "type": "普通",
                                             "destination": "X", "starts_here": False}]
        tt = load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs})))
        self.assertEqual(tt.train_type_names(), ["普通"])

    def test_bad_train_types(self):
        dirs = [_direction("a", "A")]
        for types, pattern in (([{"name": "急行", "color": "green"}], "#rrggbb"),
                               ([{"name": "急行"}, {"name": "急行"}], "重複"),
                               ([{"color": "#000000"}], "name"),
                               (["急行"], "")):
            with self.subTest(types=types), self.assertRaisesRegex(TimetableLoadError, pattern):
                load_timetable(self.write(json.dumps({"station": "テスト", "train_types": types, "directions": dirs})))

    def test_board_colors(self):
        dirs = [_direction("a", "A")]
        tt = load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs,
                                                   "board_colors": {"background": "#102030"}})))
        self.assertEqual(tt.board_colors, {"background": "#102030"})
        self.assertEqual(load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs}))).board_colors, {})
        for colors in ({"background": "black"}, ["#000000"]):
            with self.subTest(colors=colors), self.assertRaisesRegex(TimetableLoadError, "board_colors"):
                load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs, "board_colors": colors})))

    def test_holiday_calendar(self):
        dirs = [_direction("a", "A")]
        cal = {"national_holidays": False, "periods": [{"from": "12-30", "to": "01-03"}, {"from": "02-29", "to": "02-29"}],
               "dates": ["2027-05-06"]}
        tt = load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs, "holiday_calendar": cal})))
        c = tt.holiday_calendar
        self.assertFalse(c.national_holidays)
        self.assertEqual(c.periods, (((12, 30), (1, 3)), ((2, 29), (2, 29))))
        self.assertEqual(c.dates, frozenset({date(2027, 5, 6)}))
        default = load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs}))).holiday_calendar
        self.assertEqual((default.national_holidays, default.periods, default.dates), (True, (), frozenset()))

    def test_bad_holiday_calendar(self):
        dirs = [_direction("a", "A")]
        for cal in ({"periods": [{"from": "13-01", "to": "01-03"}]}, {"periods": [{"from": "02-30", "to": "03-01"}]},
                    {"periods": [{"from": "12-30"}]}, {"periods": [{"from": "1-1", "to": "01-03"}]},
                    {"dates": ["2027-02-30"]}, {"dates": ["2027/05/06"]}, {"dates": [20270506]},
                    {"national_holidays": "yes"}, ["12-30"]):
            with self.subTest(cal=cal), self.assertRaises(TimetableLoadError):
                load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs, "holiday_calendar": cal})))

    def test_train_notes(self):
        dirs = [_direction("a", "A")]
        dirs[0]["timetables"]["weekday"] = [
            {"time": "07:00", "hour": 7, "minute": 0, "type": "普通", "destination": "X"},
            {"time": "07:10", "hour": 7, "minute": 10, "type": "普通", "destination": "X",
             "starts_here": True, "notes": ["ワンマン", "", "4両編成"]},
        ]
        trains = load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs}))).direction("a").timetables["weekday"]
        self.assertEqual([(t.starts_here, t.notes) for t in trains], [(False, ()), (True, ("ワンマン", "4両編成"))])

    def test_bad_train_notes(self):
        base = {"time": "07:00", "hour": 7, "minute": 0, "type": "普通", "destination": "X"}
        for extra in ({"notes": "ワンマン"}, {"notes": [1]}, {"starts_here": "yes"}):
            dirs = [_direction("a", "A")]
            dirs[0]["timetables"]["weekday"] = [{**base, **extra}]
            with self.subTest(extra=extra), self.assertRaises(TimetableLoadError):
                load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs})))

    def test_bad_train_time(self):
        base = {"time": "07:00", "hour": 7, "minute": 0, "type": "普通", "destination": "X"}
        for extra in ({"time": "7:00"}, {"time": "24:00", "hour": 24}, {"time": "07:60", "minute": 60},
                      {"time": 700}, {"hour": 8}, {"minute": 5}):
            dirs = [_direction("a", "A")]
            dirs[0]["timetables"]["weekday"] = [{**base, **extra}]
            with self.subTest(extra=extra), self.assertRaisesRegex(TimetableLoadError, "time"):
                load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs})))

    def test_duplicate_id(self):
        dirs = [_direction("a", "A"), _direction("a", "B")]
        with self.assertRaisesRegex(TimetableLoadError, "重複"):
            load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs})))

    def test_empty_id(self):
        with self.assertRaisesRegex(TimetableLoadError, "空"):
            load_timetable(self.write(json.dumps({"station": "テスト", "directions": [_direction("", "A")]})))


if __name__ == "__main__":
    unittest.main()
