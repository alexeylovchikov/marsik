"""The mouse indicator, the click flashes and the pointer trail.

Scene keeps what is on the screen and draws it; the overlay windows only show
it. Everything is in global logical coordinates and animated by time, so the
effects do not depend on the system's animation settings.
"""
import math
import random
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

SHAPES = Path(__file__).with_name("assets") / "shapes"

CLICK_DURATION = 0.5
TRAIL_MAX_PIECES = 150
# Ripples start at the set size, like the mouse indicator, and spread out
RIPPLE_END_SCALE = 2.0
SPARKLES_PER_STEP = 3
# The line is drawn with straight pieces of this length, in pixels
LINE_STEP = 4.0
LINE_MAX_STEPS = 24
# A long line is drawn with longer pieces to keep repainting fast
LINE_MAX_SAMPLES = 600
LINE_MAX_POINTS = 2000
# Number of steps the line fades and thins in
LINE_SHADES = 48


def ease_out_quad(t):
    return t * (2 - t)


def ease_in_quad(t):
    return t * t


def ease_out_cubic(t):
    return 1 - (1 - t) ** 3


def smooth_stroke(points):
    """Turns polled pointer positions of one stroke into a smooth curve.

    Corners are rounded with quadratic Bezier curves between the midpoints of
    neighbouring segments. points and the result are lists of (x, y, time);
    the result is closely spaced, so that the color and the width of the line
    can change gradually along it.
    """
    count = len(points)
    if count < 3:
        return list(points)

    total = sum(math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])
                for i in range(1, count))
    step = max(LINE_STEP, total / LINE_MAX_SAMPLES)

    def mid(a, b):
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)

    samples = [points[0]]

    def add_curve(start, control, end):
        length = (math.hypot(control[0] - start[0], control[1] - start[1])
                  + math.hypot(end[0] - control[0], end[1] - control[1]))
        steps = min(LINE_MAX_STEPS, max(1, math.ceil(length / step)))
        for i in range(1, steps + 1):
            u = i / steps
            a, b, c = (1 - u) * (1 - u), 2 * u * (1 - u), u * u
            samples.append(tuple(a * start[k] + b * control[k] + c * end[k] for k in range(3)))

    # Straight from the first point to the first midpoint
    start = mid(points[0], points[1])
    add_curve(points[0], mid(points[0], start), start)
    for i in range(1, count - 1):
        end = mid(points[i], points[i + 1])
        add_curve(start, points[i], end)
        start = end
    add_curve(start, mid(start, points[-1]), points[-1])
    return samples


