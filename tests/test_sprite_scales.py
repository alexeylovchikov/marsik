"""Scales of the cat sprites and the tool that sets them."""
import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import application

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402

from marsik.cat_brain import SPRITES  # noqa: E402
from marsik.cat_window import (  # noqa: E402
    FLOOR, CatWindow, anchor_for, compose_frame, load_scales, load_strip, padding_for)

SIZE = 190


def _rows(frame):
    """First and last row with an opaque pixel."""
    image = frame.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    rows = [y for y in range(image.height())
            if any(image.pixelColor(x, y).alpha() > 40 for x in range(image.width()))]
    return rows[0], rows[-1]


class ScalesFileTest(unittest.TestCase):
    def test_missing_or_wrong_values_are_one(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scales.json"
            self.assertEqual(set(load_scales(path).values()), {1.0})
            path.write_text(json.dumps({"groom": 0.9, "sleep": "big", "held": 7, "sad": True,
                                        "unknown": 0.8}), encoding="utf-8")
            scales = load_scales(path)
            self.assertEqual(scales["groom"], 0.9)
            self.assertEqual([scales[name] for name in ("sleep", "held", "sad")], [1.0] * 3)
            self.assertNotIn("unknown", scales)
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(set(load_scales(path).values()), {1.0})

    def test_shipped_file_is_valid(self):
        self.assertEqual(set(load_scales()), set(SPRITES))


class ComposeTest(unittest.TestCase):
    def setUp(self):
        application()

    def test_scale_one_gives_the_frame_as_before(self):
        source = load_strip("groom")[0]
        before = source.scaled(SIZE, SIZE, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        self.assertEqual(compose_frame(source, SIZE).toImage(), before.toImage())
        self.assertEqual(padding_for(SIZE, dict.fromkeys(SPRITES, 1.0)), 0)

    def test_paws_stay_on_the_floor(self):
        source = load_strip("groom")[0]
        _, bottom = _rows(compose_frame(source, SIZE))
        self.assertLess(abs(bottom - FLOOR * SIZE), 3)
        for scale in (0.7, 1.3):
            pad = padding_for(SIZE, {"groom": scale})
            top, scaled_bottom = _rows(compose_frame(source, SIZE, scale, anchor_for("groom"), pad))
            self.assertLessEqual(abs(scaled_bottom - pad - bottom), 1, scale)
            self.assertGreater(top, 0, "the scaled cat is not cut off")

    def test_held_cat_stays_under_the_cursor(self):
        source = load_strip("held")[0]
        grip = anchor_for("held")[1] * SIZE
        top, bottom = _rows(compose_frame(source, SIZE))
        scale = 0.8
        pad = padding_for(SIZE, {"held": scale})
        scaled_top, scaled_bottom = _rows(compose_frame(source, SIZE, scale, anchor_for("held"), pad))
        self.assertLessEqual(abs(scaled_top - pad - (grip + (top - grip) * scale)), 1.5)
        self.assertLessEqual(abs(scaled_bottom - pad - (grip + (bottom - grip) * scale)), 1.5)

    def test_window_grows_for_a_larger_sprite(self):
        scales = dict.fromkeys(SPRITES, 1.0)
        window = CatWindow(SIZE, 150, scales)
        self.assertEqual(window.width(), SIZE)
        window.close()
        scales["groom"] = 1.2
        window = CatWindow(SIZE, 150, scales)
        self.assertEqual(window.width(), SIZE + 2 * padding_for(SIZE, scales))
        self.assertGreater(window.width(), SIZE)
        window.close()


class ToolTest(unittest.TestCase):
    def test_scales_are_saved_and_reverted(self):
        application()
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        from sprite_sizer import SpriteSizer

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scales.json"
            sizer = SpriteSizer(path)
            sizer._timer.stop()
            self.assertFalse(sizer.dirty)
            sizer.sprite_list.setCurrentRow(list(SPRITES).index("down"))
            sizer.scale_box.setValue(1.07)
            self.assertTrue(sizer.dirty)
            self.assertEqual(sizer.scale_slider.value(), 107)
            sizer.grab()
            sizer.save()
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(list(stored), list(SPRITES))
            self.assertEqual(stored["down"], 1.07)
            self.assertEqual(load_scales(path)["down"], 1.07)

            sizer.scale_box.setValue(0.9)
            sizer.revert()
            self.assertEqual(sizer.scales["down"], 1.07)
            self.assertFalse(sizer.dirty)
            sizer.close()

    def test_play_all_shows_every_sprite_in_order(self):
        application()
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        from sprite_sizer import FPS, SpriteSizer

        with tempfile.TemporaryDirectory() as folder:
            sizer = SpriteSizer(Path(folder) / "scales.json")
            sizer._timer.stop()
            sizer.play_box.setChecked(False)
            sizer.sprite_list.setCurrentRow(5)
            sizer.play_all_button.setChecked(True)
            self.assertEqual(sizer.current, list(SPRITES)[0])

            shown = [sizer.current]
            for _ in range(sum(max(frames, FPS) for frames in SPRITES.values())):
                sizer._advance()
                if sizer.current != shown[-1]:
                    shown.append(sizer.current)
            self.assertEqual(shown, list(SPRITES))
            self.assertFalse(sizer.play_all_button.isChecked(), "stops after the last sprite")

            # A click in the list stops the playback
            sizer.play_all_button.setChecked(True)
            sizer.sprite_list.itemClicked.emit(sizer.sprite_list.item(3))
            self.assertFalse(sizer.play_all_button.isChecked())
            sizer.close()


if __name__ == "__main__":
    unittest.main()
