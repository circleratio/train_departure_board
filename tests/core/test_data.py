import json
import tempfile
import unittest
from pathlib import Path

from timetable_core.data import TimetableLoadError, default_json_path, load_timetable


class LoadRealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tt = load_timetable(default_json_path())

    def test_station_and_directions(self):
        self.assertEqual(self.tt.station, "調布")
        self.assertEqual([d.id for d in self.tt.directions], ["up", "down_keio", "down_sagamihara"])

    def test_train_counts(self):
        counts = {(d.id, day): len(trains) for d in self.tt.directions for day, trains in d.timetables.items()}
        self.assertEqual(counts[("up", "weekday")], 382)
        self.assertEqual(counts[("up", "holiday")], 365)
        self.assertEqual(counts[("down_keio", "weekday")], 218)
        self.assertEqual(counts[("down_keio", "holiday")], 214)
        self.assertEqual(counts[("down_sagamihara", "weekday")], 169)
        self.assertEqual(counts[("down_sagamihara", "holiday")], 149)

    def test_train_fields(self):
        t = next(t for t in self.tt.direction("up").timetables["weekday"] if t.time == "07:43")
        self.assertEqual((t.type, t.destination, t.note), ("急行", "本八幡", "新線新宿から各駅停車"))
        self.assertTrue(t.women_only_car)
        self.assertFalse(t.starts_here)

    def test_destinations(self):
        up = self.tt.direction("up").destinations()
        self.assertEqual(up[0], "新宿")
        self.assertIn("本八幡", up)
        self.assertEqual(len(up), len(set(up)))
        self.assertEqual(set(self.tt.direction("down_sagamihara").destinations()), {"橋本", "京王多摩センター", "若葉台"})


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

    def test_duplicate_id(self):
        dirs = [_direction("a", "A"), _direction("a", "B")]
        with self.assertRaisesRegex(TimetableLoadError, "重複"):
            load_timetable(self.write(json.dumps({"station": "テスト", "directions": dirs})))

    def test_empty_id(self):
        with self.assertRaisesRegex(TimetableLoadError, "空"):
            load_timetable(self.write(json.dumps({"station": "テスト", "directions": [_direction("", "A")]})))


if __name__ == "__main__":
    unittest.main()
