import unittest
from datetime import datetime

from timetable_core.departures import build_departures
from timetable_cli.output import display_width, format_departures, format_directions, format_table
from tests.sample import load_sample

TT = load_sample()


class DisplayWidthTest(unittest.TestCase):
    def test_widths(self):
        for text, width in (("a", 1), ("1", 1), ("/", 1), (" ", 1), ("あ", 2), ("漢", 2), ("・", 2), ("ヶ", 2),
                            ("０", 2), ("7:43", 4), ("本八幡", 6), ("", 0)):
            with self.subTest(text=text):
                self.assertEqual(display_width(text), width)

    def test_ambiguous_characters_are_narrow(self):
        # Windows Terminal shows East Asian Ambiguous characters in one column
        self.assertEqual((display_width("○"), display_width("※")), (1, 1))


class FormatTableTest(unittest.TestCase):
    def test_alignment_by_display_width(self):
        lines = format_table(("時刻", "行先", "備考"), [("7:43", "本八幡", "a"), ("12:00", "X", "")],
                             right_aligned=(True, False, False))
        self.assertEqual(lines, [
            " 時刻  行先    備考",
            " 7:43  本八幡  a",
            "12:00  X",          # empty last column: no trailing spaces
        ])
        self.assertEqual(len({display_width(line.split("  ")[0]) for line in lines}), 1)

    def test_no_trailing_spaces(self):
        for line in format_table(("A", "B"), [("x", ""), ("", "")], right_aligned=(False, False)):
            self.assertEqual(line, line.rstrip())


class FormatDeparturesTest(unittest.TestCase):
    def test_trains(self):
        view = build_departures(TT, "up", datetime(2026, 12, 14, 7, 40, 15), 5)
        self.assertEqual(format_departures(view), [
            "中央・港町方面  平日ダイヤ  7:40:15",
            "発車時刻  種別  行先  備考",
            "    7:43  急行  港町  中央から各停 / 女性専用車",
            "    7:45  区急  中央  女性専用車",
            "    7:47  各停  中央",
            "    7:50  急行  中央",
            "    7:52  区急  港町",
        ])

    def test_offset_in_header(self):
        view = build_departures(TT, "up", datetime(2026, 12, 14, 7, 40, 15), 2, offset_minutes=10)
        self.assertEqual(format_departures(view), [
            "中央・港町方面  +10分  平日ダイヤ  7:40:15",
            "発車時刻  種別  行先  備考",
            "    7:52  区急  港町",
            "    7:54  各停  港町",
        ])

    def test_end_of_service(self):
        view = build_departures(TT, "up", datetime(2026, 12, 15, 0, 25), 5)
        self.assertEqual(format_departures(view), ["中央・港町方面  平日ダイヤ  0:25:00", "本日の運転は終了しました"])
        view = build_departures(TT, "branch", datetime(2026, 12, 14, 10, 0), 5)
        self.assertEqual(format_departures(view), ["支線（運休中）  平日ダイヤ  10:00:00", "本日の運転は終了しました"])

    def test_wide_destination_widens_the_column(self):
        view = build_departures(TT, "up", datetime(2026, 12, 14, 23, 0), 3)
        self.assertEqual(format_departures(view)[1:], [
            "発車時刻  種別  行先  備考",
            "   23:50  各停  中央",
            "    0:05  各停  山手",
            "    0:20  各停  山手",
        ])


class FormatDirectionsTest(unittest.TestCase):
    def test_ids_and_names_in_data_order(self):
        self.assertEqual(format_directions(TT), [
            "up  上り（中央・港町・山手方面）",
            "down  下り（平野・高原方面）",
            "branch  支線（運休中）",
        ])


if __name__ == "__main__":
    unittest.main()
