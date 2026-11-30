"""The window of the desktop cat. What the cat does is decided in cat_brain."""
import json
import math
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QBitmap, QGuiApplication, QPainter, QPixmap, QRegion, QTransform
from PySide6.QtWidgets import QWidget

from .cat_brain import BASE_SIZE, HELD_OFFSET, SPRITES, CatBrain

SPRITE_DIR = Path(__file__).with_name("assets") / "cat"
# Size of one frame in the sprite strips
SOURCE_SIZE = 384
# Extra size of each sprite, so that the cat looks the same size in all of
# them. Set with tools/sprite_sizer.py; a sprite that is not there has 1.0.
SCALES_FILE = SPRITE_DIR / "scales.json"
SCALE_LIMITS = (0.5, 1.5)
# Where the paws touch the ground in most frames, as a part of the frame height
FLOOR = 300 / SOURCE_SIZE


def load_strip(name):
    """The frames of a sprite, at full size."""
    sheet = QPixmap(str(SPRITE_DIR / f"{name}.png"))
    if sheet.isNull() or sheet.height() != SOURCE_SIZE or sheet.width() != SOURCE_SIZE * SPRITES[name]:
        raise ValueError(f"Invalid sprite strip: {name}.png")
    return [sheet.copy(x, 0, SOURCE_SIZE, SOURCE_SIZE) for x in range(0, sheet.width(), SOURCE_SIZE)]


def load_scales(path=SCALES_FILE):
    """The scale of every sprite; 1.0 for one that is missing or wrong in the file."""
    scales = dict.fromkeys(SPRITES, 1.0)
    try:
        stored = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return scales
    if not isinstance(stored, dict):
        return scales
    low, high = SCALE_LIMITS
    for name in SPRITES:
        value = stored.get(name)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high:
            scales[name] = float(value)
    return scales


def anchor_for(name):
    """The point of the frame that stays in place when the sprite is scaled.

    Paws stay on the ground; the held cat stays under the cursor that holds it.
    Both points are in the middle horizontally, so mirroring is unaffected.
    """
    if name == "held":
        return 0.5, 0.5 - HELD_OFFSET / BASE_SIZE
    return 0.5, FLOOR


def padding_for(size, scales):
    """How much a frame of size pixels grows on each side to fit every scaled sprite."""
    pad = 0.0
    for name, scale in scales.items():
        if scale > 1:
            anchor_x, anchor_y = anchor_for(name)
            grow = (scale - 1) * size
            pad = max(pad, grow * anchor_x, grow * (1 - anchor_x),
                      grow * anchor_y, grow * (1 - anchor_y))
    return math.ceil(pad)


def compose_frame(source, size, scale=1.0, anchor=(0.5, FLOOR), pad=0, ratio=1.0):
    """A frame drawn into a square of size + 2 * pad logical pixels."""
    mode = Qt.TransformationMode.SmoothTransformation
    if scale == 1 and pad == 0:
        pixels = round(size * ratio)
        frame = source.scaled(pixels, pixels, Qt.AspectRatioMode.KeepAspectRatio, mode)
        frame.setDevicePixelRatio(ratio)
        return frame

    total = round((size + 2 * pad) * ratio)
    frame = QPixmap(total, total)
    frame.fill(Qt.GlobalColor.transparent)
    scaled_size = max(1, round(size * scale * ratio))
    scaled = source.scaled(scaled_size, scaled_size, Qt.AspectRatioMode.KeepAspectRatio, mode)
    # The anchor is at the same place as in the unscaled frame
    anchor_x = (pad + anchor[0] * size) * ratio
    anchor_y = (pad + anchor[1] * size) * ratio
    painter = QPainter(frame)
    painter.drawPixmap(QPointF(anchor_x - anchor[0] * scaled_size,
                               anchor_y - anchor[1] * scaled_size), scaled)
    painter.end()
    frame.setDevicePixelRatio(ratio)
    return frame


class CatWindow(QWidget):
    """A frameless window in the shape of the current sprite.

    The transparent area around the cat is cut out of the window, so clicks
    next to the cat reach whatever is under it.
    """

    # A right click on the cat: the position to open the menu at
    menu_requested = Signal(QPoint)

    def __init__(self, size, stop_distance, scales=None):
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
        scales = load_scales() if scales is None else scales
        pad = padding_for(size, scales)
        # The window is larger than the cat when a sprite is scaled up
        self._size = size + 2 * pad
        self.setFixedSize(self._size, self._size)

        ratio = max(screen.devicePixelRatio() for screen in QGuiApplication.screens())
        self._frames = {}
        self._masks = {}
        for name in SPRITES:
            scale, anchor = scales.get(name, 1.0), anchor_for(name)
            frames = []
            for index, source in enumerate(load_strip(name)):
                frames.append(compose_frame(source, size, scale, anchor, pad, ratio))
                # The window shape is in logical pixels
                self._masks[name, index] = compose_frame(source, size, scale, anchor, pad).mask()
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
        hovered = self._brain.state == "sulk-sleep" and self.mask().contains(
            self.mapFromGlobal(QPoint(round(x), round(y))))
        self._brain.tick(dt, (x, y), hovered=hovered)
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