class ShapeCache:
    """Renders the SVG shapes in a color and a size, once."""

    def __init__(self):
        self._pixmaps = {}
        self._sources = {}

    def get(self, shape, color, size, ratio):
        """A pixmap of the shape, size logical pixels wide, for the pixel ratio."""
        key = (shape, color, size, ratio)
        pixmap = self._pixmaps.get(key)
        if pixmap is None:
            if len(self._pixmaps) > 64:
                self._pixmaps.clear()
            pixmap = self._pixmaps[key] = self._render(shape, color, size, ratio)
        return pixmap

    def _render(self, shape, color, size, ratio):
        source = self._sources.get(shape)
        if source is None:
            source = self._sources[shape] = (SHAPES / f"{shape}.svg").read_text(encoding="utf-8")
        renderer = QSvgRenderer(source.replace('fill="#000000"', f'fill="{color}"', 1).encode())

        pixels = max(1, round(size * ratio))
        image = QImage(pixels, pixels, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        renderer.render(painter, QRectF(0, 0, pixels, pixels))
        painter.end()
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(ratio)
        return pixmap


class Scene:
    """What the overlay windows show."""

    def __init__(self, settings, ratio=1.0, rng=None):
        self._settings = settings
        self._ratio = ratio
        self._random = rng or random.Random()
        self._shapes = ShapeCache()

        self._pointer = None      # (x, y) of the indicator, when it is shown
        self._flashes = []        # click flashes: [x, y, start, color]
        self._pieces = []         # trail pieces: dicts
        self._points = []         # the line: [x, y, time, starts a stroke]
        self._last = None         # where the last trail piece was added
        self._buttons = (False, False, False)
        self._flash_color = None  # the indicator keeps the color of the click
        self._drawn = QRectF()    # what the last paint could have touched
        self._stale = False       # settings changed: repaint even if nothing moves
        self.reload()
        settings.changed.connect(self._on_changed)

    def set_ratio(self, ratio):
        self._ratio = ratio

    def _on_changed(self, key):
        if key.startswith(("indicator/", "trail/")):
            self.reload()

    def reload(self):
        get = self._settings.get
        self._stale = True
        self._active = get("indicator/active")
        self._show_shape = get("indicator/show_shape")
        self._shape = get("indicator/shape")
        self._size = get("indicator/size")
        self._opacity = get("indicator/opacity") / 255
        self._color = get("indicator/color")
        self._clicks = tuple(
            (get(f"indicator/{name}_enabled"), get(f"indicator/{name}_color"))
            for name in ("left", "middle", "right"))

        trail = (get("trail/enabled"), get("trail/effect"), get("trail/shape"), get("trail/size"))
        self._trail_enabled = get("trail/enabled")
        self._trail_always = get("trail/trigger") == "always"
        self._effect = get("trail/effect")
        self._trail_shape = get("trail/shape")
        self._trail_size = get("trail/size")
        self._line_width = get("trail/line_width")
        self._duration = get("trail/duration") / 1000
        self._trail_color = get("trail/color")
        # Distance the pointer has to move before the next piece is added
        self._spacing = {
            "ripples": max(4, self._trail_size / 4),
            "comet": max(4, self._trail_size / 4),
            "sparkles": max(4, self._trail_size / 3),
        }.get(self._effect, 2)

        # Do not mix pieces of the old and the new effect
        if trail != getattr(self, "_trail_key", None):
            self._trail_key = trail
            self._pieces.clear()
            self._points.clear()
            self._last = None
        if not self._active:
            self._flashes.clear()
            self._flash_color = None
            self._pointer = None

    @property
    def has_content(self):
        """True while there is something to show."""
        return bool(self._pointer or self._flashes or self._pieces or self._points)

    def tick(self, now, state):
        """Advances the scene to the time now (seconds) with the given input.

        Returns the rectangle to repaint, in global coordinates, or None.
        """
        before = (self._pointer, len(self._flashes), len(self._pieces), len(self._points))
        self._tick_indicator(now, state)
        self._tick_trail(now, state)

        moving = self._flashes or self._pieces or self._points
        after = (self._pointer, len(self._flashes), len(self._pieces), len(self._points))
        if not moving and before == after and not self._stale:
            return None
        self._stale = False

        bounds = self._bounds()
        dirty = bounds.united(self._drawn)
        self._drawn = bounds
        return dirty if not dirty.isEmpty() else None

    def _tick_indicator(self, now, state):
        buttons = (state.left, state.middle, state.right)
        pressed = [down and not was for down, was in zip(buttons, self._buttons)]
        self._buttons = buttons

        self._flashes = [flash for flash in self._flashes if now - flash[2] < CLICK_DURATION]
        if not self._flashes:
            self._flash_color = None
        if not self._active:
            self._pointer = None
            return

        self._pointer = (state.x, state.y) if self._show_shape else None
        for down, (enabled, color) in zip(pressed, self._clicks):
            if down and enabled:
                self._flashes.append([state.x, state.y, now, color])
                self._flash_color = color

    def _tick_trail(self, now, state):
        self._pieces = [piece for piece in self._pieces if now - piece["start"] < self._duration]
        while self._points and (now - self._points[0][2] > self._duration
                                or len(self._points) > LINE_MAX_POINTS):
            self._points.pop(0)

        active = self._trail_enabled and (self._trail_always or state.ctrl)
        if not active:
            self._last = None
            return

        position = (state.x, state.y)
        if self._last is None:
            self._last = position
            if self._effect == "line":
                self._points.append([state.x, state.y, now, True])
            return
        if math.hypot(position[0] - self._last[0], position[1] - self._last[1]) < self._spacing:
            return
        self._last = position

        if self._effect == "line":
            self._points.append([state.x, state.y, now, False])
        elif self._effect == "sparkles":
            for _ in range(SPARKLES_PER_STEP):
                angle = self._random.uniform(0, 2 * math.pi)
                distance = self._trail_size * self._random.uniform(0.4, 1.0)
                self._add_piece(now, state, dx=math.cos(angle) * distance,
                                dy=math.sin(angle) * distance,
                                rotation=self._random.uniform(-180, 180))
        else:
            self._add_piece(now, state)

    def _add_piece(self, now, state, dx=0.0, dy=0.0, rotation=0.0):
        if len(self._pieces) >= TRAIL_MAX_PIECES:
            return
        self._pieces.append({"x": state.x, "y": state.y, "start": now,
                             "dx": dx, "dy": dy, "rotation": rotation})

    def _bounds(self):
        """A rectangle around everything that paint() draws now."""
        rect = QRectF()

        def add(x, y, radius):
            nonlocal rect
            rect = rect.united(QRectF(x - radius, y - radius, 2 * radius, 2 * radius))

        if self._pointer:
            add(*self._pointer, self._size / 2 + 2)
        for x, y, _, _ in self._flashes:
            add(x, y, self._size * self._flash_scale() / 2 + 2)
        # A sparkle flies up to the trail size away and may be turned
        reach = self._trail_size * (2.5 if self._effect == "sparkles" else RIPPLE_END_SCALE / 2 + 0.5)
        for piece in self._pieces:
            add(piece["x"], piece["y"], reach + self._line_width)
        for x, y, _, _ in self._points:
            add(x, y, self._line_width + 2)
        return rect

    def _flash_scale(self):
        return 1.5 if self._size > 20 else 3.0

    def paint(self, painter, now):
        """Draws the scene; the painter is in global coordinates."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._paint_line(painter, now)
        self._paint_pieces(painter, now)
        self._paint_indicator(painter, now)

    def _paint_indicator(self, painter, now):
        for x, y, start, color in self._flashes:
            k = ease_out_quad(min(1.0, (now - start) / CLICK_DURATION))
            scale = 1 + (self._flash_scale() - 1) * k
            painter.setOpacity(self._opacity * (1 - k))
            self._draw_shape(painter, self._shape, color, self._size, x, y, scale)
        if self._pointer:
            painter.setOpacity(self._opacity)
            self._draw_shape(painter, self._shape, self._flash_color or self._color,
                             self._size, *self._pointer, 1.0)
        painter.setOpacity(1.0)

    def _draw_shape(self, painter, shape, color, size, x, y, scale, rotation=0.0):
        pixmap = self._shapes.get(shape, color, size, self._ratio)
        painter.save()
        painter.translate(x, y)
        if rotation:
            painter.rotate(rotation)
        painter.scale(scale, scale)
        painter.drawPixmap(QPointF(-size / 2, -size / 2), pixmap)
        painter.restore()

    def _paint_pieces(self, painter, now):
        size = self._trail_size
        color = QColor(self._trail_color)
        for piece in self._pieces:
            t = min(1.0, (now - piece["start"]) / self._duration)
            x, y, rotation = piece["x"], piece["y"], 0.0
            if self._effect == "ripples":
                k = ease_out_cubic(t)
                scale = 1 + (RIPPLE_END_SCALE - 1) * k
            elif self._effect == "comet":
                k = ease_in_quad(t)
                scale = 1 - k
            else:
                k = ease_out_quad(t)
                scale = 1 - 0.7 * k
                x += piece["dx"] * k
                y += piece["dy"] * k
                rotation = piece["rotation"] * k

            painter.setOpacity(1 - k)
            if self._trail_shape:
                self._draw_shape(painter, self._trail_shape, self._trail_color, size,
                                 x, y, scale, rotation)
            elif self._effect == "ripples":
                # A plain ring; its outline grows with it
                width = min(self._line_width, size / 2) * scale
                radius = max(0.0, size / 2 * scale - width / 2)
                painter.setPen(QPen(color, width))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(x, y), radius, radius)
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(QPointF(x, y), size / 2 * scale, size / 2 * scale)
        painter.setOpacity(1.0)

    def _paint_line(self, painter, now):
        if not self._points:
            return

        # Split the points into strokes: a new one starts each time the
        # trail is triggered again
        strokes = []
        for x, y, time, starts in self._points:
            if starts or not strokes:
                strokes.append([])
            strokes[-1].append((x, y, time))

        base = QColor(self._trail_color)
        painter.save()
        # Pieces are translucent and their round caps overlap: replace the
        # pixels instead of blending them, or every joint shows up as a dot
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for stroke in strokes:
            samples = smooth_stroke(stroke)
            # Stroking every piece on its own is too slow for a long line:
            # pieces of the same shade are drawn as one polyline
            shade = 0
            run = []
            for i in range(1, len(samples)):
                life = 1 - (now - samples[i][2]) / self._duration
                level = math.ceil(life * LINE_SHADES) if life > 0 else 0
                if level != shade:
                    self._stroke_run(painter, base, shade, run)
                    shade = level
                    run = [QPointF(samples[i - 1][0], samples[i - 1][1])] if shade else []
                if shade:
                    run.append(QPointF(samples[i][0], samples[i][1]))
            self._stroke_run(painter, base, shade, run)
        painter.restore()

    def _stroke_run(self, painter, base, shade, run):
        if not shade or len(run) < 2:
            return
        level = shade / LINE_SHADES
        color = QColor(base)
        color.setAlphaF(base.alphaF() * level)
        pen = QPen(color, self._line_width * (0.3 + 0.7 * level))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline(run)
