"""Transparent windows that show the scene over everything and pass clicks through."""
import time

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget


class Overlay(QWidget):
    """Covers one screen."""

    def __init__(self, scene, screen):
        super().__init__()
        self._scene = scene
        self.setWindowTitle("Marsik overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.NoDropShadowWindowHint
            # On X11 the window manager would otherwise keep the window out
            # of the panels and move it to the monitor it likes
            | Qt.WindowType.X11BypassWindowManagerHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setClipRegion(event.region())
        # The scene is in global coordinates
        painter.translate(-self.geometry().topLeft())
        self._scene.paint(painter, time.monotonic())


class Overlays:
    """One overlay per screen, shown only while the scene has something to show."""

    def __init__(self, scene):
        self._scene = scene
        self._windows = []
        application = QGuiApplication.instance()
        application.screenAdded.connect(self.rebuild)
        application.screenRemoved.connect(self.rebuild)
        self.rebuild()

    def rebuild(self, *_):
        shown = any(window.isVisible() for window in self._windows)
        self.close()
        for screen in QGuiApplication.screens():
            window = Overlay(self._scene, screen)
            screen.geometryChanged.connect(window.setGeometry)
            self._windows.append(window)
        if shown:
            self.set_visible(True)

    def set_visible(self, visible):
        for window in self._windows:
            if window.isVisible() != visible:
                window.setVisible(visible)

    def update(self, rect):
        """Repaints the part of the screens under the global rectangle."""
        area = rect.toAlignedRect().adjusted(-2, -2, 2, 2)
        for window in self._windows:
            local = area.intersected(window.geometry())
            if not local.isEmpty():
                window.update(QRect(local.topLeft() - window.geometry().topLeft(), local.size()))

    def close(self):
        for window in self._windows:
            window.close()
            window.deleteLater()
        self._windows = []
