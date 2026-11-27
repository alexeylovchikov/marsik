import os
import unittest

from tests.helpers import FakeInputs, application, state, temporary_settings

from marsik.app import Marsik
from marsik.inputs import Inputs
from marsik.settings import DEFAULTS, Settings


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.settings, self._path = temporary_settings()

    def tearDown(self):
        os.unlink(self._path)

    def test_defaults_types_and_limits(self):
        for key, default in DEFAULTS.items():
            self.assertEqual(self.settings.get(key), default)
        self.settings.set("indicator/size", "9999")
        self.assertEqual(self.settings.get("indicator/size"), 500)
        self.settings.set("trail/effect", "fireworks")
        self.assertEqual(self.settings.get("trail/effect"), "line")
        self.settings.set("cat/enabled", "false")
        self.assertIs(self.settings.get("cat/enabled"), False)

    def test_values_survive_a_restart_and_reset(self):
        changes = []
        self.settings.changed.connect(changes.append)
        self.settings.set("trail/duration", 900)
        self.settings.set("trail/duration", 900)
        self.assertEqual(changes, ["trail/duration"])

        self.settings._store.sync()
        again = Settings(type(self.settings._store)(self._path, self.settings._store.format()))
        self.assertEqual(again.get("trail/duration"), 900)
        again.reset()
        self.assertEqual(again.get("trail/duration"), DEFAULTS["trail/duration"])


class AppTest(unittest.TestCase):
    def setUp(self):
        application()
        self.settings, self._path = temporary_settings()
        self.inputs = FakeInputs()
        self.app = Marsik(self.settings, self.inputs)
        self.app._timer.stop()

    def tearDown(self):
        self.app.shutdown()
        os.unlink(self._path)

    def test_cat_follows_the_setting(self):
        from marsik.cat_window import load_scales, padding_for

        def window_size(size):
            # Larger sprites need room around the cat
            return size + 2 * padding_for(size, load_scales())

        self.assertIsNotNone(self.app.cat)
        self.assertEqual(self.app.cat.width(), window_size(DEFAULTS["cat/size"]))
        self.assertFalse(self.app.cat.mask().isEmpty())
        self.settings.set("cat/size", 96)
        self.assertEqual(self.app.cat.width(), window_size(96))
        self.settings.set("cat/enabled", False)
        self.assertIsNone(self.app.cat)
        self.assertFalse(self.app._switches["cat/enabled"].isChecked())

    def test_cat_runs_to_the_pointer_and_sits_at_the_set_distance(self):
        self.settings.set("cat/stop_distance", 100)
        cat = self.app.cat
        start = cat._brain.x
        self.inputs.state = state(start + 300, cat._brain.y)
        for _ in range(200):
            cat.tick(0.016, self.inputs.state.x, self.inputs.state.y)
            if cat._brain.state == "groom":
                break
        self.assertEqual(cat._brain.state, "groom")
        self.assertAlmostEqual(self.inputs.state.x - cat._brain.x, 100, places=3)
        self.assertEqual(cat.x(), round(cat._brain.x - cat.width() / 2))

    def test_overlays_show_only_while_there_is_something(self):
        windows = self.app.overlays._windows
        self.assertGreaterEqual(len(windows), 1)
        self.app.tick()
        self.assertFalse(any(window.isVisible() for window in windows))
        self.app._switches["indicator/active"].setChecked(True)
        self.assertTrue(self.settings.get("indicator/active"))
        self.app.tick()
        self.assertTrue(all(window.isVisible() for window in windows))
        self.settings.set("indicator/active", False)
        self.app.tick()
        self.assertFalse(any(window.isVisible() for window in windows))

    def test_icon_is_the_cat_head(self):
        self.assertFalse(self.app.icon.isNull())
        image = self.app.icon.pixmap(64, 64).toImage()
        # The corners are transparent, the middle of the face is not
        self.assertEqual(image.pixelColor(1, 1).alpha(), 0)
        self.assertGreater(image.pixelColor(32, 40).alpha(), 240)
        self.assertFalse(self.app.tray.icon().isNull())

    def test_tray_menu_and_settings_window(self):
        labels = [action.text() for action in self.app._menu.actions()]
        self.assertEqual(labels, ["Mouse indicator", "Pointer trail (hold Ctrl)", "Cat", "",
                                  "Settings", "Quit"])
        self.settings.set("trail/trigger", "always")
        self.assertEqual(self.app._menu.actions()[1].text(), "Pointer trail")

        self.app.show_prefs()
        self.assertTrue(self.app.prefs.isVisible())
        self.assertFalse(self.app.prefs._trail_shape.isEnabled())
        self.settings.set("trail/effect", "sparkles")
        self.assertTrue(self.app.prefs._trail_shape.isEnabled())
        self.settings.reset()
        self.assertFalse(self.app.prefs._trail_shape.isEnabled())
        self.app.prefs.close()

    def test_overlay_erases_what_it_drew_before(self):
        """The overlay repaints only a part of itself; the old shape must go."""
        self.settings.set("cat/enabled", False)
        self.settings.set("indicator/active", True)
        window = self.app.overlays._windows[0]
        origin = window.geometry().topLeft()

        def alpha_at(x, y):
            application().processEvents()
            image = window.screen().grabWindow(window.winId()).toImage()
            return image.pixelColor(x - origin.x(), y - origin.y() - 30).alpha()

        # The default shape is a ring: its outline is 30 pixels from the center
        self.inputs.state = state(origin.x() + 200, origin.y() + 200)
        self.app.tick()
        self.assertGreater(alpha_at(origin.x() + 200, origin.y() + 200), 0)

        self.inputs.state = state(origin.x() + 500, origin.y() + 400)
        self.app.tick()
        self.assertEqual(alpha_at(origin.x() + 200, origin.y() + 200), 0)
        self.assertGreater(alpha_at(origin.x() + 500, origin.y() + 400), 0)

    def test_right_click_on_the_cat_opens_the_menu(self):
        from PySide6.QtCore import QPoint
        self.app.cat.menu_requested.emit(QPoint(10, 10))
        application().processEvents()
        self.assertTrue(self.app._menu.isVisible())
        self.app._menu.hide()

    def test_system_input_can_be_polled(self):
        polled = Inputs().poll()
        self.assertIsInstance(polled.x, int)
        self.assertIsInstance(polled.left, bool)


