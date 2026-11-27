"""The window of the desktop cat. What the cat does is decided in cat_brain."""
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QBitmap, QGuiApplication, QPainter, QPixmap, QRegion, QTransform
from PySide6.QtWidgets import QWidget

from .cat_brain import SPRITES, CatBrain

SPRITE_DIR = Path(__file__).with_name("assets") / "cat"
# Size of one frame in the sprite strips
SOURCE_SIZE = 384


def load_strip(name):
    """The frames of a sprite, at full size."""
    sheet = QPixmap(str(SPRITE_DIR / f"{name}.png"))
    if sheet.isNull() or sheet.height() != SOURCE_SIZE or sheet.width() != SOURCE_SIZE * SPRITES[name]:
        raise ValueError(f"Invalid sprite strip: {name}.png")
    return [sheet.copy(x, 0, SOURCE_SIZE, SOURCE_SIZE) for x in range(0, sheet.width(), SOURCE_SIZE)]


class CatWindow(QWidget):
    """A frameless window in the shape of the current sprite.

    The transparent area around the cat is cut out of the window, so clicks
    next to the cat reach whatever is under it.
    """

    # A right click on the cat: the position to open the menu at
    menu_requested = Signal(QPoint)

    def __init__(self, size, stop_distance):
        super().__init__()
        self.setWindowTitle("Marsik")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._size = size
        self.setFixedSize(size, size)

        ratio = max(screen.devicePixelRatio() for screen in QGuiApplication.screens())
        pixels = round(size * ratio)
        mode = Qt.TransformationMode.SmoothTransformation
        self._frames = {}
        self._masks = {}
        for name in SPRITES:
            frames = []
            for index, source in enumerate(load_strip(name)):
                frame = source.scaled(pixels, pixels, Qt.AspectRatioMode.KeepAspectRatio, mode)
                frame.setDevicePixelRatio(ratio)
                frames.append(frame)
                # The window shape is in logical pixels
                logical = source.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, mode)
                self._masks[name, index] = logical.mask()
            self._frames[name] = frames

        area = QGuiApplication.primaryScreen().availableGeometry()
        self._brain = CatBrain(size, area.center().x(), area.center().y(), self._bounds_at,
                               stop_distance=stop_distance)
        self._shown = None
        self._sync()

    def _bounds_at(self, x, y):
        screen = QGuiApplication.screenAt(QPoint(round(x), round(y))) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        half = self._size // 2
        return (area.left() + half, area.top() + half,
                max(area.left() + half, area.right() - half),
                max(area.top() + half, area.bottom() - half))

    def tick(self, dt, x, y):
        self._brain.tick(dt, (x, y))
        self._sync()

    def _sync(self):
        brain = self._brain
        half = self._size / 2
        position = QPoint(round(brain.x - half), round(brain.y - half))
        if position != self.pos():
            self.move(position)

        key = (brain.sprite, brain.frame, brain.mirrored)
        if key == self._shown:
            return
        self._shown = key
        mask = self._masks[brain.sprite, brain.frame]
        if brain.mirrored:
            mask = QBitmap(mask.transformed(QTransform().scale(-1, 1)))
        self.setMask(QRegion(mask))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self._brain.mirrored:
            painter.translate(self._size, 0)
            painter.scale(-1, 1)
        painter.drawPixmap(0, 0, self._frames[self._brain.sprite][self._brain.frame])

    def contextMenuEvent(self, event):
        self.menu_requested.emit(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        event.accept()
        position = event.globalPosition()
        self._brain.press((position.x(), position.y()))
        return None

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mouseReleaseEvent(event)
        event.accept()
        position = event.globalPosition()
        self._brain.release((position.x(), position.y()))
        self._sync()
        return None
