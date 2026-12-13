import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import timetable_core
from timetable_cli.__main__ import main, parse_count
from tests.sample import SAMPLE_PATH


def run(*argv, data_path=SAMPLE_PATH):
    """Run main and return (exit code, stdout lines, stderr text); SystemExit gives its code."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv), data_path=data_path)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue().splitlines(), err.getvalue()


class OutputTest(unittest.TestCase):
    def test_defaults(self):
        code, lines, err = run("--now", "2026-12-14 07:40:15")
        self.assertEqual(code, 0)
        self.assertEqual(lines[0], "中央・港町方面  平日ダイヤ  7:40:15")
        self.assertEqual(lines[1], "発車時刻  種別  行先  備考")
        self.assertEqual(len(lines), 2 + 5)   # first direction, 5 trains
        self.assertEqual(err, "")

    def test_offset_count_direction(self):
        code, lines, _ = run("--offset", "10", "--count", "2", "--now", "2026-12-14 07:40:15")
        self.assertEqual((code, lines[0]), (0, "中央・港町方面  +10分  平日ダイヤ  7:40:15"))
        self.assertEqual(lines[2:], ["    7:52  区急  港町", "    7:54  各停  港町"])
        code, lines, _ = run("--direction", "down", "--count", "3", "--now", "2026-12-14 18:00")
        self.assertEqual(lines, ["高原方面  平日ダイヤ  18:00:00", "発車時刻  種別  行先  備考",
                                 "   18:10  急行  高原  平野から各停"])   # 18:00 departs exactly now

    def test_end_of_service(self):
        for argv in (("--now", "2026-12-15 00:25"), ("--direction", "branch", "--now", "2026-12-14 10:00")):
            with self.subTest(argv=argv):
                code, lines, _ = run(*argv)
                self.assertEqual((code, lines[1:]), (0, ["本日の運転は終了しました"]))


class OptionsTest(unittest.TestCase):
    def test_list_directions(self):
        expected = ["up  上り（中央・港町・山手方面）", "down  下り（平野・高原方面）", "branch  支線（運休中）"]
        self.assertEqual(run("--list-directions")[:2], (0, expected))
        # The --direction id is not checked when listing
        self.assertEqual(run("--list-directions", "--direction", "nowhere")[:2], (0, expected))

    def test_version(self):
        self.assertEqual(run("--version")[:2], (0, [f"timetable_cli {timetable_core.__version__}"]))
        # --version and --help do not read the data
        self.assertEqual(run("--version", data_path=Path("nothing.json"))[0], 0)
        code, lines, _ = run("--help", data_path=Path("nothing.json"))
        self.assertEqual(code, 0)
        self.assertTrue(any("--list-directions" in line for line in lines))

    def test_argument_errors(self):
        for argv in (("--offset", "121"), ("--count", "0"), ("--count", "101"), ("--now", "abc"), ("--foo",),
                     ("--list-directions", "--count", "0")):
            with self.subTest(argv=argv):
                code, lines, err = run(*argv)
                self.assertEqual((code, lines), (2, []))
                self.assertIn("usage:", err)

    def test_unknown_direction(self):
        code, lines, err = run("--direction", "nowhere")
        self.assertEqual((code, lines), (2, []))
        self.assertIn("方面の id が見つかりません: nowhere", err)
        self.assertIn("up＝上り（中央・港町・山手方面）, down＝下り（平野・高原方面）, branch＝支線（運休中）", err)


class DataErrorTest(unittest.TestCase):
    def test_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nothing.json"
            code, lines, err = run(data_path=missing)
            self.assertEqual((code, lines), (1, []))
            self.assertIn("時刻表ファイルを開けません", err)
            # Argument mistakes are found first (exit code 2), then the data (1), then the direction (2)
            self.assertEqual(run("--count", "0", data_path=missing)[0], 2)
            self.assertEqual(run("--direction", "nowhere", data_path=missing)[0], 1)


class ParseCountTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual([parse_count(t) for t in ("1", "5", "100", " 3 ")], [1, 5, 100, 3])

    def test_invalid(self):
        for text in ("0", "101", "-1", "1.5", "abc", "５", ""):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "1〜100"):
                parse_count(text)


if __name__ == "__main__":
    unittest.main()
