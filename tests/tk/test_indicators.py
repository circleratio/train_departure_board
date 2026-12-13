import unittest

from timetable_tk.indicators import Palette, render_checkbox, render_radio

BG = (0xF0, 0xF0, 0xF0)
PAL = Palette(background=BG)


class RenderTest(unittest.TestCase):
    def test_size_includes_gap(self):
        for render in (render_checkbox, render_radio):
            rows = render(24, 8, False, False, PAL)
            self.assertEqual(len(rows), 24)
            self.assertTrue(all(len(r) == 32 for r in rows))

    def test_gap_and_corners_are_background(self):
        for render in (render_checkbox, render_radio):
            rows = render(24, 8, True, False, PAL)
            self.assertEqual(rows[12][30], BG)  # in the gap
        self.assertEqual(render_radio(24, 0, True, False, PAL)[0][0], BG)  # outside the circle

    def test_checkbox_states(self):
        off = render_checkbox(24, 0, False, False, PAL)
        on = render_checkbox(24, 0, True, False, PAL)
        self.assertEqual(off[12][12], PAL.fill)      # white inside when unchecked
        self.assertEqual(on[4][4], PAL.accent)       # accent fill when checked
        self.assertIn(PAL.mark, [px for row in on for px in row])  # check mark drawn

    def test_radio_states(self):
        off = render_radio(24, 0, False, False, PAL)
        on = render_radio(24, 0, True, False, PAL)
        self.assertEqual(off[12][12], PAL.fill)
        self.assertEqual(on[12][12], PAL.mark)       # white center dot
        self.assertEqual(on[12][3], PAL.accent)      # accent ring

    def test_hover_changes_color(self):
        self.assertEqual(render_checkbox(24, 0, True, True, PAL)[4][4], PAL.accent_hover)
        self.assertEqual(render_radio(24, 0, False, True, PAL)[12][12], PAL.fill_hover)


if __name__ == "__main__":
    unittest.main()