class TranslationTest(unittest.TestCase):
    EXPECTED = {
        "ru": ["Индикатор мыши", "След указателя (зажмите Ctrl)", "Кот", "", "Настройки", "Выход"],
        "de": ["Mausindikator", "Zeigerspur (Strg gedrückt halten)", "Katze", "", "Einstellungen",
               "Beenden"],
        "fr": ["Indicateur de souris", "Traînée du pointeur (maintenir Ctrl)", "Chat", "",
               "Paramètres", "Quitter"],
        "nl": ["Muisindicator", "Aanwijzerspoor (houd Ctrl ingedrukt)", "Kat", "", "Instellingen",
               "Afsluiten"],
    }

    def test_interface_is_shown_in_each_language(self):
        from PySide6.QtCore import QLocale
        from PySide6.QtWidgets import QLabel

        from marsik.__main__ import install_translations

        for language, labels in self.EXPECTED.items():
            translators = install_translations(application(), QLocale(language))
            settings, path = temporary_settings()
            app = Marsik(settings, FakeInputs())
            app._timer.stop()
            try:
                self.assertEqual([action.text() for action in app._menu.actions()], labels)
                app.show_prefs()
                texts = {label.text() for label in app.prefs.findChildren(QLabel)}
                # Nothing of the English interface is left
                for english in ("Enable", "Size", "Click colors", "How to play",
                                "Animation that follows the mouse"):
                    self.assertNotIn(english, texts, language)
                self.assertFalse(any("Support the project" in text for text in texts), language)
                self.assertNotEqual(app.prefs.start_at_login.text(), "Start at login", language)
                app.prefs.close()
            finally:
                app.shutdown()
                os.unlink(path)
                for translator in translators:
                    application().removeTranslator(translator)

    def test_unknown_language_stays_english(self):
        from PySide6.QtCore import QLocale

        from marsik.__main__ import install_translations

        translators = install_translations(application(), QLocale("ja"))
        try:
            self.assertFalse(any("marsik" in translator.filePath() for translator in translators))
        finally:
            for translator in translators:
                application().removeTranslator(translator)


if __name__ == "__main__":
    unittest.main()
