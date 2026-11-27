"""Ties everything together: the tray icon, the timer, the windows."""
import sys
import time

from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtGui import QAction, QGuiApplication, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .cat_window import CatWindow, load_strip
from .effects import Scene
from .inputs import Inputs
from .overlay import Overlays
from .prefs import PrefsWindow
from .settings import Settings

TICK_INTERVAL = 16


def app_icon():
    """The sitting cat, cut out of its sprite."""
    frame = load_strip("groom")[0].toImage()
    # Trim the empty margins so that the cat fills the icon
    left, top, right, bottom = frame.width(), frame.height(), 0, 0
    for y in range(0, frame.height(), 2):
        for x in range(0, frame.width(), 2):
            if frame.pixelColor(x, y).alpha() > 16:
                left, top = min(left, x), min(top, y)
                right, bottom = max(right, x), max(bottom, y)
    side = max(right - left, bottom - top) + 8
    square = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
    square.fill(Qt.GlobalColor.transparent)
    painter = QPainter(square)
    painter.drawImage((side - (right - left)) // 2 - left, (side - (bottom - top)) // 2 - top, frame)
    painter.end()
    return QIcon(QPixmap.fromImage(square))


class Marsik(QObject):
    def __init__(self, settings=None, inputs=None):
        super().__init__()
        self.settings = settings or Settings()
        self.inputs = inputs or Inputs()
        ratio = max(screen.devicePixelRatio() for screen in QGuiApplication.screens())
        self.scene = Scene(self.settings, ratio)
        self.overlays = Overlays(self.scene)
        self.cat = None
        self.prefs = None
        self._icon = app_icon()
        self._last_tick = time.monotonic()

        self._create_tray()
        self.settings.changed.connect(self._on_changed)
        self._reload_cat()

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.tick)
        self._timer.start(TICK_INTERVAL)

    def _create_tray(self):
        self._menu = QMenu()
        self._switches = {}
        for key, text in (("indicator/active", self.tr("Mouse indicator")),
                          ("trail/enabled", self.tr("Pointer trail")),
                          ("cat/enabled", self.tr("Cat"))):
            action = QAction(text, self._menu, checkable=True)
            action.setChecked(self.settings.get(key))
            action.toggled.connect(lambda value, key=key: self.settings.set(key, value))
            self._menu.addAction(action)
            self._switches[key] = action
        self._sync_trail_label()
        self._menu.addSeparator()
        self._menu.addAction(self.tr("Settings"), self.show_prefs)
        self._menu.addAction(self.tr("Quit"), QGuiApplication.instance().quit)

        self.tray = QSystemTrayIcon(self._icon, self)
        self.tray.setToolTip("Marsik")
        self.tray.setContextMenu(self._menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.has_tray = QSystemTrayIcon.isSystemTrayAvailable()
        if self.has_tray:
            self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_prefs()

    def _sync_trail_label(self):
        # Tell in the menu that the trail needs Ctrl, when it is set up that way
        always = self.settings.get("trail/trigger") == "always"
        self._switches["trail/enabled"].setText(
            self.tr("Pointer trail") if always else self.tr("Pointer trail (hold Ctrl)"))

    def _on_changed(self, key):
        if key in self._switches:
            self._switches[key].setChecked(self.settings.get(key))
        if key == "trail/trigger":
            self._sync_trail_label()
        if key.startswith("cat/"):
            self._reload_cat()

    def _reload_cat(self):
        if self.cat:
            self.cat.close()
            self.cat.deleteLater()
            self.cat = None
        if not self.settings.get("cat/enabled"):
            return
        # The cat is a toy: a broken sprite must not take the rest down
        try:
            self.cat = CatWindow(self.settings.get("cat/size"),
                                 self.settings.get("cat/stop_distance"))
            # The same menu as in the tray, for desktops that hide the icon
            self.cat.menu_requested.connect(self._menu.popup)
            self.cat.show()
        except (OSError, ValueError) as error:
            print(f"marsik: cannot show the cat: {error}", file=sys.stderr)
            self.cat = None

    def show_prefs(self):
        if self.prefs is None:
            self.prefs = PrefsWindow(self.settings)
            self.prefs.setWindowIcon(self._icon)
        self.prefs.show()
        self.prefs.raise_()
        self.prefs.activateWindow()

    def tick(self):
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now
        state = self.inputs.poll()

        dirty = self.scene.tick(now, state)
        self.overlays.set_visible(self.scene.has_content)
        if dirty is not None:
            self.overlays.update(dirty)
        if self.cat:
            self.cat.tick(dt, state.x, state.y)

    def shutdown(self):
        self._timer.stop()
        self.overlays.close()
        if self.cat:
            self.cat.close()
        self.tray.hide()
