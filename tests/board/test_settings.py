import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from timetable_board.settings import load_direction, save_direction, settings_path

IDS = ["up", "down_keio", "down_sagamihara"]


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "sub" / "board.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_round_trip(self):
        self.assertTrue(save_direction(self.path, "down_keio"))
        self.assertEqual(load_direction(self.path, IDS), "down_keio")

    def test_missing_file(self):
        self.assertEqual(load_direction(self.path, IDS), "up")

    def test_broken_json(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ broken", encoding="utf-8")
        self.assertEqual(load_direction(self.path, IDS), "up")

    def test_not_an_object(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("[1, 2]", encoding="utf-8")
        self.assertEqual(load_direction(self.path, IDS), "up")

    def test_unknown_id(self):
        save_direction(self.path, "nowhere")
        self.assertEqual(load_direction(self.path, IDS), "up")

    def test_save_failure_returns_false(self):
        blocker = Path(self.tmp.name) / "file"
        blocker.write_text("x", encoding="utf-8")
        # The parent "directory" is a regular file, so the save must fail
        self.assertFalse(save_direction(blocker / "board.json", "up"))

    def test_settings_path_windows(self):
        with mock.patch.object(os, "name", "nt"), mock.patch.dict(os.environ, {"APPDATA": r"C:\AppData"}):
            self.assertEqual(settings_path(), Path(r"C:\AppData") / "timetable-tools" / "board.json")

    def test_settings_path_without_appdata(self):
        env = {k: v for k, v in os.environ.items() if k != "APPDATA"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(settings_path(), Path.home() / ".config" / "timetable-tools" / "board.json")


if __name__ == "__main__":
    unittest.main()
