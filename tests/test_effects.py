import math
import os
import random
import unittest

from tests.helpers import state, temporary_settings

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

from marsik.effects import CLICK_DURATION, LINE_MAX_SAMPLES, TRAIL_MAX_PIECES, Scene, smooth_stroke


def render(scene, now, width=400, height=300):
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    scene.paint(painter, now)
    painter.end()
    return image


def painted(image):
    """Number of pixels that are not fully transparent, sampled."""
    return sum(1 for y in range(0, image.height(), 2) for x in range(0, image.width(), 2)
               if image.pixelColor(x, y).alpha() > 0)


class SmoothStrokeTest(unittest.TestCase):
    def test_short_strokes_are_kept(self):
        points = [(0, 0, 0.0), (10, 0, 0.1)]
        self.assertEqual(smooth_stroke(points), points)

    def test_keeps_the_ends_and_stays_inside(self):
        points = [(100 + 80 * math.cos(i * 0.5), 100 + 80 * math.sin(i * 0.5), i * 0.016)
                  for i in range(20)]
        samples = smooth_stroke(points)
        self.assertEqual(samples[0], points[0])
        for got, want in zip(samples[-1], points[-1]):
            self.assertAlmostEqual(got, want)
        self.assertGreater(len(samples), len(points) * 3)
        for x, y, _ in samples:
            self.assertLessEqual(math.hypot(x - 100, y - 100), 80.001)
        times = [sample[2] for sample in samples]
        self.assertEqual(times, sorted(times))

    def test_long_lines_are_capped(self):
        points = [(i * 300 % 1900, i * 170 % 1000, i * 0.016) for i in range(400)]
        self.assertLess(len(smooth_stroke(points)), LINE_MAX_SAMPLES + 3 * len(points))


class SceneTest(unittest.TestCase):
    def setUp(self):
        self.settings, self._path = temporary_settings()
        self.scene = Scene(self.settings, rng=random.Random(1))

    def tearDown(self):
        os.unlink(self._path)

    def test_nothing_is_shown_by_default(self):
        self.scene.tick(0.0, state(100, 100))
        self.scene.tick(0.1, state(120, 100, left=True))
        self.assertFalse(self.scene.has_content)
        self.assertEqual(painted(render(self.scene, 0.1)), 0)

    def test_indicator_follows_the_pointer_and_flashes_on_click(self):
        self.settings.set("indicator/active", True)
        dirty = self.scene.tick(0.0, state(100, 100))
        self.assertTrue(dirty.contains(100, 100))
        at_rest = painted(render(self.scene, 0.0))
        self.assertGreater(at_rest, 0)

        self.scene.tick(0.016, state(100, 100, left=True))
        self.assertGreater(painted(render(self.scene, 0.2)), at_rest)
        # The indicator takes the color of the click while the flash lasts
        self.assertEqual(self.scene._flash_color, self.settings.get("indicator/left_color"))
        # Holding the button does not start another flash
        self.scene.tick(0.032, state(100, 100, left=True))
        self.assertEqual(len(self.scene._flashes), 1)

        self.scene.tick(0.1, state(100, 100))
        self.scene.tick(0.1 + CLICK_DURATION, state(100, 100))
        self.assertEqual(self.scene._flashes, [])
        self.assertIsNone(self.scene._flash_color)

    def test_each_button_has_its_color_and_switch(self):
        self.settings.set("indicator/active", True)
        self.settings.set("indicator/right_enabled", False)
        self.scene.tick(0.0, state(50, 50))
        self.scene.tick(0.01, state(50, 50, middle=True))
        self.assertEqual(self.scene._flashes[-1][3], self.settings.get("indicator/middle_color"))
        self.scene.tick(0.02, state(50, 50, right=True))
        self.assertEqual(len(self.scene._flashes), 1)

    def test_clicks_are_highlighted_without_the_shape(self):
        self.settings.set("indicator/active", True)
        self.settings.set("indicator/show_shape", False)
        self.scene.tick(0.0, state(100, 100))
        self.assertEqual(painted(render(self.scene, 0.0)), 0)
        self.scene.tick(0.016, state(100, 100, left=True))
        self.assertGreater(painted(render(self.scene, 0.1)), 0)

    def test_trail_needs_ctrl_unless_set_to_always(self):
        for i in range(30):
            self.scene.tick(i * 0.016, state(50 + i * 8, 100))
        self.assertFalse(self.scene.has_content)

        for i in range(30):
            self.scene.tick(1 + i * 0.016, state(50 + i * 8, 100, ctrl=True))
        self.assertGreater(len(self.scene._points), 10)
        self.assertGreater(painted(render(self.scene, 1.5)), 0)

        # The line fades away once Ctrl is released
        self.scene.tick(1.5, state(300, 100))
        self.scene.tick(1.5 + 0.5, state(300, 100))
        self.assertFalse(self.scene.has_content)

        self.settings.set("trail/trigger", "always")
        for i in range(10):
            self.scene.tick(3 + i * 0.016, state(50 + i * 8, 100))
        self.assertTrue(self.scene.has_content)

    def test_piece_effects(self):
        self.settings.set("trail/trigger", "always")
        self.settings.set("trail/duration", 1000)
        for effect, per_step in (("ripples", 1), ("comet", 1), ("sparkles", 3)):
            for shape in (0, 14):
                self.settings.set("trail/effect", effect)
                self.settings.set("trail/shape", shape)
                self.assertEqual(self.scene._pieces, [])
                for i in range(12):
                    self.scene.tick(i * 0.016, state(60 + i * 25, 150))
                self.assertEqual(len(self.scene._pieces), 11 * per_step, (effect, shape))
                self.assertGreater(painted(render(self.scene, 0.3)), 0, (effect, shape))
                # The pointer stays where it stopped; the pieces fade away
                self.scene.tick(5.0, state(60 + 11 * 25, 150))
                self.assertEqual(self.scene._pieces, [])

    def test_pieces_are_capped(self):
        self.settings.set("trail/trigger", "always")
        self.settings.set("trail/effect", "sparkles")
        self.settings.set("trail/duration", 5000)
        for i in range(400):
            self.scene.tick(i * 0.001, state((i * 97) % 1900, (i * 53) % 1000))
        self.assertEqual(len(self.scene._pieces), TRAIL_MAX_PIECES)

    def test_turning_things_off_clears_them(self):
        self.settings.set("indicator/active", True)
        self.scene.tick(0.0, state(100, 100, ctrl=True))
        self.scene.tick(0.016, state(140, 100, left=True, ctrl=True))
        self.assertTrue(self.scene.has_content)
        self.settings.set("indicator/active", False)
        self.settings.set("trail/enabled", False)
        self.scene.tick(0.032, state(160, 100, ctrl=True))
        self.assertFalse(self.scene.has_content)


if __name__ == "__main__":
    unittest.main()
